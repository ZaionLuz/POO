"""Converte times/jogadores do banco em objetos do domínio (Tecnico/Jogador)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

from sqlalchemy.orm import Session

from src.atributos import Atributo
from src.jogador import Ala, Armador, Jogador, Pivo
from src.storage.models import Coach, Player, Team
from src.tecnico import EsquemaDefensivo, EsquemaOfensivo, Tecnico

ATTR_MAP = {
    "shooting_2": Atributo.ARREMESSO_2, "shooting_3": Atributo.ARREMESSO_3,
    "layup": Atributo.LAYUP, "passing": Atributo.PASSE, "ball_handling": Atributo.MANEJO,
    "offensive_rebound": Atributo.REBOTE_OFENSIVO, "defensive_rebound": Atributo.REBOTE_DEFENSIVO,
    "perimeter_defense": Atributo.PERIMETRO, "interior_defense": Atributo.INTERIOR,
    "steal": Atributo.ROUBO, "block": Atributo.TOCO, "speed": Atributo.VELOCIDADE,
    "strength": Atributo.FORCA, "stamina": Atributo.RESISTENCIA, "vertical": Atributo.SALTO,
    "basketball_iq": Atributo.IQ, "leadership": Atributo.LIDERANCA, "composure": Atributo.COMPOSTURA,
}

POSITION_CLASS = {"PG": Armador, "SG": Ala, "SF": Ala, "PF": Pivo, "C": Pivo}


@dataclass
class BuiltTeam:
    """Time pronto para simular + metadados para a UI e para salvar no banco."""
    team_id: int
    name: str
    abbreviation: str
    primary_color: str
    secondary_color: str
    coach: Tecnico
    player_ids: Dict[str, int] = field(default_factory=dict)  # nome do Jogador -> Player.id
    positions: Dict[str, str] = field(default_factory=dict)   # nome -> PG/SG/SF/PF/C
    injured: List[str] = field(default_factory=list)          # fora por lesão (temporada)

    @property
    def players(self) -> List[Jogador]:
        return self.coach.todos_jogadores


def _position(p: Player) -> str:
    return p.position.value if hasattr(p.position, "value") else str(p.position)


def player_to_jogador(p: Player, display_name: str) -> Jogador:
    cls = POSITION_CLASS.get(_position(p), Ala)
    j = cls(display_name, p.jersey_number or 0, idade=p.age or 25,
            altura=p.height_cm or 200, peso=p.weight_kg or 95)
    for db_attr, attr in ATTR_MAP.items():
        value = getattr(p, db_attr, None)
        if value is not None:
            j.habilidades.set(attr, int(value))
    return j


def _pick_starters(players: List[Player]) -> List[Player]:
    """5 titulares: melhor armador, ala, pivô e os 2 melhores restantes."""
    ranked = sorted(players, key=lambda p: p.overall or 0, reverse=True)
    starters: List[Player] = []
    for group in (("PG",), ("SG", "SF"), ("PF", "C")):
        for p in ranked:
            if _position(p) in group and p not in starters:
                starters.append(p)
                break
    for p in ranked:
        if len(starters) >= 5:
            break
        if p not in starters:
            starters.append(p)
    return starters


def build_team(session: Session, team: Team | int) -> BuiltTeam:
    if isinstance(team, int):
        team = session.get(Team, team)
    all_players = session.query(Player).filter(Player.team_id == team.id).all()
    players = [p for p in all_players if not (p.is_injured and (p.injury_weeks_remaining or 0) > 0)]
    if len(players) < 5:  # nunca deixa o time sem cinco em quadra
        players = all_players
    coach_db = session.query(Coach).filter(Coach.team_id == team.id).first()

    tecnico = Tecnico(f"{team.city} {team.name}")
    if coach_db:
        for setter, enum, value in ((tecnico.definir_esquema_ofensivo, EsquemaOfensivo, coach_db.offensive_scheme),
                                    (tecnico.definir_esquema_defensivo, EsquemaDefensivo, coach_db.defensive_scheme)):
            try:
                setter(enum(value))
            except (ValueError, TypeError):
                pass
        for attr, col in (("ritmo", "pace"), ("arremessos_3", "three_point_rate"),
                          ("ataque_interior", "inside_rate"), ("pressao_defensiva", "defensive_pressure"),
                          ("rebote_ofensivo", "offensive_rebound_rate")):
            value = getattr(coach_db, col, None)
            if value is not None and hasattr(tecnico.tatica, attr):
                setattr(tecnico.tatica, attr, value)

    built = BuiltTeam(team.id, f"{team.city} {team.name}", team.abbreviation,
                      team.primary_color or "#E67E22", team.secondary_color or "#FFFFFF", tecnico)

    built.injured = [p.full_name for p in all_players if p not in players]
    ordered = _pick_starters(players)
    ordered += [p for p in sorted(players, key=lambda p: p.overall or 0, reverse=True) if p not in ordered]
    used_numbers, used_names = set(), set()
    for p in ordered[: Tecnico.MAX_JOGADORES]:
        name = p.full_name
        if name in used_names:
            name = f"{name} ({p.jersey_number})"
        number = p.jersey_number or 0
        while number in used_numbers:
            number = (number + 1) % 100
        used_numbers.add(number)
        used_names.add(name)
        p_number = p.jersey_number
        p.jersey_number = number
        jogador = player_to_jogador(p, name)
        p.jersey_number = p_number
        tecnico.adicionar_jogador(jogador)
        built.player_ids[name] = p.id
        built.positions[name] = _position(p)
    return built


def build_coach(session: Session, team: Team | int) -> Tecnico:
    """Atalho para Web/TUI: só o Tecnico pronto para simular."""
    return build_team(session, team).coach
