"""Popula o banco com times e jogadores (fonte única para Web, Desktop e CLI)."""
from __future__ import annotations

import logging
import random
from typing import Optional

from sqlalchemy.orm import Session

from .models import Coach, Game, GameLog, Player, PlayerSeasonStats, Season, Team, TeamSeasonStats

logger = logging.getLogger(__name__)

NBA_TEAMS = [
    {'name': 'Lakers', 'abbreviation': 'LAL', 'city': 'Los Angeles', 'conference': 'West', 'division': 'Pacific', 'primary_color': '#552583', 'secondary_color': '#FDB927', 'arena': 'Crypto.com Arena', 'founded_year': 1947, 'championships': 17},
    {'name': 'Celtics', 'abbreviation': 'BOS', 'city': 'Boston', 'conference': 'East', 'division': 'Atlantic', 'primary_color': '#007A33', 'secondary_color': '#BA9653', 'arena': 'TD Garden', 'founded_year': 1946, 'championships': 17},
    {'name': 'Warriors', 'abbreviation': 'GSW', 'city': 'Golden State', 'conference': 'West', 'division': 'Pacific', 'primary_color': '#1D428A', 'secondary_color': '#FFC72C', 'arena': 'Chase Center', 'founded_year': 1946, 'championships': 7},
    {'name': 'Bulls', 'abbreviation': 'CHI', 'city': 'Chicago', 'conference': 'East', 'division': 'Central', 'primary_color': '#CE1141', 'secondary_color': '#000000', 'arena': 'United Center', 'founded_year': 1966, 'championships': 6},
    {'name': 'Spurs', 'abbreviation': 'SAS', 'city': 'San Antonio', 'conference': 'West', 'division': 'Southwest', 'primary_color': '#C4CED4', 'secondary_color': '#000000', 'arena': 'Frost Bank Center', 'founded_year': 1967, 'championships': 5},
    {'name': 'Heat', 'abbreviation': 'MIA', 'city': 'Miami', 'conference': 'East', 'division': 'Southeast', 'primary_color': '#98002E', 'secondary_color': '#F9A01B', 'arena': 'Kaseya Center', 'founded_year': 1988, 'championships': 3},
    {'name': 'Nets', 'abbreviation': 'BKN', 'city': 'Brooklyn', 'conference': 'East', 'division': 'Atlantic', 'primary_color': '#000000', 'secondary_color': '#FFFFFF', 'arena': 'Barclays Center', 'founded_year': 1967, 'championships': 0},
    {'name': 'Bucks', 'abbreviation': 'MIL', 'city': 'Milwaukee', 'conference': 'East', 'division': 'Central', 'primary_color': '#00471B', 'secondary_color': '#EEE1C6', 'arena': 'Fiserv Forum', 'founded_year': 1968, 'championships': 2},
    {'name': 'Suns', 'abbreviation': 'PHX', 'city': 'Phoenix', 'conference': 'West', 'division': 'Pacific', 'primary_color': '#1D1160', 'secondary_color': '#E56020', 'arena': 'Footprint Center', 'founded_year': 1968, 'championships': 0},
    {'name': 'Nuggets', 'abbreviation': 'DEN', 'city': 'Denver', 'conference': 'West', 'division': 'Northwest', 'primary_color': '#0E2240', 'secondary_color': '#FEC524', 'arena': 'Ball Arena', 'founded_year': 1967, 'championships': 1},
]

POSITIONS = ['PG', 'SG', 'SF', 'PF', 'C']
FIRST_NAMES = ['James', 'Stephen', 'Kevin', 'LeBron', 'Giannis', 'Luka', 'Nikola', 'Joel', 'Jayson', 'Damian', 'Kawhi', 'Anthony', 'Paul', 'Kyrie', 'Jimmy', 'Bam', 'Ja', 'Zion', 'Trae', 'Donovan', 'Devin', 'Bradley', 'Jrue', 'Khris', 'Klay', 'Draymond', 'Chris', 'DeMar', 'Zach', 'Julius', 'Fred', 'OG', 'Pascal', 'Scottie', 'Franz', 'Paolo', 'Cade', 'Jalen', 'Evan', 'Tyrese', 'LaMelo', 'Anthony', 'Tyler', 'Desmond', 'Josh', 'Jaren', 'Dillon', 'DeAnthony', 'Santi', 'Chet', 'Paolo', 'Jabari', 'Keegan', 'Bennedict', 'Jaden', 'Shaedon', 'Jalen', 'Jabari', 'Walker', 'Dyson', 'Ousmane', 'Jett', 'Trayce', 'Julian', 'Max', 'Kobe', 'Ausar', 'Amen', 'Bilal', 'Jarace', 'Taylor', 'Gradey', 'Keyonte', 'Brandon', 'Jordan', 'Noah', 'Jett', 'Kris', 'Julian', 'Toumani', 'Tidjane', 'Isaiah', 'Cody', 'Yves', 'Matas', 'Kasparas', 'Bobi', 'Juan', 'Pelle', 'Bobi', 'Adem', 'Tristan', 'Rob', 'Isaiah', 'Matas', 'Kasparas', 'Bobi', 'Juan', 'Pelle', 'Bobi', 'Adem', 'Tristan', 'Rob']

LAST_NAMES = ['Harden', 'Curry', 'Durant', 'James', 'Antetokounmpo', 'Doncic', 'Jokic', 'Embiid', 'Tatum', 'Lillard', 'Leonard', 'Davis', 'George', 'Irving', 'Butler', 'Adebayo', 'Morant', 'Williamson', 'Young', 'Mitchell', 'Booker', 'Beal', 'Holiday', 'Middleton', 'Thompson', 'Green', 'Paul', 'DeRozan', 'LaVine', 'Randle', 'VanVleet', 'Anunoby', 'Siakam', 'Barnes', 'Wagner', 'Banchero', 'Cunningham', 'Green', 'Mobley', 'Haliburton', 'Ball', 'Edwards', 'Bane', 'Brooks', 'Melton', 'Ayton', 'Clarke', 'Tillman', 'Aldama', 'Suggs', 'Banchero', 'Smith', 'Murray', 'Sharpe', 'Williams', 'Banchero', 'Ivey', 'Duren', 'Dieng', 'Sochan', 'Mathurin', 'Banchero', 'Henderson', 'Miller', 'Black', 'Whitmore', 'Clowney', 'Sensabaugh', 'Hawkins', 'Banchero', 'Henderson', 'Miller', 'Black', 'Whitmore', 'Clowney', 'Sensabaugh', 'Hawkins']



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

    for team_id, team in team_names.items():
        # Create 12-15 players per team
        num_players = rng.randint(12, 15)
        used_jerseys = set()
        for i in range(num_players):
            pos = positions[i % 5]
            fn = rng.choice(FIRST_NAMES)
            ln = rng.choice(LAST_NAMES)

            # Get unique jersey number
            jersey = rng.randint(0, 99)
            while jersey in used_jerseys:
                jersey = rng.randint(0, 99)
            used_jerseys.add(jersey)

            # Base attributes by position
            if pos == 'PG':
                attrs = {'ball_handling': 75, 'passing': 75, 'shooting_3': 70, 'speed': 75, 'perimeter_defense': 65, 'steal': 70, 'basketball_iq': 75, 'composure': 70, 'leadership': 70, 'shooting_2': 60, 'layup': 70}
            elif pos == 'SG':
                attrs = {'shooting_3': 80, 'shooting_2': 70, 'ball_handling': 65, 'perimeter_defense': 70, 'speed': 70, 'clutch': 70, 'passing': 60, 'offensive_rebound': 45, 'composure': 70}
            elif pos == 'SF':
                attrs = {'shooting_2': 70, 'shooting_3': 65, 'perimeter_defense': 70, 'interior_defense': 60, 'speed': 65, 'vertical': 70, 'ball_handling': 60, 'passing': 60, 'stamina': 70, 'offensive_rebound': 55, 'defensive_rebound': 60}
            elif pos == 'PF':
                attrs = {'interior_defense': 70, 'post_moves': 70, 'defensive_rebound': 75, 'offensive_rebound': 70, 'strength': 75, 'shooting_2': 65, 'block': 65, 'vertical': 65, 'stamina': 70}
            else:  # Center
                attrs = {'interior_defense': 80, 'block': 80, 'defensive_rebound': 85, 'offensive_rebound': 80, 'post_moves': 75, 'strength': 80, 'layup': 70, 'dunk': 75, 'stamina': 65}

            # Fill all attributes with defaults, then update with position-specific
            all_attrs = {
                'shooting_2': 50, 'shooting_3': 50, 'layup': 50, 'dunk': 50, 'post_moves': 50,
                'passing': 50, 'ball_handling': 50, 'offensive_rebound': 50,
                'perimeter_defense': 50, 'interior_defense': 50, 'steal': 50, 'block': 50, 'defensive_rebound': 50,
                'speed': 50, 'acceleration': 50, 'strength': 50, 'stamina': 50, 'vertical': 50, 'lateral_quickness': 50,
                'basketball_iq': 50, 'leadership': 50, 'composure': 50, 'consistency': 50, 'clutch': 50, 'work_ethic': 50,
            }
            all_attrs.update(attrs)

            # Add some randomness
            for k in all_attrs:
                all_attrs[k] = max(30, min(99, all_attrs[k] + rng.randint(-10, 10)))

            overall = sum(all_attrs.values()) // len(all_attrs)

            player = Player(
                team_id=team_id,
                first_name=fn,
                last_name=ln,
                jersey_number=jersey,
                position=pos,
                height_cm=rng.randint(180, 215),
                weight_kg=rng.randint(80, 125),
                wingspan_cm=rng.randint(190, 230),
                age=rng.randint(19, 38),
                nationality='USA',
                college=rng.choice(['Duke', 'Kentucky', 'Kansas', 'North Carolina', 'UCLA', 'Arizona', 'Gonzaga', 'Baylor', 'Villanova', 'Michigan', 'Texas', 'Florida', 'Ohio State', 'Tennessee', 'Arkansas', 'Creighton', 'Purdue', 'Houston', 'Alabama', 'Marquette']),
                contract_years=rng.randint(0, 5),
                annual_salary=rng.randint(1000000, 45000000),
                is_rookie_contract=rng.choice([True, False]),
                overall=overall,
                potential=rng.randint(overall, min(99, overall + 15)),
                development_trait=rng.choice(['slow', 'normal', 'fast', 'late_bloomer']),
                peak_age=rng.randint(25, 30),
                **all_attrs
            )
            session.add(player)

    # Create coaches
    for team_id, team in team_names.items():
        coach = Coach(
            team_id=team_id,
            name=f'Coach {rng.choice(LAST_NAMES)}',
            offensive_scheme=rng.choice(['motion', 'pick_and_roll', 'isolation', 'post_up', 'transition']),
            defensive_scheme=rng.choice(['individual', 'zone', 'press', 'switch', 'drop']),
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
