"""Popula o banco com times e jogadores (fonte única para Web, Desktop e CLI)."""
from __future__ import annotations

import logging
import random
from typing import Optional

from sqlalchemy.orm import Session

from .models import Coach, Game, GameLog, Player, PlayerSeasonStats, Season, Team, TeamSeasonStats

logger = logging.getLogger(__name__)

# Times fictícios (nenhuma marca real). Conferências e divisões só organizam a tabela.
TEAMS = [
    {'name': 'Tubarões', 'abbreviation': 'TUB', 'city': 'Porto Azul', 'conference': 'West', 'division': 'Pacífico', 'primary_color': '#0B6E99', 'secondary_color': '#F2C14E', 'arena': 'Arena do Cais', 'founded_year': 1961, 'championships': 6},
    {'name': 'Lobos', 'abbreviation': 'LOB', 'city': 'Serra Fria', 'conference': 'East', 'division': 'Atlântico', 'primary_color': '#3C4A5C', 'secondary_color': '#C9D1D9', 'arena': 'Ginásio da Montanha', 'founded_year': 1958, 'championships': 8},
    {'name': 'Fênix', 'abbreviation': 'FNX', 'city': 'Vale do Sol', 'conference': 'West', 'division': 'Pacífico', 'primary_color': '#D9480F', 'secondary_color': '#FFD43B', 'arena': 'Forno Arena', 'founded_year': 1972, 'championships': 3},
    {'name': 'Trovões', 'abbreviation': 'TRV', 'city': 'Nova Aurora', 'conference': 'East', 'division': 'Central', 'primary_color': '#5F3DC4', 'secondary_color': '#FCC419', 'arena': 'Centro Relâmpago', 'founded_year': 1966, 'championships': 4},
    {'name': 'Coiotes', 'abbreviation': 'COI', 'city': 'Terra Vermelha', 'conference': 'West', 'division': 'Sudoeste', 'primary_color': '#A0522D', 'secondary_color': '#F1E3C8', 'arena': 'Cânion Arena', 'founded_year': 1975, 'championships': 2},
    {'name': 'Marés', 'abbreviation': 'MAR', 'city': 'Costa Brava', 'conference': 'East', 'division': 'Sudeste', 'primary_color': '#0CA678', 'secondary_color': '#E6FCF5', 'arena': 'Pavilhão das Ondas', 'founded_year': 1988, 'championships': 1},
    {'name': 'Corvos', 'abbreviation': 'COR', 'city': 'Cidade Cinza', 'conference': 'East', 'division': 'Atlântico', 'primary_color': '#212529', 'secondary_color': '#E03131', 'arena': 'Torre Negra', 'founded_year': 1969, 'championships': 0},
    {'name': 'Bisões', 'abbreviation': 'BIS', 'city': 'Planalto', 'conference': 'East', 'division': 'Central', 'primary_color': '#5C3D2E', 'secondary_color': '#E9B872', 'arena': 'Campo Grande Arena', 'founded_year': 1968, 'championships': 2},
    {'name': 'Escorpiões', 'abbreviation': 'ESC', 'city': 'Areia Dourada', 'conference': 'West', 'division': 'Pacífico', 'primary_color': '#C92A2A', 'secondary_color': '#212529', 'arena': 'Duna Center', 'founded_year': 1980, 'championships': 0},
    {'name': 'Avalanche', 'abbreviation': 'AVA', 'city': 'Pico Branco', 'conference': 'West', 'division': 'Noroeste', 'primary_color': '#1864AB', 'secondary_color': '#A5D8FF', 'arena': 'Arena Glacial', 'founded_year': 1967, 'championships': 1},
]
NBA_TEAMS = TEAMS  # nome antigo mantido por compatibilidade

POSITIONS = ['PG', 'SG', 'SF', 'PF', 'C']

# Nomes fictícios (combinados aleatoriamente; nenhum jogador real)
FIRST_NAMES = [
    'Adrian', 'Andre', 'Bryce', 'Caleb', 'Cameron', 'Damon', 'Darius', 'Dorian', 'Elijah', 'Emeka',
    'Felix', 'Gabriel', 'Hakeem', 'Isaac', 'Jamal', 'Jaylen', 'Jerome', 'Jonah', 'Kai', 'Kendrick',
    'Lamar', 'Lucas', 'Malik', 'Marcus', 'Mateo', 'Micah', 'Nate', 'Nico', 'Omar', 'Quentin',
    'Rafael', 'Reggie', 'Roman', 'Rudy', 'Samir', 'Terrence', 'Theo', 'Tobias', 'Trent', 'Tyson',
    'Victor', 'Wesley', 'Xavier', 'Yuri', 'Zeke', 'Bruno', 'Dante', 'Enzo', 'Igor', 'Luan',
]
LAST_NAMES = [
    'Abernathy', 'Achebe', 'Alvarez', 'Bachman', 'Barlow', 'Brightwater', 'Calloway', 'Castellan', 'Dawkins',
    'Delacroix', 'Ellison', 'Fairbanks', 'Fontaine', 'Garrow', 'Halvorsen', 'Hargrove', 'Ibekwe', 'Jansen',
    'Kingsley', 'Kovac', 'Langford', 'Lindqvist', 'Mabry', 'Marchetti', 'Mbeki', 'Novak', 'Okafor-Reyes',
    'Oyelaran', 'Pemberton', 'Quarles', 'Radovic', 'Rosales', 'Sandoval', 'Sterling', 'Tavares', 'Thornbury',
    'Underwood', 'Valcourt', 'Vasquez', 'Whitlock', 'Wexler', 'Yamamoto', 'Zubac-Hill', 'Azevedo', 'Brandt',
    'Cordeiro', 'Drummond-Ray', 'Esposito', 'Faulkner', 'Galvão',
]

# Perfil relativo de cada posição (somado ao nível do jogador)
POSITION_PROFILE = {
    'PG': {'ball_handling': 12, 'passing': 12, 'shooting_3': 4, 'speed': 10, 'acceleration': 10, 'steal': 6,
           'basketball_iq': 6, 'perimeter_defense': 2, 'interior_defense': -18, 'block': -22, 'strength': -12,
           'offensive_rebound': -22, 'defensive_rebound': -16, 'post_moves': -20, 'dunk': -12, 'vertical': 0},
    'SG': {'shooting_3': 10, 'shooting_2': 6, 'ball_handling': 4, 'speed': 6, 'perimeter_defense': 4,
           'clutch': 4, 'interior_defense': -12, 'block': -16, 'strength': -6, 'offensive_rebound': -16,
           'defensive_rebound': -10, 'post_moves': -14, 'passing': -2},
    'SF': {'shooting_2': 4, 'perimeter_defense': 6, 'vertical': 4, 'stamina': 4, 'lateral_quickness': 4,
           'block': -6, 'offensive_rebound': -6, 'defensive_rebound': 0, 'passing': -4},
    'PF': {'interior_defense': 8, 'post_moves': 8, 'defensive_rebound': 10, 'offensive_rebound': 8,
           'strength': 10, 'block': 6, 'dunk': 6, 'shooting_3': -8, 'ball_handling': -12, 'passing': -8,
           'speed': -8, 'steal': -6, 'perimeter_defense': -6},
    'C': {'interior_defense': 14, 'block': 16, 'defensive_rebound': 16, 'offensive_rebound': 14, 'strength': 14,
          'post_moves': 10, 'layup': 6, 'dunk': 12, 'shooting_3': -20, 'ball_handling': -20, 'passing': -10,
          'speed': -14, 'acceleration': -14, 'steal': -10, 'perimeter_defense': -14, 'lateral_quickness': -14},
}
HEIGHT_RANGE = {'PG': (183, 193), 'SG': (190, 198), 'SF': (197, 205), 'PF': (202, 209), 'C': (207, 218)}
ALL_ATTRS = [
    'shooting_2', 'shooting_3', 'layup', 'dunk', 'post_moves', 'passing', 'ball_handling', 'offensive_rebound',
    'perimeter_defense', 'interior_defense', 'steal', 'block', 'defensive_rebound',
    'speed', 'acceleration', 'strength', 'stamina', 'vertical', 'lateral_quickness',
    'basketball_iq', 'leadership', 'composure', 'consistency', 'clutch', 'work_ethic',
]
# Atributos que mais pesam no overall de cada posição
OVERALL_KEYS = {
    'PG': ['ball_handling', 'passing', 'shooting_3', 'shooting_2', 'layup', 'speed', 'perimeter_defense', 'basketball_iq'],
    'SG': ['shooting_3', 'shooting_2', 'layup', 'ball_handling', 'perimeter_defense', 'speed', 'basketball_iq'],
    'SF': ['shooting_2', 'shooting_3', 'layup', 'perimeter_defense', 'defensive_rebound', 'vertical', 'basketball_iq'],
    'PF': ['shooting_2', 'layup', 'post_moves', 'interior_defense', 'defensive_rebound', 'offensive_rebound', 'strength'],
    'C': ['layup', 'dunk', 'post_moves', 'interior_defense', 'block', 'defensive_rebound', 'offensive_rebound', 'strength'],
}
# Elenco de 14: posição e faixa de nível de cada vaga (titulares, rotação, fim de banco)
ROSTER_TEMPLATE = [
    ('PG', 72, 82), ('SG', 72, 82), ('SF', 72, 82), ('PF', 70, 80), ('C', 70, 80),
    ('PG', 63, 72), ('SG', 63, 72), ('SF', 63, 72), ('PF', 62, 71), ('C', 62, 71),
    ('SG', 54, 63), ('SF', 54, 63), ('PF', 52, 62), ('C', 52, 62),
]


def overall_rating(pos: str, attrs: dict) -> int:
    keys = OVERALL_KEYS[pos]
    return max(40, min(99, round(sum(attrs[k] for k in keys) / len(keys)) - 5))


def generate_player(rng: random.Random, pos: str, level: float) -> dict:
    """Gera atributos coerentes com a posição e o nível (40-95)."""
    prof = POSITION_PROFILE[pos]
    attrs = {k: int(max(25, min(99, round(level + prof.get(k, 0) + rng.gauss(0, 5))))) for k in ALL_ATTRS}
    lo, hi = HEIGHT_RANGE[pos]
    height = rng.randint(lo, hi)
    return {
        **attrs,
        'height_cm': height,
        'weight_kg': int(height * 0.52 - 5 + rng.randint(-6, 8)),
        'wingspan_cm': height + rng.randint(0, 14),
    }


def clear_database(session: Session) -> None:
    """Apaga todos os dados (times, jogadores, jogos, temporadas)."""
    for model in (GameLog, PlayerSeasonStats, TeamSeasonStats, Game, Season, Player, Coach, Team):
        session.query(model).delete()
    session.commit()


def seed_database(session: Session, reset: bool = False, seed: Optional[int] = None) -> bool:
    """Popula o banco. Retorna True se inseriu dados, False se já estava populado."""
    if reset:
        clear_database(session)
    elif session.query(Team).count() > 0:
        return False

    rng = random.Random(seed)
    positions = POSITIONS
    for t_data in NBA_TEAMS:
        session.add(Team(**t_data))
    session.commit()
    team_names = {t.id: t for t in session.query(Team).all()}

    used_names = set()
    for team_id, team in team_names.items():
        star_slot = rng.randrange(5)  # cada time tem uma estrela entre os titulares
        used_jerseys = set()
        for slot, (pos, lo, hi) in enumerate(ROSTER_TEMPLATE):
            level = rng.uniform(85, 93) if slot == star_slot else rng.uniform(lo, hi)
            data = generate_player(rng, pos, level)
            overall = overall_rating(pos, {k: data[k] for k in ALL_ATTRS})
            fn, ln = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
            while (fn, ln) in used_names:
                fn, ln = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
            used_names.add((fn, ln))
            jersey = rng.randint(0, 99)
            while jersey in used_jerseys:
                jersey = rng.randint(0, 99)
            used_jerseys.add(jersey)
            age = rng.randint(19, 36)
            salary = int(1_100_000 + max(0, overall - 50) ** 2.4 * 4_500)  # valor de mercado cresce com o OVR
            session.add(Player(
                team_id=team_id, first_name=fn, last_name=ln, jersey_number=jersey, position=pos,
                age=age, nationality='USA',
                college=rng.choice(['Duke', 'Kentucky', 'Kansas', 'North Carolina', 'UCLA', 'Arizona', 'Gonzaga',
                                    'Baylor', 'Villanova', 'Michigan', 'Texas', 'Florida', 'Houston', 'Purdue']),
                contract_years=rng.randint(1, 5), annual_salary=min(salary, 55_000_000),
                is_rookie_contract=age <= 22, overall=overall,
                potential=min(99, overall + max(0, 27 - age) * rng.randint(1, 3)),
                development_trait=rng.choice(['slow', 'normal', 'fast', 'late_bloomer']),
                peak_age=rng.randint(25, 30), **data,
            ))

    # Create coaches
    for team_id, team in team_names.items():
        coach = Coach(
            team_id=team_id,
            name=f'Coach {rng.choice(LAST_NAMES)}',
            offensive_scheme=rng.choice(['motion_offense', 'pick_and_roll', 'iso', 'post_up', 'transicao', 'triangle']),
            defensive_scheme=rng.choice(['individual', 'zona_2_3', 'hedge', 'drop', 'individual']),
            pace=rng.randint(40, 80),
            three_point_rate=rng.randint(25, 50),
            inside_rate=rng.randint(30, 60),
            defensive_pressure=rng.randint(30, 70),
            offensive_rebound_rate=rng.randint(30, 70),
        )
        session.add(coach)

    session.commit()
    logger.info("Banco populado: %d times, %d jogadores",
                session.query(Team).count(), session.query(Player).count())
    return True
