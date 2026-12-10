"""Consultas de leitura que alimentam as telas (mantém SQL fora dos widgets)."""
from __future__ import annotations

from typing import Dict, List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from src.storage.models import Game, GameLog, Player, Season, Team, TeamSeasonStats

ATTR_GROUPS = {
    "Arremesso": ["shooting_2", "shooting_3", "layup", "dunk"],
    "Criação": ["passing", "ball_handling", "basketball_iq"],
    "Defesa": ["perimeter_defense", "interior_defense", "steal", "block"],
    "Rebote": ["offensive_rebound", "defensive_rebound"],
    "Físico": ["speed", "strength", "stamina", "vertical"],
    "Mental": ["composure", "leadership", "clutch"],
}

ATTR_LABELS = {
    "shooting_2": "Arremesso de 2", "shooting_3": "Arremesso de 3", "layup": "Bandeja", "dunk": "Enterrada",
    "post_moves": "Jogo de costas", "passing": "Passe", "ball_handling": "Drible", "basketball_iq": "QI de jogo",
    "offensive_rebound": "Rebote ofensivo", "defensive_rebound": "Rebote defensivo",
    "perimeter_defense": "Defesa perímetro", "interior_defense": "Defesa interior", "steal": "Roubo",
    "block": "Toco", "speed": "Velocidade", "acceleration": "Aceleração", "strength": "Força",
    "stamina": "Resistência", "vertical": "Impulsão", "lateral_quickness": "Lateralidade",
    "composure": "Frieza", "leadership": "Liderança", "consistency": "Consistência", "clutch": "Decisivo",
    "work_ethic": "Dedicação",
}

POSITION_NAMES = {"PG": "Armador", "SG": "Ala-armador", "SF": "Ala", "PF": "Ala-pivô", "C": "Pivô"}


def pos(p: Player) -> str:
    return p.position.value if hasattr(p.position, "value") else str(p.position)


def compute_overall(p: Player) -> int:
    attrs = [getattr(p, k) or 50 for keys in ATTR_GROUPS.values() for k in keys]
    return int(round(sum(attrs) / len(attrs)))


def radar_values(p: Player) -> List[float]:
    return [sum((getattr(p, k) or 50) for k in keys) / len(keys) for keys in ATTR_GROUPS.values()]


def team_rating(session: Session, team_id: int) -> int:
    ovr = [p.overall or 0 for p in session.query(Player).filter(Player.team_id == team_id)]
    ovr.sort(reverse=True)
    top = ovr[:8]
    return int(round(sum(top) / len(top))) if top else 0


def teams(session: Session) -> List[Team]:
    return session.query(Team).filter(Team.is_active.is_(True)).order_by(Team.city).all()


def team_records(session: Session, season: Optional[Season]) -> Dict[int, str]:
    if not season:
        return {}
    rows = session.query(TeamSeasonStats).filter(TeamSeasonStats.season_id == season.id).all()
    return {r.team_id: f"{r.wins or 0}-{r.losses or 0}" for r in rows}


def roster_rows(session: Session, team_id: int) -> List[Dict]:
    rows = []
    avgs = dict(
        session.query(GameLog.player_id, func.avg(GameLog.points))
        .filter(GameLog.team_id == team_id).group_by(GameLog.player_id).all()
    )
    for p in session.query(Player).filter(Player.team_id == team_id).order_by(Player.overall.desc()):
        rows.append({
            "id": p.id, "num": p.jersey_number, "name": p.full_name + (f"  (lesão: {p.injury_weeks_remaining} j)" if p.is_injured else ""), "pos": pos(p),
            "ovr": p.overall or 0, "pot": p.potential or 0, "age": p.age,
            "height": f"{(p.height_cm or 0) / 100:.2f} m", "height_cm": p.height_cm,
            "sh3": p.shooting_3, "sh2": p.shooting_2, "pas": p.passing, "drb": p.ball_handling,
            "defp": p.perimeter_defense, "defi": p.interior_defense, "reb": p.defensive_rebound,
            "ppg": float(avgs.get(p.id) or 0.0),
        })
    return rows


def recent_games(session: Session, limit: int = 8, season_id: Optional[int] = None) -> List[Game]:
    q = session.query(Game)
    if season_id:
        q = q.filter(Game.season_id == season_id)
    return q.order_by(Game.id.desc()).limit(limit).all()


def top_scorers(session: Session, limit: int = 5, season_id: Optional[int] = None) -> List[Dict]:
    q = (session.query(Player, Team, func.avg(GameLog.points), func.count(GameLog.id),
                       func.avg(GameLog.defensive_rebounds + GameLog.offensive_rebounds), func.avg(GameLog.assists))
         .join(GameLog, GameLog.player_id == Player.id).join(Team, Team.id == GameLog.team_id))
    if season_id:
        q = q.join(Game, Game.id == GameLog.game_id).filter(Game.season_id == season_id)
    q = q.group_by(Player.id, Team.id).order_by(func.avg(GameLog.points).desc()).limit(limit)
    return [{"player": p, "team": t, "ppg": float(ppg or 0), "gp": gp, "rpg": float(rpg or 0), "apg": float(apg or 0)}
            for p, t, ppg, gp, rpg, apg in q.all()]


def game_rows(session: Session, limit: int = 300) -> List[Dict]:
    rows = []
    for g in session.query(Game).order_by(Game.id.desc()).limit(limit):
        mode = g.mode.value if hasattr(g.mode, "value") else str(g.mode)
        rows.append({
            "id": g.id, "date": g.played_at.strftime("%d/%m/%Y %H:%M") if g.played_at else "",
            "away": g.away_team.abbreviation, "home": g.home_team.abbreviation,
            "score": f"{g.away_score} - {g.home_score}",
            "winner": (g.home_team if g.home_score > g.away_score else g.away_team).abbreviation,
            "mode": {"exhibition": "Amistoso", "season": "Temporada", "playoffs": "Playoffs"}.get(mode, mode),
            "mvp": (g.box_score or {}).get("mvp", ""),
            "ot": "PRO" if (g.home_ot or g.away_ot) else "",
        })
    return rows
