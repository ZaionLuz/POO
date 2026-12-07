"""Pydantic schemas for API."""

from pydantic import BaseModel, Field, validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class PositionEnum(str, Enum):
    PG = "PG"
    SG = "SG"
    SF = "SF"
    PF = "PF"
    C = "C"


class GameModeEnum(str, Enum):
    EXHIBITION = "exhibition"
    SEASON = "season"
    PLAYOFFS = "playoffs"
    TOURNAMENT = "tournament"
    CAREER = "career"


class TeamCreate(BaseModel):
    abbreviation: str = Field(..., min_length=3, max_length=3)
    name: str = Field(..., min_length=1, max_length=100)
    city: str = Field(..., min_length=1, max_length=50)
    conference: Optional[str] = Field(None, pattern="^(East|West)$")
    division: Optional[str] = None
    arena: Optional[str] = None
    primary_color: str = Field(default="#000000", pattern="^#[0-9A-Fa-f]{6}$")
    secondary_color: str = Field(default="#FFFFFF", pattern="^#[0-9A-Fa-f]{6}$")

    @validator('abbreviation')
    def uppercase_abbr(cls, v):
        return v.upper()


class TeamUpdate(BaseModel):
    name: Optional[str] = None
    city: Optional[str] = None
    conference: Optional[str] = None
    division: Optional[str] = None
    arena: Optional[str] = None
    primary_color: Optional[str] = None
    secondary_color: Optional[str] = None


class TeamResponse(BaseModel):
    id: int
    abbreviation: str
    name: str
    city: str
    conference: Optional[str]
    division: Optional[str]
    arena: Optional[str]
    primary_color: str
    secondary_color: str
    wins: int = 0
    losses: int = 0
    win_pct: float = 0.0

    class Config:
        from_attributes = True


class CoachCreate(BaseModel):
    name: str
    registration: Optional[str] = None
    offensive_scheme: str = "motion"
    defensive_scheme: str = "individual"
    pace: int = Field(default=50, ge=0, le=100)
    three_point_rate: int = Field(default=35, ge=0, le=100)


class PlayerCreate(BaseModel):
    first_name: str
    last_name: str
    jersey_number: int = Field(..., ge=0, le=99)
    position: PositionEnum
    team_id: Optional[int] = None
    height_cm: Optional[int] = None
    weight_kg: Optional[int] = None
    age: int = Field(default=25, ge=18, le=45)
    nationality: Optional[str] = None
    college: Optional[str] = None

    # Atributos (0-99)
    shooting_2: int = Field(default=50, ge=0, le=99)
    shooting_3: int = Field(default=50, ge=0, le=99)
    layup: int = Field(default=50, ge=0, le=99)
    dunk: int = Field(default=50, ge=0, le=99)
    passing: int = Field(default=50, ge=0, le=99)
    ball_handling: int = Field(default=50, ge=0, le=99)
    perimeter_defense: int = Field(default=50, ge=0, le=99)
    interior_defense: int = Field(default=50, ge=0, le=99)
    steal: int = Field(default=50, ge=0, le=99)
    block: int = Field(default=50, ge=0, le=99)
    speed: int = Field(default=50, ge=0, le=99)
    strength: int = Field(default=50, ge=0, le=99)
    stamina: int = Field(default=50, ge=0, le=99)
    vertical: int = Field(default=50, ge=0, le=99)
    basketball_iq: int = Field(default=50, ge=0, le=99)
    leadership: int = Field(default=50, ge=0, le=99)
    composure: int = Field(default=50, ge=0, le=99)
    potential: int = Field(default=70, ge=0, le=99)


class PlayerUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    jersey_number: Optional[int] = Field(None, ge=0, le=99)
    position: Optional[PositionEnum] = None
    team_id: Optional[int] = None
    height_cm: Optional[int] = None
    weight_kg: Optional[int] = None
    age: Optional[int] = None
    is_active: Optional[bool] = None
    is_injured: Optional[bool] = None
    injury_type: Optional[str] = None
    injury_weeks_remaining: Optional[int] = None
    morale: Optional[int] = Field(None, ge=0, le=100)


class PlayerResponse(BaseModel):
    id: int
    first_name: str
    last_name: str
    full_name: str
    jersey_number: int
    position: PositionEnum
    team_id: Optional[int]
    team_abbr: Optional[str] = None
    height_cm: Optional[int]
    weight_kg: Optional[int]
    age: int
    overall: int
    potential: int
    is_active: bool
    is_injured: bool
    annual_salary: float = 0
    contract_years: int = 0

    class Config:
        from_attributes = True


class GameConfig(BaseModel):
    quarter_length: int = Field(default=12, ge=5, le=20)
    overtime_length: int = Field(default=5, ge=3, le=10)
    shot_clock: int = Field(default=24, ge=14, le=30)
    enable_fatigue: bool = True
    enable_injuries: bool = True
    enable_momentum: bool = True
    home_court_advantage: bool = True
    difficulty: str = Field(default="normal", pattern="^(easy|normal|hard|simulation)$")


class SimulationConfig(BaseModel):
    """Configuration for simulation runs."""
    quarter_length: int = Field(default=12, ge=5, le=20)
    overtime_length: int = Field(default=5, ge=3, le=10)
    shot_clock: int = Field(default=24, ge=14, le=30)
    enable_fatigue: bool = True
    enable_injuries: bool = True
    enable_momentum: bool = True
    home_court_advantage: bool = True
    difficulty: str = Field(default="normal", pattern="^(easy|normal|hard|simulation)$")
    num_games: int = Field(default=1, ge=1, le=1000)
    auto_simulate: bool = False


class GameCreate(BaseModel):
    home_team_id: int
    away_team_id: int
    home_court: bool = True
    config: Optional[GameConfig] = None
    mode: GameModeEnum = GameModeEnum.EXHIBITION


class GameResponse(BaseModel):
    id: int
    game_id: str
    home_team: TeamResponse
    away_team: TeamResponse
    home_score: int
    away_score: int
    home_q1: int = 0
    home_q2: int = 0
    home_q3: int = 0
    home_q4: int = 0
    home_ot: int = 0
    away_q1: int = 0
    away_q2: int = 0
    away_q3: int = 0
    away_q4: int = 0
    away_ot: int = 0
    mode: GameModeEnum
    quarter_length: int
    status: str  # scheduled, live, final
    played_at: Optional[datetime]
    mvp_id: Optional[int] = None

    class Config:
        from_attributes = True


class GameLiveUpdate(BaseModel):
    game_id: int
    quarter: int
    time_remaining: int
    home_score: int
    away_score: int
    home_possession: bool
    shot_clock: float
    last_play: Optional[Dict] = None
    momentum: Optional[Dict] = None


class PlayByPlayEvent(BaseModel):
    quarter: int
    time: str
    team: str
    description: str
    points: int = 0
    player: Optional[str] = None
    play_type: Optional[str] = None


class ShotChartData(BaseModel):
    shots: List[Dict[str, Any]]
    court_dimensions: Dict[str, float] = {
        "width": 50,
        "height": 94,
        "hoop_x": 25,
        "hoop_y": 5.25
    }


class BoxScoreResponse(BaseModel):
    home: Dict[str, Any]
    away: Dict[str, Any]
    summary: Dict[str, Any]


class SeasonCreate(BaseModel):
    name: str
    year_start: int
    year_end: int
    num_teams: int = 30
    games_per_team: int = 82
    salary_cap: float = 136000000
    luxury_tax: float = 165000000


class SeasonResponse(BaseModel):
    id: int
    name: str
    year_start: int
    year_end: int
    is_active: bool
    is_completed: bool
    current_week: int
    current_phase: str
    champion_id: Optional[int] = None

    class Config:
        from_attributes = True


class StandingResponse(BaseModel):
    team: TeamResponse
    wins: int
    losses: int
    win_pct: float
    conference_rank: Optional[int]
    division_rank: Optional[int]
    games_behind: float
    home_wins: int
    home_losses: int
    away_wins: int
    away_losses: int
    streak: str
    last_10: str
    point_diff: float
    net_rating: float
    offensive_rating: float
    defensive_rating: float
    pace: float


class PlayerSeasonStatsResponse(BaseModel):
    player: PlayerResponse
    games_played: int
    games_started: int
    minutes_per_game: float
    points_per_game: float
    rebounds_per_game: float
    assists_per_game: float
    steals_per_game: float
    blocks_per_game: float
    turnovers_per_game: float
    fg_pct: float
    fg3_pct: float
    ft_pct: float
    efg_pct: float
    ts_pct: float
    per: float
    usage_rate: float
    win_shares: float


class SimulationRequest(BaseModel):
    home_team_id: int
    away_team_id: int
    home_court: bool = True
    config: Optional[GameConfig] = None
    auto_simulate: bool = False


class SimulationResult(BaseModel):
    game: GameResponse
    box_score: BoxScoreResponse
    play_by_play: List[PlayByPlayEvent]
    shot_chart: ShotChartData
    momentum_summary: Dict[str, Any]


class TradeProposal(BaseModel):
    team_from_id: int
    team_to_id: int
    players_from: List[int] = []
    players_to: List[int] = []
    picks_from: List[Dict] = []
    picks_to: List[Dict] = []


class FreeAgentSigning(BaseModel):
    player_id: int
    team_id: int
    years: int
    annual_salary: float


class DraftPick(BaseModel):
    pick_number: int
    team_id: int
    player_id: Optional[int] = None
    is_traded: bool = False
    original_team_id: Optional[int] = None


class LeagueAction(BaseModel):
    action: str  # simulate_week, simulate_season, start_playoffs, advance_draft
    params: Dict[str, Any] = {}


# WebSocket messages
class WSMessage(BaseModel):
    type: str
    payload: Dict[str, Any]


class WSSubscribe(BaseModel):
    channel: str  # game_{id}, league, teams
    game_id: Optional[int] = None