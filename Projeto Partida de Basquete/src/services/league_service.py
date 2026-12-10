"""Temporada: calendário round-robin, classificação por conferência e playoffs em chave."""
from __future__ import annotations

from typing import Callable, Dict, List, Optional

from sqlalchemy.orm import Session

from src.storage.models import Game, GameModeEnum, Player, ScheduledGame, Season, Team, TeamSeasonStats

from .game_service import GameService, GameSettings

PLAYOFF_ROUNDS = ["SF", "CF", "F"]  # semifinal de conferência, final de conferência, final
ROUND_NAMES = {"SF": "Semifinal de conferência", "CF": "Final de conferência", "F": "Final"}
SEEDS_PER_CONFERENCE = 4


def round_robin(team_ids: List[int], double: bool = True) -> List[List[tuple]]:
    """Algoritmo do círculo: retorna lista de dias, cada dia com pares (casa, fora)."""
    ids = list(team_ids)
    if len(ids) % 2:
        ids.append(None)
    n = len(ids)
    days = []
    for r in range(n - 1):
        pairs = []
        for i in range(n // 2):
            a, b = ids[i], ids[n - 1 - i]
            if a is not None and b is not None:
                pairs.append((a, b) if r % 2 == 0 else (b, a))
        days.append(pairs)
        ids = [ids[0]] + [ids[-1]] + ids[1:-1]
    if double:
        days += [[(b, a) for a, b in d] for d in days]
    return days


class LeagueService:
    def __init__(self, session: Session, settings: Optional[GameSettings] = None,
                 best_of: int = 3):
        self.session = session
        self.games = GameService(session)
        self.settings = settings or GameSettings()
        self.best_of = best_of

    # ---------- temporada ----------
    def current_season(self) -> Optional[Season]:
        return (self.session.query(Season).filter(Season.is_active.is_(True))
                .order_by(Season.id.desc()).first())

    def create_season(self, year: int = 2026, double_round: bool = True) -> Season:
        self.session.query(Player).update({Player.is_injured: False, Player.injury_type: None,
                                           Player.injury_weeks_remaining: 0})
        for s in self.session.query(Season).filter(Season.is_active.is_(True)):
            s.is_active = False
        teams = self.session.query(Team).filter(Team.is_active.is_(True)).order_by(Team.id).all()
        season = Season(name=f"Temporada {year}-{str(year + 1)[-2:]}", year_start=year,
                        year_end=year + 1, num_teams=len(teams), is_active=True,
                        current_phase="regular", current_week=0,
                        playoff_teams=SEEDS_PER_CONFERENCE * 2)
        self.session.add(season)
        self.session.flush()
        days = round_robin([t.id for t in teams], double=double_round)
        season.games_per_team = len(days)
        for d, pairs in enumerate(days, start=1):
            for h, a in pairs:
                self.session.add(ScheduledGame(season_id=season.id, day=d, home_team_id=h,
                                               away_team_id=a, stage="regular"))
        for t in teams:
            self.session.add(TeamSeasonStats(season_id=season.id, team_id=t.id,
                                             points_per_game=0, opp_points_per_game=0))
        self.session.commit()
        return season

    def schedule(self, season: Season) -> List[ScheduledGame]:
        return (self.session.query(ScheduledGame).filter(ScheduledGame.season_id == season.id)
                .order_by(ScheduledGame.day, ScheduledGame.id).all())

    def next_day(self, season: Season) -> Optional[int]:
        g = (self.session.query(ScheduledGame)
             .filter(ScheduledGame.season_id == season.id, ScheduledGame.game_db_id.is_(None))
             .order_by(ScheduledGame.day).first())
        return g.day if g else None

    def next_game(self, season: Optional[Season] = None) -> Optional[ScheduledGame]:
        season = season or self.current_season()
        if not season:
            return None
        return (self.session.query(ScheduledGame)
                .filter(ScheduledGame.season_id == season.id, ScheduledGame.game_db_id.is_(None))
                .order_by(ScheduledGame.day, ScheduledGame.id).first())

    def play_scheduled(self, sg: ScheduledGame, live=None) -> Game:
        """Simula (ou salva partida já jogada ao vivo) um jogo do calendário."""
        if live is None:
            live = self.games.new_game(sg.home_team_id, sg.away_team_id, self.settings)
            live.simulate_rest()
        playoffs = sg.stage != "regular"
        game = self.games.save(live, season_id=sg.season_id, week=sg.day,
                               mode=GameModeEnum.PLAYOFFS if playoffs else GameModeEnum.SEASON,
                               is_playoffs=playoffs, playoff_round=sg.stage if playoffs else None)
        sg.game_db_id = game.id
        self.session.commit()
        self.session.refresh(sg)
        if playoffs:
            self._advance_playoffs(self.session.get(Season, sg.season_id))
        return game

    def simulate_days(self, season: Season, days: int = 1,
                      progress: Optional[Callable[[int, int], None]] = None) -> int:
        """Simula N dias (ou até acabar a fase). Retorna nº de jogos simulados."""
        played = 0
        for _ in range(days):
            day = self.next_day(season)
            if day is None:
                if season.current_phase == "regular":
                    self.start_playoffs(season)
                    continue
                break
            pending = (self.session.query(ScheduledGame)
                       .filter(ScheduledGame.season_id == season.id, ScheduledGame.day == day,
                               ScheduledGame.game_db_id.is_(None)).all())
            for i, sg in enumerate(pending):
                self.play_scheduled(sg)
                played += 1
                if progress:
                    progress(i + 1, len(pending))
            season.current_week = day
            self.session.commit()
        return played

    def simulate_until_end(self, season: Season,
                           progress: Optional[Callable[[int, int], None]] = None) -> int:
        total = 0
        while not season.is_completed:
            n = self.simulate_days(season, 1, progress)
            if n == 0 and self.next_day(season) is None and season.current_phase != "regular":
                break
            total += n
        return total

    # ---------- classificação ----------
    def standings(self, season: Season, conference: Optional[str] = None) -> List[Dict]:
        q = (self.session.query(TeamSeasonStats, Team).join(Team, Team.id == TeamSeasonStats.team_id)
             .filter(TeamSeasonStats.season_id == season.id))
        if conference:
            q = q.filter(Team.conference == conference)
        rows = []
        for st, team in q.all():
            gp = (st.wins or 0) + (st.losses or 0)
            rows.append({
                "team_id": team.id, "team": team, "name": f"{team.city} {team.name}",
                "abbr": team.abbreviation, "conference": team.conference,
                "w": st.wins or 0, "l": st.losses or 0, "gp": gp,
                "pct": (st.wins or 0) / gp if gp else 0.0,
                "ppg": st.points_per_game or 0.0, "oppg": st.opp_points_per_game or 0.0,
                "net": (st.points_per_game or 0.0) - (st.opp_points_per_game or 0.0),
            })
        rows.sort(key=lambda r: (-r["pct"], -r["net"], r["name"]))
        if rows:
            leader = rows[0]
            for r in rows:
                r["gb"] = ((leader["w"] - r["w"]) + (r["l"] - leader["l"])) / 2
        return rows

    # ---------- playoffs ----------
    def start_playoffs(self, season: Season) -> None:
        season.current_phase = "playoffs"
        day = (self.session.query(ScheduledGame.day).filter(ScheduledGame.season_id == season.id)
               .order_by(ScheduledGame.day.desc()).first())
        start_day = (day[0] if day else 0) + 1
        for conf in ("East", "West"):
            seeds = [r["team_id"] for r in self.standings(season, conf)][:SEEDS_PER_CONFERENCE]
            if len(seeds) < 4:
                continue
            self._create_series(season, "SF", f"{conf}-SF1", seeds[0], seeds[3], start_day)
            self._create_series(season, "SF", f"{conf}-SF2", seeds[1], seeds[2], start_day)
        self.session.commit()

    def _create_series(self, season: Season, stage: str, key: str, high: int, low: int, day: int) -> None:
        for g in range(self.best_of):
            home, away = (high, low) if g % 2 == 0 else (low, high)
            self.session.add(ScheduledGame(season_id=season.id, day=day + g, home_team_id=home,
                                           away_team_id=away, stage=stage, series_key=key))

    def series(self, season: Season) -> Dict[str, Dict]:
        """Resumo de cada série: times, vitórias, vencedor."""
        out: Dict[str, Dict] = {}
        rows = (self.session.query(ScheduledGame)
                .filter(ScheduledGame.season_id == season.id, ScheduledGame.stage != "regular")
                .order_by(ScheduledGame.day).all())
        need = self.best_of // 2 + 1
        for sg in rows:
            s = out.setdefault(sg.series_key, {"key": sg.series_key, "stage": sg.stage,
                                               "high": sg.home_team_id, "low": sg.away_team_id,
                                               "wins": {sg.home_team_id: 0, sg.away_team_id: 0},
                                               "winner": None, "games": []})
            s["games"].append(sg)
            game = self.session.get(Game, sg.game_db_id) if sg.game_db_id else None
            if game and s["winner"] is None:
                w = game.winner_id
                s["wins"][w] = s["wins"].get(w, 0) + 1
                if s["wins"][w] >= need:
                    s["winner"] = w
        return out

    def _advance_playoffs(self, season: Season) -> None:
        all_series = self.series(season)
        # cancela jogos restantes de séries decididas
        for s in all_series.values():
            if s["winner"]:
                for sg in s["games"]:
                    if sg.game_db_id is None:
                        self.session.delete(sg)
        self.session.flush()
        next_day = (self.next_day(season) or 0)
        last_day = max((sg.day for s in all_series.values() for sg in s["games"]), default=0) + 1
        start = max(next_day, last_day)
        for conf in ("East", "West"):
            a, b = all_series.get(f"{conf}-SF1"), all_series.get(f"{conf}-SF2")
            if a and b and a["winner"] and b["winner"] and f"{conf}-CF" not in all_series:
                self._create_series(season, "CF", f"{conf}-CF", a["winner"], b["winner"], start)
        e, w = all_series.get("East-CF"), all_series.get("West-CF")
        if e and w and e["winner"] and w["winner"] and "Final" not in all_series:
            self._create_series(season, "F", "Final", e["winner"], w["winner"], start)
        final = all_series.get("Final")
        if final and final["winner"]:
            season.champion_team_id = final["winner"]
            season.is_completed = True
            season.current_phase = "offseason"
        self.session.commit()
