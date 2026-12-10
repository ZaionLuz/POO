"""Serviço do fantasy: contas, mercado, escalação, rodadas, ligas e rankings."""
from __future__ import annotations

import os
import re
import secrets
import string
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from src.services.league_service import LeagueService
from src.services.team_builder import build_team
from src.storage.models import (
    FantasyLeague, FantasyLeagueMember, FantasyLineup, FantasyLineupSlot, FantasyPlayerPrice,
    FantasyPlayerScore, FantasyPushSubscription, FantasyRound, FantasyUser, GameLog, Player, ScheduledGame, Season, Team,
)

from . import auth, mailer
from .webpush import WebPush
from .rules import (
    BENCH_SLOTS, CAPTAIN_MULTIPLIER, START_BALANCE, STARTER_SLOTS, fantasy_points, initial_price, next_price,
)

USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.]{3,30}$")
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
MAX_FAILED_LOGINS = 5
LOCK_MINUTES = 15
RESET_HOURS = 1


class FantasyError(ValueError):
    """Erro de regra do jogo, com mensagem pronta para o usuário."""


def _pos(p: Player) -> str:
    return p.position.value if hasattr(p.position, "value") else str(p.position)


class FantasyService:
    def __init__(self, session: Session):
        self.session = session
        self.league = LeagueService(session)

    # ==================== CONTAS ====================

    def _clean_email(self, email: Optional[str], user: Optional[FantasyUser] = None) -> Optional[str]:
        email = (email or "").strip().lower()
        if not email:
            return None
        if not EMAIL_RE.match(email) or len(email) > 120:
            raise FantasyError("E-mail inválido.")
        other = self.session.query(FantasyUser).filter(FantasyUser.email == email).first()
        if other and other is not user:
            raise FantasyError("Esse e-mail já está em uso.")
        return email

    def register(self, username: str, password: str, team_name: str,
                 email: Optional[str] = None) -> tuple[FantasyUser, str]:
        username = (username or "").strip()
        if not USERNAME_RE.match(username):
            raise FantasyError("Usuário deve ter 3-30 letras, números, _ ou .")
        if len(password or "") < 6:
            raise FantasyError("A senha precisa de pelo menos 6 caracteres.")
        team_name = (team_name or "").strip()[:40] or f"{username} FC"
        if self.session.query(FantasyUser).filter(FantasyUser.username.ilike(username)).first():
            raise FantasyError("Esse usuário já existe.")
        email = self._clean_email(email)
        digest, salt = auth.hash_password(password)
        token, th = auth.new_token()
        user = FantasyUser(username=username, team_name=team_name, password_hash=digest, salt=salt,
                           token_hash=th, balance=START_BALANCE, email=email)
        self.session.add(user)
        self.session.commit()
        return user, token

    def login(self, username: str, password: str) -> tuple[FantasyUser, str]:
        user = self.session.query(FantasyUser).filter(FantasyUser.username.ilike((username or "").strip())).first()
        now = datetime.utcnow()
        if user and user.locked_until and user.locked_until > now:
            mins = max(1, int((user.locked_until - now).total_seconds() // 60) + 1)
            raise FantasyError(f"Muitas tentativas. Tente de novo em {mins} min ou redefina a senha.")
        if not user or not auth.verify_password(password or "", user.password_hash, user.salt):
            if user:
                user.failed_logins = (user.failed_logins or 0) + 1
                if user.failed_logins >= MAX_FAILED_LOGINS:
                    user.locked_until, user.failed_logins = now + timedelta(minutes=LOCK_MINUTES), 0
                self.session.commit()
            raise FantasyError("Usuário ou senha incorretos.")
        user.failed_logins, user.locked_until = 0, None
        token, user.token_hash = auth.new_token()
        self.session.commit()
        return user, token

    def update_account(self, user: FantasyUser, email: Optional[str] = None,
                       team_name: Optional[str] = None) -> FantasyUser:
        if email is not None:
            user.email = self._clean_email(email, user)
        if team_name is not None and team_name.strip():
            user.team_name = team_name.strip()[:40]
        self.session.commit()
        return user

    def change_password(self, user: FantasyUser, current: str, new: str) -> str:
        if not auth.verify_password(current or "", user.password_hash, user.salt):
            raise FantasyError("Senha atual incorreta.")
        return self._set_password(user, new)

    def _set_password(self, user: FantasyUser, new: str) -> str:
        if len(new or "") < 6:
            raise FantasyError("A senha precisa de pelo menos 6 caracteres.")
        user.password_hash, user.salt = auth.hash_password(new)
        token, user.token_hash = auth.new_token()  # derruba sessões antigas
        user.reset_token_hash = user.reset_expires = None
        user.failed_logins, user.locked_until = 0, None
        self.session.commit()
        return token

    def request_password_reset(self, identifier: str, app_url: str) -> bool:
        """Envia link de redefinição. Não revela se a conta existe."""
        ident = (identifier or "").strip()
        user = (self.session.query(FantasyUser).filter(FantasyUser.email == ident.lower()).first()
                or self.session.query(FantasyUser).filter(FantasyUser.username.ilike(ident)).first())
        if not user or not user.email:
            return False
        token, user.reset_token_hash = auth.new_token()
        user.reset_expires = datetime.utcnow() + timedelta(hours=RESET_HOURS)
        self.session.commit()
        link = f"{app_url.rstrip('/')}/#/redefinir/{token}"
        mailer.send_email(user.email, "Redefinir sua senha · Fantasy Basquete",
                          f"Olá, {user.username}!\n\nPara criar uma nova senha, abra o link abaixo "
                          f"(vale por {RESET_HOURS} hora):\n\n{link}\n\n"
                          "Se não foi você que pediu, ignore este e-mail.")
        return True

    def reset_password(self, token: str, new: str) -> tuple[FantasyUser, str]:
        user = self.session.query(FantasyUser).filter(
            FantasyUser.reset_token_hash == auth.token_hash(token or "")).first()
        if not user or not user.reset_expires or user.reset_expires < datetime.utcnow():
            raise FantasyError("Link inválido ou expirado. Peça outro.")
        return user, self._set_password(user, new)

    def logout(self, user: FantasyUser) -> None:
        user.token_hash = None
        self.session.commit()

    def user_by_token(self, token: str) -> Optional[FantasyUser]:
        if not token:
            return None
        return self.session.query(FantasyUser).filter(FantasyUser.token_hash == auth.token_hash(token)).first()

    # ==================== TEMPORADA E RODADAS ====================

    def season(self) -> Season:
        season = self.league.current_season()
        if season is None or season.is_completed:
            season = self.league.create_season(year=datetime.now().year)
        return season

    def _next_day(self, season: Season) -> Optional[int]:
        day = self.league.next_day(season)
        if day is None and season.current_phase == "regular":
            self.league.start_playoffs(season)
            day = self.league.next_day(season)
        return day

    def current_round(self) -> FantasyRound:
        """Rodada com mercado aberto (cria a próxima, e uma nova temporada se preciso)."""
        self.ensure_market()
        season = self.season()
        rnd = (self.session.query(FantasyRound)
               .filter(FantasyRound.season_id == season.id, FantasyRound.status == "open").first())
        if rnd:
            return rnd
        day = self._next_day(season)
        if day is None:  # temporada acabou: começa outra
            season.is_completed = True
            self.session.commit()
            season = self.league.create_season(year=season.year_start + 1)
            day = self._next_day(season)
        rnd = FantasyRound(season_id=season.id, number=day, status="open")
        self.session.add(rnd)
        self.session.commit()
        return rnd

    def round_games(self, rnd: FantasyRound) -> List[ScheduledGame]:
        return (self.session.query(ScheduledGame)
                .filter(ScheduledGame.season_id == rnd.season_id, ScheduledGame.day == rnd.number)
                .order_by(ScheduledGame.id).all())

    def last_closed_round(self) -> Optional[FantasyRound]:
        return (self.session.query(FantasyRound).filter(FantasyRound.status == "closed")
                .order_by(FantasyRound.closed_at.desc(), FantasyRound.id.desc()).first())

    def round_label(self, rnd: FantasyRound) -> str:
        games = self.round_games(rnd)
        stage = games[0].stage if games else "regular"
        names = {"regular": "Rodada", "SF": "Semifinal", "CF": "Final de conferência", "F": "Final"}
        return f"{names.get(stage, 'Rodada')} {rnd.number}" if stage == "regular" else f"{names.get(stage)} · jogo {rnd.number}"

    # ==================== MERCADO ====================

    def ensure_market(self) -> None:
        have = {pid for (pid,) in self.session.query(FantasyPlayerPrice.player_id)}
        new = [FantasyPlayerPrice(player_id=p.id, price=initial_price(p.overall or 50))
               for p in self.session.query(Player).filter(Player.team_id.isnot(None)) if p.id not in have]
        if new:
            self.session.add_all(new)
            self.session.commit()

    def player_status(self) -> Dict[int, str]:
        """provavel (titular), reserva, duvida (pouca minutagem), lesionado."""
        status: Dict[int, str] = {}
        for team in self.session.query(Team).filter(Team.is_active.is_(True)):
            built = build_team(self.session, team)
            starters = {built.player_ids[j.nome] for j in built.coach.titulares}
            ranked = [built.player_ids[j.nome] for j in sorted(built.coach.reservas, key=lambda j: -j.overall)]
            for pid in starters:
                status[pid] = "provavel"
            for i, pid in enumerate(ranked):
                status[pid] = "reserva" if i < 5 else "duvida"
        for p in self.session.query(Player).filter(Player.is_injured.is_(True)):
            status[p.id] = "lesionado"
        return status

    def market(self, position: Optional[str] = None, team_id: Optional[int] = None,
               search: Optional[str] = None, sort: str = "price") -> List[Dict]:
        self.ensure_market()
        status = self.player_status()
        q = (self.session.query(FantasyPlayerPrice, Player, Team)
             .join(Player, Player.id == FantasyPlayerPrice.player_id).join(Team, Team.id == Player.team_id))
        rows = []
        for price, p, t in q:
            if position and _pos(p) != position:
                continue
            if team_id and t.id != team_id:
                continue
            if search and search.lower() not in p.full_name.lower():
                continue
            rows.append(self._player_dict(price, p, t, status.get(p.id, "duvida")))
        keys = {"price": lambda r: -r["price"], "avg": lambda r: -r["avg_points"],
                "last": lambda r: -r["last_points"], "variation": lambda r: -r["last_variation"],
                "name": lambda r: r["name"]}
        rows.sort(key=keys.get(sort, keys["price"]))
        return rows

    @staticmethod
    def _player_dict(price: FantasyPlayerPrice, p: Player, t: Team, status: str = "") -> Dict:
        return {
            "id": p.id, "name": p.full_name, "position": _pos(p), "number": p.jersey_number,
            "overall": p.overall, "team_id": t.id, "team": t.abbreviation, "team_name": f"{t.city} {t.name}",
            "team_color": t.primary_color, "team_color2": t.secondary_color,
            "price": round(price.price, 2), "avg_points": round(price.avg_points or 0, 1),
            "last_points": round(price.last_points or 0, 1), "last_variation": round(price.last_variation or 0, 2),
            "games": price.games or 0, "status": status,
        }

    def player_history(self, player_id: int) -> List[Dict]:
        rows = (self.session.query(FantasyPlayerScore, FantasyRound)
                .join(FantasyRound, FantasyRound.id == FantasyPlayerScore.round_id)
                .filter(FantasyPlayerScore.player_id == player_id)
                .order_by(FantasyRound.id.desc()).limit(20).all())
        return [{"round": r.number, "points": s.points, "minutes": s.minutes, "scout": s.scout,
                 "price_before": s.price_before, "price_after": s.price_after} for s, r in rows]

    # ==================== ESCALAÇÃO ====================

    def _lineup(self, user: FantasyUser, rnd: FantasyRound) -> Optional[FantasyLineup]:
        return (self.session.query(FantasyLineup)
                .filter(FantasyLineup.user_id == user.id, FantasyLineup.round_id == rnd.id).first())

    def _previous_lineup(self, user: FantasyUser) -> Optional[FantasyLineup]:
        return (self.session.query(FantasyLineup).filter(FantasyLineup.user_id == user.id)
                .order_by(FantasyLineup.round_id.desc()).first())

    def lineup_dict(self, user: FantasyUser, rnd: Optional[FantasyRound] = None) -> Dict:
        rnd = rnd or self.current_round()
        lineup = self._lineup(user, rnd)
        from_previous = False
        if lineup is None and rnd.status == "open":
            lineup = self._previous_lineup(user)
            from_previous = lineup is not None
        prices = {pp.player_id: pp for pp in self.session.query(FantasyPlayerPrice)}
        slots = {}
        if lineup:
            for s in lineup.slots:
                p = s.player
                t = self.session.get(Team, p.team_id)
                d = self._player_dict(prices[p.id], p, t)
                d["slot_points"] = s.points
                d["counted"] = s.counted
                slots[s.slot] = d
        cost = sum(v["price"] for v in slots.values())
        return {
            "round": rnd.number, "round_id": rnd.id, "status": rnd.status, "label": self.round_label(rnd),
            "slots": slots, "captain_id": lineup.captain_id if lineup else None,
            "from_previous": from_previous, "saved": bool(lineup) and not from_previous,
            "cost": round(cost, 2), "balance": round(user.balance, 2),
            "points": lineup.points if lineup and not from_previous else None,
        }

    def save_lineup(self, user: FantasyUser, slots: Dict[str, int], captain_id: Optional[int]) -> Dict:
        rnd = self.current_round()
        if rnd.status != "open":
            raise FantasyError("Mercado fechado: aguarde a próxima rodada.")
        slots = {k: int(v) for k, v in (slots or {}).items() if v}
        unknown = set(slots) - set(STARTER_SLOTS + BENCH_SLOTS)
        if unknown:
            raise FantasyError(f"Posição inválida: {', '.join(sorted(unknown))}")
        missing = [s for s in STARTER_SLOTS if s not in slots]
        if missing:
            raise FantasyError(f"Escale os 5 titulares (faltando: {', '.join(missing)}).")
        if len(set(slots.values())) != len(slots):
            raise FantasyError("O mesmo jogador não pode ocupar duas vagas.")
        players = {pid: self.session.get(Player, pid) for pid in slots.values()}
        if any(p is None or p.team_id is None for p in players.values()):
            raise FantasyError("Jogador inexistente.")
        for slot in STARTER_SLOTS:
            if _pos(players[slots[slot]]) != slot:
                raise FantasyError(f"{players[slots[slot]].full_name} não joga de {slot}.")
        if captain_id not in [slots[s] for s in STARTER_SLOTS]:
            raise FantasyError("Escolha um capitão entre os titulares.")
        self.ensure_market()
        prices = {pid: self.session.get(FantasyPlayerPrice, pid).price for pid in slots.values()}
        cost = round(sum(prices.values()), 2)
        if cost > user.balance + 1e-6:
            raise FantasyError(f"Time custa C$ {cost:.2f}, mas você tem C$ {user.balance:.2f}.")

        lineup = self._lineup(user, rnd)
        if lineup is None:
            lineup = FantasyLineup(user_id=user.id, round_id=rnd.id)
            self.session.add(lineup)
        lineup.captain_id = captain_id
        lineup.slots.clear()
        order = {s: i for i, s in enumerate(STARTER_SLOTS + BENCH_SLOTS)}
        for slot, pid in slots.items():
            lineup.slots.append(FantasyLineupSlot(player_id=pid, slot=slot, order=order[slot], price=prices[pid]))
        self.session.commit()
        return self.lineup_dict(user, rnd)

    # ==================== PROCESSAMENTO DA RODADA ====================

    def process_round(self) -> Dict:
        """Fecha o mercado, simula os jogos do dia, pontua jogadores e cartoleiros, atualiza preços."""
        rnd = self.current_round()
        pending = [sg for sg in self.round_games(rnd) if not sg.is_played]
        for sg in pending:
            self.league.play_scheduled(sg)
        games = self.round_games(rnd)
        game_ids = [sg.game_db_id for sg in games if sg.game_db_id]

        # 1) pontuação dos jogadores
        logs = self.session.query(GameLog).filter(GameLog.game_id.in_(game_ids)).all() if game_ids else []
        scores: Dict[int, FantasyPlayerScore] = {}
        for log in logs:
            scout = {"pts": log.points or 0, "reb": (log.offensive_rebounds or 0) + (log.defensive_rebounds or 0),
                     "ast": log.assists or 0, "stl": log.steals or 0, "blk": log.blocks or 0,
                     "tov": log.turnovers or 0, "fg3m": log.fg3m or 0, "min": round(log.minutes or 0, 1)}
            pts = fantasy_points(scout) if (log.minutes or 0) > 0 else 0.0
            scores[log.player_id] = FantasyPlayerScore(round_id=rnd.id, player_id=log.player_id, points=pts,
                                                       minutes=log.minutes or 0, scout=scout)

        # 2) preços (quem tinha jogo e não entrou desvaloriza um pouco; sem jogo, fica igual)
        teams_playing = {t for sg in games for t in (sg.home_team_id, sg.away_team_id)}
        for price in self.session.query(FantasyPlayerPrice).join(Player):
            sc = scores.get(price.player_id)
            if price.player.team_id not in teams_playing:
                continue
            played = sc is not None and sc.minutes > 0
            before = price.price
            after = next_price(before, sc.points if sc else 0.0, price.avg_points or 0, price.games or 0, played)
            if played:
                price.avg_points = ((price.avg_points or 0) * (price.games or 0) + sc.points) / ((price.games or 0) + 1)
                price.games = (price.games or 0) + 1
            price.last_points = sc.points if sc else 0.0
            price.last_variation = round(after - before, 2)
            price.price = after
            if sc is None:
                sc = FantasyPlayerScore(round_id=rnd.id, player_id=price.player_id, points=0.0, minutes=0, scout={})
                scores[price.player_id] = sc
            sc.price_before, sc.price_after = before, after
        self.session.add_all(scores.values())

        # 3) cartoleiros: titulares + reservas que entram no lugar de quem não jogou
        for lineup in self.session.query(FantasyLineup).filter(FantasyLineup.round_id == rnd.id):
            self._score_lineup(lineup, scores)

        rnd.status, rnd.closed_at = "closed", datetime.utcnow()
        self.session.commit()
        nxt = self.current_round()
        return {"round": rnd.number, "round_id": rnd.id, "games": len(game_ids), "scored_players": len(scores),
                "next_round": nxt.number}

    def _score_lineup(self, lineup: FantasyLineup, scores: Dict[int, FantasyPlayerScore]) -> None:
        played = lambda pid: pid in scores and scores[pid].minutes > 0
        starters = [s for s in lineup.slots if s.slot in STARTER_SLOTS]
        bench = [s for s in lineup.slots if s.slot in BENCH_SLOTS]
        counted = []
        for st in starters:
            if played(st.player_id):
                counted.append(st)
                continue
            # reserva da mesma posição primeiro, depois qualquer um
            cands = [b for b in bench if b not in counted and played(b.player_id)]
            same = [b for b in cands if _pos(b.player) == st.slot]
            sub = (same or cands or [None])[0]
            if sub:
                counted.append(sub)
        total = 0.0
        for s in lineup.slots:
            s.counted = s in counted
            pts = scores[s.player_id].points if s.player_id in scores else 0.0
            if s.counted and s.player_id == lineup.captain_id:
                pts *= CAPTAIN_MULTIPLIER
            s.points = round(pts, 1) if s.counted else (scores[s.player_id].points if s.player_id in scores else 0.0)
            if s.counted:
                total += pts
        # patrimônio varia com a valorização de todos os escalados
        variation = sum((scores[s.player_id].price_after - scores[s.player_id].price_before)
                        for s in lineup.slots if s.player_id in scores and scores[s.player_id].price_after is not None)
        user = self.session.get(FantasyUser, lineup.user_id)
        lineup.points = round(total, 1)
        lineup.variation = round(variation, 2)
        user.total_points = round((user.total_points or 0) + lineup.points, 1)
        user.balance = round(user.balance + variation, 2)

    # ==================== NOTIFICAÇÕES PUSH ====================

    def subscribe_push(self, user: FantasyUser, sub: Dict) -> None:
        endpoint = sub.get("endpoint", "")
        keys = sub.get("keys") or {}
        if not endpoint.startswith("https://") or not keys.get("p256dh") or not keys.get("auth"):
            raise FantasyError("Assinatura de notificação inválida.")
        row = self.session.query(FantasyPushSubscription).filter(FantasyPushSubscription.endpoint == endpoint).first()
        if row is None:
            row = FantasyPushSubscription(endpoint=endpoint)
            self.session.add(row)
        row.user_id, row.p256dh, row.auth = user.id, keys["p256dh"], keys["auth"]
        self.session.commit()

    def unsubscribe_push(self, user: FantasyUser, endpoint: Optional[str] = None) -> None:
        q = self.session.query(FantasyPushSubscription).filter(FantasyPushSubscription.user_id == user.id)
        if endpoint:
            q = q.filter(FantasyPushSubscription.endpoint == endpoint)
        q.delete()
        self.session.commit()

    def notify_round_closed(self, round_id: int, push: Optional[WebPush] = None) -> int:
        """Avisa cada aparelho inscrito: pontos da rodada e mercado aberto. Retorna nº de envios."""
        push = push or WebPush()
        if not push.enabled:
            return 0
        rnd = self.session.get(FantasyRound, round_id)
        nxt = self.current_round()
        label, nxt_label = self.round_label(rnd), self.round_label(nxt)
        lineups = {lu.user_id: lu for lu in self.session.query(FantasyLineup).filter(FantasyLineup.round_id == round_id)}
        sent = 0
        for sub in self.session.query(FantasyPushSubscription).all():
            lu = lineups.get(sub.user_id)
            body = (f"Você fez {lu.points:.1f} pts".replace(".", ",") + (f" e o patrimônio variou {lu.variation:+.2f}".replace(".", ",")
                    if lu.variation else "") + f". {nxt_label}: mercado aberto!") if lu else \
                   f"{nxt_label}: mercado aberto. Escale seu time!"
            status = push.send({"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}},
                               {"title": f"{label} encerrada", "body": body, "url": "/app/#/rodada"})
            if status in (404, 410):  # aparelho desinscrito
                self.session.delete(sub)
            elif 200 <= status < 300:
                sent += 1
        self.session.commit()
        return sent

    # ==================== LIGAS E RANKINGS ====================

    def create_league(self, user: FantasyUser, name: str) -> FantasyLeague:
        name = (name or "").strip()[:40]
        if len(name) < 3:
            raise FantasyError("Dê um nome com pelo menos 3 letras para a liga.")
        alphabet = string.ascii_uppercase + string.digits
        code = "".join(secrets.choice(alphabet) for _ in range(6))
        while self.session.query(FantasyLeague).filter(FantasyLeague.code == code).first():
            code = "".join(secrets.choice(alphabet) for _ in range(6))
        league = FantasyLeague(name=name, code=code, owner_id=user.id)
        self.session.add(league)
        self.session.flush()
        self.session.add(FantasyLeagueMember(league_id=league.id, user_id=user.id))
        self.session.commit()
        return league

    def join_league(self, user: FantasyUser, code: str) -> FantasyLeague:
        league = self.session.query(FantasyLeague).filter(FantasyLeague.code == (code or "").strip().upper()).first()
        if not league:
            raise FantasyError("Código de liga não encontrado.")
        if not self.session.get(FantasyLeagueMember, (league.id, user.id)):
            self.session.add(FantasyLeagueMember(league_id=league.id, user_id=user.id))
            self.session.commit()
        return league

    def leave_league(self, user: FantasyUser, league_id: int) -> None:
        m = self.session.get(FantasyLeagueMember, (league_id, user.id))
        if m:
            self.session.delete(m)
            self.session.commit()

    def my_leagues(self, user: FantasyUser) -> List[Dict]:
        rows = (self.session.query(FantasyLeague).join(FantasyLeagueMember)
                .filter(FantasyLeagueMember.user_id == user.id).order_by(FantasyLeague.name).all())
        out = []
        for lg in rows:
            ranking = self.ranking(league_id=lg.id)
            me = next((r for r in ranking if r["user_id"] == user.id), None)
            out.append({"id": lg.id, "name": lg.name, "code": lg.code, "members": len(ranking),
                        "my_position": me["position"] if me else None, "owner": lg.owner_id == user.id})
        return out

    def ranking(self, league_id: Optional[int] = None, round_id: Optional[int] = None, limit: int = 100) -> List[Dict]:
        q = self.session.query(FantasyUser)
        if league_id is not None:
            q = q.join(FantasyLeagueMember, FantasyLeagueMember.user_id == FantasyUser.id).filter(
                FantasyLeagueMember.league_id == league_id)
        users = q.all()
        round_pts = {}
        if round_id is not None:
            round_pts = {lu.user_id: lu.points or 0 for lu in
                         self.session.query(FantasyLineup).filter(FantasyLineup.round_id == round_id)}
        key = (lambda u: (-(round_pts.get(u.id, 0)), u.username.lower())) if round_id is not None else \
              (lambda u: (-(u.total_points or 0), -(u.balance or 0), u.username.lower()))
        users.sort(key=key)
        return [{"position": i + 1, "user_id": u.id, "username": u.username, "team_name": u.team_name,
                 "total_points": round(u.total_points or 0, 1), "balance": round(u.balance or 0, 2),
                 "round_points": round_pts.get(u.id) if round_id is not None else None}
                for i, u in enumerate(users[:limit])]

    def summary(self, user: FantasyUser) -> Dict:
        rnd = self.current_round()
        last = self.last_closed_round()
        last_lineup = self._lineup(user, last) if last else None
        ranking = self.ranking(limit=10_000)
        me = next(r for r in ranking if r["user_id"] == user.id)
        return {
            "user": {"id": user.id, "username": user.username, "team_name": user.team_name, "email": user.email,
                     "balance": round(user.balance, 2), "total_points": round(user.total_points or 0, 1)},
            "position": me["position"], "players": len(ranking),
            "round": {"id": rnd.id, "number": rnd.number, "label": self.round_label(rnd), "status": rnd.status,
                      "games": [{"home": sg.home_team.abbreviation, "away": sg.away_team.abbreviation,
                                 "home_color": sg.home_team.primary_color, "away_color": sg.away_team.primary_color}
                                for sg in self.round_games(rnd)]},
            "last_round": ({"id": last.id, "number": last.number, "label": self.round_label(last),
                            "points": last_lineup.points if last_lineup else None,
                            "variation": last_lineup.variation if last_lineup else None} if last else None),
            "lineup_saved": self._lineup(user, rnd) is not None,
        }
