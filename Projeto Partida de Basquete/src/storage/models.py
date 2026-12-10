"""SQLAlchemy models for persistence."""

from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, ForeignKey,
    Text, JSON, Enum as SQLEnum, Index, UniqueConstraint, CheckConstraint
)
from sqlalchemy.orm import relationship, declarative_base
from sqlalchemy.sql import func
from datetime import datetime
from enum import Enum as PyEnum
import json


Base = declarative_base()


class PositionEnum(PyEnum):
    PG = "PG"
    SG = "SG"
    SF = "SF"
    PF = "PF"
    C = "C"


class GameModeEnum(PyEnum):
    EXHIBITION = "exhibition"
    SEASON = "season"
    PLAYOFFS = "playoffs"
    TOURNAMENT = "tournament"
    CAREER = "career"


class Team(Base):
    """Time de basquete."""
    __tablename__ = "teams"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True)
    abbreviation = Column(String(3), nullable=False, unique=True)  # ex: TUB, LOB
    city = Column(String(50), nullable=False)
    conference = Column(String(20))  # East, West
    division = Column(String(30))
    primary_color = Column(String(7), default="#000000")  # hex
    secondary_color = Column(String(7), default="#FFFFFF")
    logo_path = Column(String(255))
    arena = Column(String(100))
    founded_year = Column(Integer)
    championships = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)

    # Salary cap
    salary_cap = Column(Float, default=136000000)  # NBA salary cap
    luxury_tax = Column(Float, default=165000000)

    # Relationships
    players = relationship("Player", back_populates="team", cascade="all, delete-orphan")
    coaches = relationship("Coach", back_populates="team", cascade="all, delete-orphan")
    home_games = relationship("Game", foreign_keys="Game.home_team_id", back_populates="home_team")
    away_games = relationship("Game", foreign_keys="Game.away_team_id", back_populates="away_team")
    season_stats = relationship("TeamSeasonStats", back_populates="team", cascade="all, delete-orphan")

    # Timestamps
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    def __repr__(self):
        return f"<Team {self.abbreviation} - {self.name}>"


class Coach(Base):
    """Técnico."""
    __tablename__ = "coaches"

    id = Column(Integer, primary_key=True, autoincrement=True)
    team_id = Column(Integer, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(100), nullable=False)
    registration = Column(String(50))

    # Táticas preferidas
    offensive_scheme = Column(String(30), default="motion")
    defensive_scheme = Column(String(30), default="individual")
    pace = Column(Integer, default=50)  # 0-100
    three_point_rate = Column(Integer, default=35)
    inside_rate = Column(Integer, default=50)
    defensive_pressure = Column(Integer, default=50)
    offensive_rebound_rate = Column(Integer, default=50)

    # Carreira
    career_wins = Column(Integer, default=0)
    career_losses = Column(Integer, default=0)
    championships = Column(Integer, default=0)
    coach_of_year = Column(Integer, default=0)

    # Relacionamentos
    team = relationship("Team", back_populates="coaches")

    # Timestamps
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    def __repr__(self):
        return f"<Coach {self.name}>"


class Player(Base):
    """Jogador."""
    __tablename__ = "players"

    id = Column(Integer, primary_key=True, autoincrement=True)
    team_id = Column(Integer, ForeignKey("teams.id", ondelete="SET NULL"))

    # Info básica
    first_name = Column(String(50), nullable=False)
    last_name = Column(String(50), nullable=False)
    jersey_number = Column(Integer, nullable=False)
    position = Column(SQLEnum(PositionEnum), nullable=False)

    # Físicos
    height_cm = Column(Integer)  # cm
    weight_kg = Column(Integer)  # kg
    wingspan_cm = Column(Integer)  # envergadura
    birth_date = Column(DateTime)
    age = Column(Integer)
    nationality = Column(String(50))
    college = Column(String(100))

    # Contrato
    contract_years = Column(Integer, default=0)
    contract_value = Column(Float, default=0)  # valor total
    annual_salary = Column(Float, default=0)
    is_rookie_contract = Column(Boolean, default=False)
    is_max_contract = Column(Boolean, default=False)
    bird_rights = Column(Boolean, default=False)

    # Status
    is_active = Column(Boolean, default=True)
    is_injured = Column(Boolean, default=False)
    injury_type = Column(String(50))
    injury_weeks_remaining = Column(Integer, default=0)
    morale = Column(Integer, default=70)  # 0-100
    overall = Column(Integer, default=50)  # Calculated overall rating

    # Atributos (0-99)
    # Ofensivos
    shooting_2 = Column(Integer, default=50)
    shooting_3 = Column(Integer, default=50)
    layup = Column(Integer, default=50)
    dunk = Column(Integer, default=50)
    post_moves = Column(Integer, default=50)
    passing = Column(Integer, default=50)
    ball_handling = Column(Integer, default=50)
    offensive_rebound = Column(Integer, default=50)

    # Defensivos
    perimeter_defense = Column(Integer, default=50)
    interior_defense = Column(Integer, default=50)
    steal = Column(Integer, default=50)
    block = Column(Integer, default=50)
    defensive_rebound = Column(Integer, default=50)

    # Físicos/Atléticos
    speed = Column(Integer, default=50)
    acceleration = Column(Integer, default=50)
    strength = Column(Integer, default=50)
    stamina = Column(Integer, default=50)
    vertical = Column(Integer, default=50)
    lateral_quickness = Column(Integer, default=50)

    # Mentais
    basketball_iq = Column(Integer, default=50)
    leadership = Column(Integer, default=50)
    composure = Column(Integer, default=50)
    consistency = Column(Integer, default=50)
    clutch = Column(Integer, default=50)
    work_ethic = Column(Integer, default=50)

    # Potencial/Desenvolvimento
    potential = Column(Integer, default=70)  # teto máximo
    development_trait = Column(String(20), default="normal")  # slow, normal, fast, late_bloomer
    peak_age = Column(Integer, default=27)

    # Badges/Especialidades (JSON)
    badges = Column(JSON, default=list)

    # Estatísticas de carreira
    games_played = Column(Integer, default=0)
    career_pts = Column(Float, default=0)
    career_reb = Column(Float, default=0)
    career_ast = Column(Float, default=0)
    career_stl = Column(Float, default=0)
    career_blk = Column(Float, default=0)

    # Relacionamentos
    team = relationship("Team", back_populates="players")
    season_stats = relationship("PlayerSeasonStats", back_populates="player", cascade="all, delete-orphan")
    game_logs = relationship("GameLog", back_populates="player", cascade="all, delete-orphan")

    # Constraints
    __table_args__ = (
        UniqueConstraint('team_id', 'jersey_number', name='unique_jersey_per_team'),
        CheckConstraint('jersey_number >= 0 AND jersey_number <= 99', name='valid_jersey'),
    )

    # Timestamps
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    def _get_position_weights(self):
        if self.position == PositionEnum.PG:
            return {
                'ball_handling': 0.15, 'passing': 0.15, 'shooting_3': 0.12,
                'speed': 0.10, 'perimeter_defense': 0.10, 'steal': 0.08,
                'basketball_iq': 0.10, 'composure': 0.08, 'leadership': 0.07,
                'shooting_2': 0.03, 'layup': 0.02,
            }
        elif self.position == PositionEnum.SG:
            return {
                'shooting_3': 0.15, 'shooting_2': 0.12, 'ball_handling': 0.10,
                'perimeter_defense': 0.12, 'speed': 0.10, 'clutch': 0.08,
                'passing': 0.07, 'offensive_rebound': 0.05, 'composure': 0.06,
            }
        elif self.position == PositionEnum.SF:
            return {
                'shooting_2': 0.12, 'shooting_3': 0.12, 'perimeter_defense': 0.12,
                'interior_defense': 0.10, 'speed': 0.08, 'vertical': 0.08,
                'ball_handling': 0.07, 'passing': 0.07, 'stamina': 0.07,
                'offensive_rebound': 0.05, 'defensive_rebound': 0.05,
            }
        elif self.position == PositionEnum.PF:
            return {
                'interior_defense': 0.15, 'post_moves': 0.12, 'defensive_rebound': 0.12,
                'offensive_rebound': 0.10, 'strength': 0.10, 'shooting_2': 0.10,
                'block': 0.08, 'vertical': 0.07, 'stamina': 0.06,
            }
        else:  # Center
            return {
                'interior_defense': 0.15, 'block': 0.14, 'defensive_rebound': 0.13,
                'offensive_rebound': 0.12, 'post_moves': 0.10, 'strength': 0.10,
                'layup': 0.08, 'dunk': 0.07, 'stamina': 0.06,
            }

    def __repr__(self):
        return f"<Player {self.full_name} #{self.jersey_number} {self.position.value}>"


class Game(Base):
    """Partida."""
    __tablename__ = "games"

    id = Column(Integer, primary_key=True, autoincrement=True)
    game_id = Column(String(50), unique=True, nullable=False)  # ex: GAME_20240115_001

    # Times
    home_team_id = Column(Integer, ForeignKey("teams.id"), nullable=False)
    away_team_id = Column(Integer, ForeignKey("teams.id"), nullable=False)

    # Placar
    home_score = Column(Integer, default=0)
    away_score = Column(Integer, default=0)
    home_q1 = Column(Integer, default=0)
    home_q2 = Column(Integer, default=0)
    home_q3 = Column(Integer, default=0)
    home_q4 = Column(Integer, default=0)
    home_ot = Column(Integer, default=0)
    away_q1 = Column(Integer, default=0)
    away_q2 = Column(Integer, default=0)
    away_q3 = Column(Integer, default=0)
    away_q4 = Column(Integer, default=0)
    away_ot = Column(Integer, default=0)

    # Metadados
    mode = Column(SQLEnum(GameModeEnum), default=GameModeEnum.EXHIBITION)
    season_id = Column(Integer, ForeignKey("seasons.id"))
    week = Column(Integer)
    is_playoffs = Column(Boolean, default=False)
    playoff_round = Column(String(20))
    game_number_in_series = Column(Integer)

    # Configuração
    quarter_length = Column(Integer, default=12)
    overtime_length = Column(Integer, default=5)

    # Estatísticas agregadas
    home_fg_pct = Column(Float)
    away_fg_pct = Column(Float)
    home_3p_pct = Column(Float)
    away_3p_pct = Column(Float)
    home_ft_pct = Column(Float)
    away_ft_pct = Column(Float)
    home_rebounds = Column(Integer)
    away_rebounds = Column(Integer)
    home_assists = Column(Integer)
    away_assists = Column(Integer)
    home_turnovers = Column(Integer)
    away_turnovers = Column(Integer)
    home_fouls = Column(Integer)
    away_fouls = Column(Integer)

    # MVP
    mvp_player_id = Column(Integer, ForeignKey("players.id"))

    # Dados detalhados (JSON)
    play_by_play = Column(JSON)
    momentum_data = Column(JSON)
    box_score = Column(JSON)

    # Relacionamentos
    home_team = relationship("Team", foreign_keys=[home_team_id], back_populates="home_games")
    away_team = relationship("Team", foreign_keys=[away_team_id], back_populates="away_games")
    mvp = relationship("Player")
    season = relationship("Season", back_populates="games")
    player_logs = relationship("GameLog", back_populates="game", cascade="all, delete-orphan")

    # Timestamps
    played_at = Column(DateTime, default=func.now())
    created_at = Column(DateTime, default=func.now())

    @property
    def winner_id(self):
        return self.home_team_id if self.home_score > self.away_score else self.away_team_id

    @property
    def loser_id(self):
        return self.away_team_id if self.home_score > self.away_score else self.home_team_id

    def __repr__(self):
        return f"<Game {self.home_team_id} vs {self.away_team_id} - {self.home_score}-{self.away_score}>"


class GameLog(Base):
    """Log de estatísticas de um jogador em uma partida."""
    __tablename__ = "game_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    game_id = Column(Integer, ForeignKey("games.id", ondelete="CASCADE"), nullable=False)
    player_id = Column(Integer, ForeignKey("players.id", ondelete="CASCADE"), nullable=False)
    team_id = Column(Integer, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)

    # Minutos
    minutes = Column(Float, default=0)
    seconds_played = Column(Integer, default=0)

    # Arremessos
    fgm = Column(Integer, default=0)  # field goals made
    fga = Column(Integer, default=0)  # field goals attempted
    fg3m = Column(Integer, default=0)
    fg3a = Column(Integer, default=0)
    ftm = Column(Integer, default=0)
    fta = Column(Integer, default=0)

    # Estatísticas
    points = Column(Integer, default=0)
    offensive_rebounds = Column(Integer, default=0)
    defensive_rebounds = Column(Integer, default=0)
    assists = Column(Integer, default=0)
    steals = Column(Integer, default=0)
    blocks = Column(Integer, default=0)
    turnovers = Column(Integer, default=0)
    personal_fouls = Column(Integer, default=0)
    technical_fouls = Column(Integer, default=0)
    flagrant_fouls = Column(Integer, default=0)

    # Avançadas
    plus_minus = Column(Integer, default=0)
    usage_rate = Column(Float)
    true_shooting_pct = Column(Float)
    offensive_rating = Column(Float)
    defensive_rating = Column(Float)

    # Shot chart data (JSON)
    shot_chart = Column(JSON)

    # Status
    started = Column(Boolean, default=False)
    dnp_reason = Column(String(50))  # DNP-CD, DNP-Injury, etc.

    # Relacionamentos
    game = relationship("Game", back_populates="player_logs")
    player = relationship("Player", back_populates="game_logs")
    team = relationship("Team")

    # Timestamps
    created_at = Column(DateTime, default=func.now())

    @property
    def rebounds(self):
        return self.offensive_rebounds + self.defensive_rebounds

    @property
    def fg_pct(self):
        return round(self.fgm / self.fga * 100, 1) if self.fga > 0 else 0

    @property
    def fg3_pct(self):
        return round(self.fg3m / self.fg3a * 100, 1) if self.fg3a > 0 else 0

    @property
    def ft_pct(self):
        return round(self.ftm / self.fta * 100, 1) if self.fta > 0 else 0

    def __repr__(self):
        return f"<GameLog {self.player_id} - {self.points}pts {self.rebounds}reb {self.assists}ast>"


class Season(Base):
    """Temporada."""
    __tablename__ = "seasons"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False)  # ex: "2024-25 NBA Season"
    year_start = Column(Integer, nullable=False)
    year_end = Column(Integer, nullable=False)

    # Configuração
    num_teams = Column(Integer, default=30)
    games_per_team = Column(Integer, default=82)
    playoff_teams = Column(Integer, default=16)

    # Status
    is_active = Column(Boolean, default=False)
    is_completed = Column(Boolean, default=False)
    current_week = Column(Integer, default=0)
    current_phase = Column(String(20), default="preseason")  # preseason, regular, playoffs, finals, offseason

    # Salary cap
    salary_cap = Column(Float, default=136000000)
    luxury_tax = Column(Float, default=165000000)

    # Campeão
    champion_team_id = Column(Integer, ForeignKey("teams.id"))
    finals_mvp_id = Column(Integer, ForeignKey("players.id"))

    # Relacionamentos
    champion = relationship("Team")
    finals_mvp = relationship("Player")
    games = relationship("Game", back_populates="season")
    team_stats = relationship("TeamSeasonStats", back_populates="season", cascade="all, delete-orphan")
    player_stats = relationship("PlayerSeasonStats", back_populates="season", cascade="all, delete-orphan")
    awards = relationship("SeasonAward", back_populates="season", cascade="all, delete-orphan")

    # Timestamps
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    def __repr__(self):
        return f"<Season {self.name}>"


class TeamSeasonStats(Base):
    """Estatísticas de time por temporada."""
    __tablename__ = "team_season_stats"

    id = Column(Integer, primary_key=True, autoincrement=True)
    season_id = Column(Integer, ForeignKey("seasons.id", ondelete="CASCADE"), nullable=False)
    team_id = Column(Integer, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)

    # Record
    wins = Column(Integer, default=0)
    losses = Column(Integer, default=0)
    win_pct = Column(Float, default=0)
    conference_rank = Column(Integer)
    division_rank = Column(Integer)

    # Pontuação
    points_per_game = Column(Float)
    opp_points_per_game = Column(Float)
    net_rating = Column(Float)
    offensive_rating = Column(Float)
    defensive_rating = Column(Float)
    pace = Column(Float)

    # Arremessos
    fg_pct = Column(Float)
    fg3_pct = Column(Float)
    ft_pct = Column(Float)
    fg3a_per_game = Column(Float)
    fga_per_game = Column(Float)
    fta_per_game = Column(Float)

    # Outras stats
    rebounds_per_game = Column(Float)
    assists_per_game = Column(Float)
    turnovers_per_game = Column(Float)
    steals_per_game = Column(Float)
    blocks_per_game = Column(Float)
    personal_fouls_per_game = Column(Float)

    # Situacionais
    home_wins = Column(Integer, default=0)
    home_losses = Column(Integer, default=0)
    away_wins = Column(Integer, default=0)
    away_losses = Column(Integer, default=0)
    vs_east_wins = Column(Integer, default=0)
    vs_east_losses = Column(Integer, default=0)
    vs_west_wins = Column(Integer, default=0)
    vs_west_losses = Column(Integer, default=0)
    ot_wins = Column(Integer, default=0)
    ot_losses = Column(Integer, default=0)

    # Streaks
    current_streak = Column(String(10))
    longest_win_streak = Column(Integer, default=0)
    longest_loss_streak = Column(Integer, default=0)

    # Playoffs
    made_playoffs = Column(Boolean, default=False)
    playoff_seed = Column(Integer)
    playoff_run = Column(String(20))  # R1, R2, CF, F, Champion

    # Relacionamentos
    season = relationship("Season", back_populates="team_stats")
    team = relationship("Team", back_populates="season_stats")

    __table_args__ = (
        UniqueConstraint('season_id', 'team_id', name='unique_team_season'),
    )

    def __repr__(self):
        return f"<TeamSeasonStats {self.team_id} - {self.wins}-{self.losses}>"


class PlayerSeasonStats(Base):
    """Estatísticas de jogador por temporada."""
    __tablename__ = "player_season_stats"

    id = Column(Integer, primary_key=True, autoincrement=True)
    season_id = Column(Integer, ForeignKey("seasons.id", ondelete="CASCADE"), nullable=False)
    player_id = Column(Integer, ForeignKey("players.id", ondelete="CASCADE"), nullable=False)
    team_id = Column(Integer, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)

    # Jogos
    games_played = Column(Integer, default=0)
    games_started = Column(Integer, default=0)
    minutes_per_game = Column(Float)
    total_minutes = Column(Float)

    # Arremessos
    fgm = Column(Integer, default=0)
    fga = Column(Integer, default=0)
    fg_pct = Column(Float)
    fg3m = Column(Integer, default=0)
    fg3a = Column(Integer, default=0)
    fg3_pct = Column(Float)
    ftm = Column(Integer, default=0)
    fta = Column(Integer, default=0)
    ft_pct = Column(Float)
    efg_pct = Column(Float)
    ts_pct = Column(Float)

    # Pontuação
    points_per_game = Column(Float)
    total_points = Column(Integer, default=0)

    # Rebotes
    offensive_rebounds = Column(Integer, default=0)
    defensive_rebounds = Column(Integer, default=0)
    rebounds_per_game = Column(Float)

    # Outras
    assists = Column(Integer, default=0)
    assists_per_game = Column(Float)
    steals = Column(Integer, default=0)
    steals_per_game = Column(Float)
    blocks = Column(Integer, default=0)
    blocks_per_game = Column(Float)
    turnovers = Column(Integer, default=0)
    turnovers_per_game = Column(Float)
    personal_fouls = Column(Integer, default=0)

    # Avançadas
    usage_rate = Column(Float)
    per = Column(Float)  # Player Efficiency Rating
    win_shares = Column(Float)
    vorp = Column(Float)  # Value Over Replacement Player
    bpm = Column(Float)  # Box Plus/Minus
    offensive_rating = Column(Float)
    defensive_rating = Column(Float)
    net_rating = Column(Float)

    # Shot distribution
    shot_distribution = Column(JSON)  # % de arremessos por zona

    # Prêmios
    all_star = Column(Boolean, default=False)
    all_nba_team = Column(String(10))  # First, Second, Third
    all_defensive_team = Column(String(10))
    mvp_votes = Column(Integer, default=0)
    dpoy_votes = Column(Integer, default=0)
    roy_votes = Column(Integer, default=0)
    mip_votes = Column(Integer, default=0)
    sixth_man_votes = Column(Integer, default=0)

    # Relacionamentos
    season = relationship("Season", back_populates="player_stats")
    player = relationship("Player", back_populates="season_stats")
    team = relationship("Team")

    __table_args__ = (
        UniqueConstraint('season_id', 'player_id', name='unique_player_season'),
    )

    def __repr__(self):
        return f"<PlayerSeasonStats {self.player_id} - {self.points_per_game:.1f} PPG>"


class SeasonAward(Base):
    """Prêmios da temporada."""
    __tablename__ = "season_awards"

    id = Column(Integer, primary_key=True, autoincrement=True)
    season_id = Column(Integer, ForeignKey("seasons.id", ondelete="CASCADE"), nullable=False)
    award_type = Column(String(30), nullable=False)  # MVP, DPOY, ROY, MIP, 6MOY, COY, FMVP
    winner_id = Column(Integer, ForeignKey("players.id"))
    team_id = Column(Integer, ForeignKey("teams.id"))
    votes = Column(Integer, default=0)
    voting_results = Column(JSON)  # top 5 com votos

    season = relationship("Season", back_populates="awards")
    winner = relationship("Player")
    team = relationship("Team")

    __table_args__ = (
        UniqueConstraint('season_id', 'award_type', name='unique_award_per_season'),
    )

    def __repr__(self):
        return f"<SeasonAward {self.award_type} - {self.winner_id}>"


class DraftClass(Base):
    """Classe de draft."""
    __tablename__ = "draft_classes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    season_id = Column(Integer, ForeignKey("seasons.id", ondelete="CASCADE"), nullable=False)
    year = Column(Integer, nullable=False)

    # Prospects (JSON com lista de jogadores)
    prospects = Column(JSON)

    # Ordem do draft
    draft_order = Column(JSON)  # lista de team_ids na ordem

    # Resultados
    drafted_players = Column(JSON)  # pick -> player_id

    is_completed = Column(Boolean, default=False)

    season = relationship("Season")

    def __repr__(self):
        return f"<DraftClass {self.year}>"


class Transaction(Base):
    """Transações (trades, free agency, waivers)."""
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    season_id = Column(Integer, ForeignKey("seasons.id", ondelete="CASCADE"))
    date = Column(DateTime, default=func.now())
    transaction_type = Column(String(20))  # trade, signing, waiver, extension

    # Teams involved
    team_from_id = Column(Integer, ForeignKey("teams.id"))
    team_to_id = Column(Integer, ForeignKey("teams.id"))

    # Players/picks involved
    players_involved = Column(JSON)  # lista de player_ids
    picks_involved = Column(JSON)  # lista de picks

    # Detalhes
    details = Column(Text)
    salary_matched = Column(Boolean, default=True)

    season = relationship("Season")
    team_from = relationship("Team", foreign_keys=[team_from_id])
    team_to = relationship("Team", foreign_keys=[team_to_id])

    def __repr__(self):
        return f"<Transaction {self.transaction_type} - {self.date}>"

class ScheduledGame(Base):
    """Jogo agendado no calendário de uma temporada (temporada regular ou playoffs)."""
    __tablename__ = "scheduled_games"

    id = Column(Integer, primary_key=True, autoincrement=True)
    season_id = Column(Integer, ForeignKey("seasons.id", ondelete="CASCADE"), nullable=False)
    day = Column(Integer, nullable=False)
    home_team_id = Column(Integer, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)
    away_team_id = Column(Integer, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)
    stage = Column(String(20), default="regular")  # regular, R1, SF, F
    series_key = Column(String(30))
    game_db_id = Column(Integer, ForeignKey("games.id", ondelete="SET NULL"))

    home_team = relationship("Team", foreign_keys=[home_team_id])
    away_team = relationship("Team", foreign_keys=[away_team_id])
    game = relationship("Game", foreign_keys=[game_db_id])

    @property
    def is_played(self) -> bool:
        return self.game_db_id is not None


# ==================== FANTASY (estilo Cartola) ====================

class FantasyUser(Base):
    """Cartoleiro: conta do jogo de fantasy."""
    __tablename__ = "fantasy_users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(30), unique=True, nullable=False, index=True)
    team_name = Column(String(40), nullable=False)
    password_hash = Column(String(128), nullable=False)
    salt = Column(String(64), nullable=False)
    token_hash = Column(String(64), unique=True, index=True)
    balance = Column(Float, default=100.0)  # patrimônio em cartoletas (C$)
    total_points = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)
    email = Column(String(120), index=True)  # opcional, para recuperar a senha
    failed_logins = Column(Integer, default=0)
    locked_until = Column(DateTime)
    reset_token_hash = Column(String(64), index=True)
    reset_expires = Column(DateTime)


class FantasyPushSubscription(Base):
    """Assinatura de notificações push de um aparelho."""
    __tablename__ = "fantasy_push_subscriptions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("fantasy_users.id", ondelete="CASCADE"), nullable=False, index=True)
    endpoint = Column(Text, nullable=False, unique=True)
    p256dh = Column(String(200), nullable=False)
    auth = Column(String(60), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class FantasyRound(Base):
    """Rodada = um dia do calendário da temporada (cada time joga uma vez)."""
    __tablename__ = "fantasy_rounds"

    id = Column(Integer, primary_key=True, autoincrement=True)
    season_id = Column(Integer, ForeignKey("seasons.id", ondelete="CASCADE"), nullable=False)
    number = Column(Integer, nullable=False)  # = ScheduledGame.day
    status = Column(String(10), default="open")  # open (mercado aberto), closed (pontuada)
    closed_at = Column(DateTime)

    __table_args__ = (UniqueConstraint("season_id", "number", name="uq_fantasy_round"),)


class FantasyPlayerPrice(Base):
    """Preço atual e médias de cada jogador no mercado."""
    __tablename__ = "fantasy_prices"

    player_id = Column(Integer, ForeignKey("players.id", ondelete="CASCADE"), primary_key=True)
    price = Column(Float, nullable=False)
    last_points = Column(Float, default=0.0)
    last_variation = Column(Float, default=0.0)
    avg_points = Column(Float, default=0.0)
    games = Column(Integer, default=0)

    player = relationship("Player")


class FantasyPlayerScore(Base):
    """Pontuação de um jogador numa rodada (com o scout que a gerou)."""
    __tablename__ = "fantasy_player_scores"

    id = Column(Integer, primary_key=True, autoincrement=True)
    round_id = Column(Integer, ForeignKey("fantasy_rounds.id", ondelete="CASCADE"), nullable=False, index=True)
    player_id = Column(Integer, ForeignKey("players.id", ondelete="CASCADE"), nullable=False)
    points = Column(Float, default=0.0)
    minutes = Column(Float, default=0.0)
    scout = Column(JSON, default=dict)
    price_before = Column(Float)
    price_after = Column(Float)

    __table_args__ = (UniqueConstraint("round_id", "player_id", name="uq_fantasy_score"),)


class FantasyLineup(Base):
    """Escalação de um cartoleiro numa rodada."""
    __tablename__ = "fantasy_lineups"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("fantasy_users.id", ondelete="CASCADE"), nullable=False)
    round_id = Column(Integer, ForeignKey("fantasy_rounds.id", ondelete="CASCADE"), nullable=False)
    captain_id = Column(Integer, ForeignKey("players.id", ondelete="SET NULL"))
    points = Column(Float)
    variation = Column(Float)  # variação de patrimônio na rodada
    slots = relationship("FantasyLineupSlot", cascade="all, delete-orphan", order_by="FantasyLineupSlot.order")

    __table_args__ = (UniqueConstraint("user_id", "round_id", name="uq_fantasy_lineup"),)


class FantasyLineupSlot(Base):
    __tablename__ = "fantasy_lineup_slots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    lineup_id = Column(Integer, ForeignKey("fantasy_lineups.id", ondelete="CASCADE"), nullable=False)
    player_id = Column(Integer, ForeignKey("players.id", ondelete="CASCADE"), nullable=False)
    slot = Column(String(6), nullable=False)  # PG, SG, SF, PF, C, B1, B2, B3
    order = Column(Integer, default=0)
    price = Column(Float)        # preço pago
    points = Column(Float)       # pontos que contaram (com capitão)
    counted = Column(Boolean, default=False)

    player = relationship("Player")


class FantasyLeague(Base):
    """Liga entre amigos (entra-se pelo código de convite)."""
    __tablename__ = "fantasy_leagues"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(40), nullable=False)
    code = Column(String(8), unique=True, nullable=False, index=True)
    owner_id = Column(Integer, ForeignKey("fantasy_users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class FantasyLeagueMember(Base):
    __tablename__ = "fantasy_league_members"

    league_id = Column(Integer, ForeignKey("fantasy_leagues.id", ondelete="CASCADE"), primary_key=True)
    user_id = Column(Integer, ForeignKey("fantasy_users.id", ondelete="CASCADE"), primary_key=True)
    joined_at = Column(DateTime, default=datetime.utcnow)
