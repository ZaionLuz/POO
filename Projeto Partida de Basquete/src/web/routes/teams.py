"""Teams API Routes."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from src.web.schemas import TeamCreate, TeamUpdate, TeamResponse, StandingResponse
from src.storage.database import get_db_session
from src.storage.repository import RepositoryFactory

router = APIRouter()


def get_repos() -> RepositoryFactory:
    with get_db_session() as session:
        yield RepositoryFactory(session)


@router.post("/", response_model=TeamResponse, status_code=201)
async def create_team(team_data: TeamCreate, repos: RepositoryFactory = Depends(get_repos)):
    """Cria novo time."""
    # Verificar se abreviação já existe
    existing = repos.teams.get_by_abbreviation(team_data.abbreviation)
    if existing:
        raise HTTPException(400, "Abreviação já existe")

    team = repos.teams.create(
        abbreviation=team_data.abbreviation.upper(),
        name=team_data.name,
        city=team_data.city,
        conference=team_data.conference,
        division=team_data.division,
        arena=team_data.arena,
        primary_color=team_data.primary_color,
        secondary_color=team_data.secondary_color,
    )

    return _team_to_response(team, repos)


@router.get("/", response_model=List[TeamResponse])
async def list_teams(
    conference: Optional[str] = Query(None, pattern="^(East|West)$"),
    season_id: Optional[int] = None,
    repos: RepositoryFactory = Depends(get_repos)
):
    """Lista todos os times."""
    if conference:
        teams = repos.teams.get_by_conference(conference)
    else:
        teams = repos.teams.get_all()

    return [_team_to_response(t, repos, season_id) for t in teams]


@router.get("/standings", response_model=List[StandingResponse])
async def get_standings(
    season_id: Optional[int] = None,
    conference: Optional[str] = Query(None, pattern="^(East|West)$"),
    repos: RepositoryFactory = Depends(get_repos)
):
    """Classificação da temporada."""
    if not season_id:
        season = repos.seasons.get_current()
        if not season:
            raise HTTPException(404, "Nenhuma temporada ativa")
        season_id = season.id

    if conference:
        standings = repos.team_stats.get_conference_standings(season_id, conference)
    else:
        standings = repos.team_stats.get_standings(season_id)

    return [_standing_to_response(s, repos) for s in standings]


@router.get("/{team_id}", response_model=TeamResponse)
async def get_team(team_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Obtém time por ID."""
    team = repos.teams.get_by_id(team_id)
    if not team:
        raise HTTPException(404, "Time não encontrado")
    return _team_to_response(team, repos)


@router.get("/{team_id}/roster")
async def get_roster(team_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Elenco do time."""
    team = repos.teams.get_by_id(team_id)
    if not team:
        raise HTTPException(404, "Time não encontrado")

    players = repos.players.get_by_team(team_id)
    coach = repos.coaches.get_by_team(team_id)

    return {
        "team": _team_to_response(team, repos),
        "coach": {
            "id": coach.id,
            "name": coach.name,
            "record": f"{coach.career_wins}-{coach.career_losses}",
        } if coach else None,
        "players": [
            {
                "id": p.id,
                "name": p.full_name,
                "number": p.jersey_number,
                "position": p.position.value,
                "age": p.age,
                "overall": p.overall,
                "potential": p.potential,
                "salary": p.annual_salary,
                "contract_years": p.contract_years,
                "is_injured": p.is_injured,
            }
            for p in players
        ],
    }


@router.get("/{team_id}/schedule")
async def get_team_schedule(
    team_id: int,
    season_id: Optional[int] = None,
    limit: int = 10,
    repos: RepositoryFactory = Depends(get_repos)
):
    """Calendário do time."""
    team = repos.teams.get_by_id(team_id)
    if not team:
        raise HTTPException(404, "Time não encontrado")

    games = repos.games.get_team_games(team_id, season_id, limit)

    return {
        "team": _team_to_response(team, repos),
        "games": [
            {
                "id": g.id,
                "date": g.played_at.isoformat() if g.played_at else None,
                "home": g.home_team.abbreviation if g.home_team else "?",
                "away": g.away_team.abbreviation if g.away_team else "?",
                "home_score": g.home_score,
                "away_score": g.away_score,
                "is_home": g.home_team_id == team_id,
                "status": "final" if g.home_score > 0 or g.away_score > 0 else "scheduled",
            }
            for g in games
        ],
    }


@router.put("/{team_id}", response_model=TeamResponse)
async def update_team(team_id: int, team_data: TeamUpdate, repos: RepositoryFactory = Depends(get_repos)):
    """Atualiza time."""
    team = repos.teams.update(team_id, **team_data.model_dump(exclude_unset=True))
    if not team:
        raise HTTPException(404, "Time não encontrado")
    return _team_to_response(team, repos)


@router.delete("/{team_id}")
async def delete_team(team_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Exclui time."""
    success = repos.teams.delete(team_id)
    if not success:
        raise HTTPException(404, "Time não encontrado")
    return {"message": "Time excluído com sucesso"}


@router.get("/{team_id}/preview")
async def get_team_preview(team_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Preview do time para seleção em simulação."""
    team = repos.teams.get_by_id(team_id)
    if not team:
        raise HTTPException(404, "Time não encontrado")

    players = repos.players.get_by_team(team_id)
    coach = repos.coaches.get_by_team(team_id)

    # Calcular overall médio do elenco
    overall = sum(p.overall for p in players) / len(players) if players else 0

    # Calcular ratings baseados nos jogadores
    off_rating = sum(p.shooting_2 + p.shooting_3 + p.layup + p.passing + p.ball_handling for p in players) / (len(players) * 5) if players else 50
    def_rating = sum(p.perimeter_defense + p.interior_defense + p.steal + p.block for p in players) / (len(players) * 4) if players else 50
    pace = coach.pace if coach else 95
    three_rate = coach.three_point_rate if coach else 35
    inside_rate = coach.inside_rate if coach else 40

    return {
        "id": team.id,
        "abbreviation": team.abbreviation,
        "name": team.name,
        "city": team.city,
        "primary_color": team.primary_color,
        "secondary_color": team.secondary_color,
        "overall": round(overall),
        "off_rating": round(off_rating),
        "def_rating": round(def_rating),
        "pace": pace,
        "three_rate": three_rate,
        "inside_rate": inside_rate,
        "coach": coach.name if coach else None,
    }


def _team_to_response(team, repos, season_id: Optional[int] = None) -> TeamResponse:
    record = {"wins": 0, "losses": 0, "win_pct": 0}
    if season_id:
        stats = repos.team_stats.get_or_create(season_id, team.id)
        record = {"wins": stats.wins, "losses": stats.losses, "win_pct": stats.win_pct}
    elif (current_season := repos.seasons.get_current()):
        stats = repos.team_stats.get_or_create(current_season.id, team.id)
        record = {"wins": stats.wins, "losses": stats.losses, "win_pct": stats.win_pct}

    return TeamResponse(
        id=team.id,
        abbreviation=team.abbreviation,
        name=team.name,
        city=team.city,
        conference=team.conference,
        division=team.division,
        arena=team.arena,
        primary_color=team.primary_color,
        secondary_color=team.secondary_color,
        **record
    )


def _standing_to_response(stats, repos) -> StandingResponse:
    team = repos.teams.get_by_id(stats.team_id)
    return StandingResponse(
        team=_team_to_response(team, repos, stats.season_id),
        wins=stats.wins,
        losses=stats.losses,
        win_pct=stats.win_pct,
        conference_rank=stats.conference_rank,
        division_rank=stats.division_rank,
        games_behind=0,  # TODO: calcular
        home_wins=stats.home_wins,
        home_losses=stats.home_losses,
        away_wins=stats.away_wins,
        away_losses=stats.away_losses,
        streak=stats.current_streak or "",
        last_10="0-0",  # TODO: calcular
        point_diff=stats.net_rating or 0,
        net_rating=stats.net_rating or 0,
        offensive_rating=stats.offensive_rating or 0,
        defensive_rating=stats.defensive_rating or 0,
        pace=stats.pace or 0,
    )