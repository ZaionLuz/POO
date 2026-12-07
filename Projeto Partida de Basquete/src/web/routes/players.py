"""Players API Routes."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from src.web.schemas import (
    PlayerCreate, PlayerUpdate, PlayerResponse,
    PlayerSeasonStatsResponse
)
from src.storage.database import get_db_session
from src.storage.repository import RepositoryFactory
from src.storage.models import PositionEnum

router = APIRouter()


def get_repos() -> RepositoryFactory:
    with get_db_session() as session:
        yield RepositoryFactory(session)


@router.post("/", response_model=PlayerResponse, status_code=201)
async def create_player(player_data: PlayerCreate, repos: RepositoryFactory = Depends(get_repos)):
    """Cria novo jogador."""
    # Verificar número da camisa se tiver time
    if player_data.team_id:
        team_players = repos.players.get_by_team(player_data.team_id)
        if any(p.jersey_number == player_data.jersey_number for p in team_players):
            raise HTTPException(400, "Número já em uso no time")

    player = repos.players.create(**player_data.model_dump())
    return _player_to_response(player, repos)


@router.get("/", response_model=List[PlayerResponse])
async def list_players(
    position: Optional[PositionEnum] = None,
    team_id: Optional[int] = None,
    free_agents: bool = False,
    min_overall: int = 0,
    max_age: int = 40,
    limit: int = Query(50, le=200),
    search: Optional[str] = None,
    repos: RepositoryFactory = Depends(get_repos)
):
    """Lista jogadores."""
    if search:
        players = repos.players.search(search, limit)
    elif free_agents:
        players = repos.players.get_free_agents(position, min_overall, max_age)
    elif team_id:
        players = repos.players.get_by_team(team_id)
    elif position:
        players = repos.players.get_top_players(limit, position)
    else:
        players = repos.players.get_top_players(limit)

    return [_player_to_response(p, repos) for p in players[:limit]]


@router.get("/leaders/{stat}")
async def get_league_leaders(
    stat: str,
    season_id: Optional[int] = None,
    limit: int = 10,
    repos: RepositoryFactory = Depends(get_repos)
):
    """Líderes da liga em uma estatística."""
    if not season_id:
        season = repos.seasons.get_current()
        if not season:
            raise HTTPException(404, "Nenhuma temporada ativa")
        season_id = season.id

    leaders = repos.player_stats.get_league_leaders(season_id, stat, limit)

    return [
        {
            "rank": i + 1,
            "player": _player_to_response(l.player, repos),
            "value": getattr(l, stat, 0),
            "team": l.team.abbreviation if l.team else "FA",
        }
        for i, l in enumerate(leaders)
    ]


@router.get("/leaders")
async def get_all_leaders(
    season_id: Optional[int] = None,
    repos: RepositoryFactory = Depends(get_repos)
):
    """Todos os líderes da liga (pontos, rebotes, assistências, roubos)."""
    if not season_id:
        season = repos.seasons.get_current()
        if not season:
            raise HTTPException(404, "Nenhuma temporada ativa")
        season_id = season.id

    return {
        "pts": await _get_leaders_internal(season_id, "points_per_game", 10, repos),
        "reb": await _get_leaders_internal(season_id, "rebounds_per_game", 10, repos),
        "ast": await _get_leaders_internal(season_id, "assists_per_game", 10, repos),
        "stl": await _get_leaders_internal(season_id, "steals_per_game", 10, repos),
        "blk": await _get_leaders_internal(season_id, "blocks_per_game", 10, repos),
    }


async def _get_leaders_internal(season_id: int, stat: str, limit: int, repos: RepositoryFactory):
    leaders = repos.player_stats.get_league_leaders(season_id, stat, limit)
    return [
        {
            "id": l.player.id,
            "full_name": l.player.full_name,
            "team_abbr": l.team.abbreviation if l.team else "FA",
            stat: getattr(l, stat.replace("_per_game", ""), 0),
        }
        for l in leaders
    ]


@router.get("/{player_id}", response_model=PlayerResponse)
async def get_player(player_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Obtém jogador por ID."""
    player = repos.players.get_by_id(player_id)
    if not player:
        raise HTTPException(404, "Jogador não encontrado")
    return _player_to_response(player, repos)


@router.get("/{player_id}/stats")
async def get_player_stats(
    player_id: int,
    season_id: Optional[int] = None,
    repos: RepositoryFactory = Depends(get_repos)
):
    """Estatísticas do jogador."""
    player = repos.players.get_by_id(player_id)
    if not player:
        raise HTTPException(404, "Jogador não encontrado")

    if not season_id:
        season = repos.seasons.get_current()
        if not season:
            raise HTTPException(404, "Nenhuma temporada ativa")
        season_id = season.id

    stats = repos.player_stats.get_player_season(season_id, player_id)
    if not stats:
        raise HTTPException(404, "Estatísticas não encontradas para esta temporada")

    return PlayerSeasonStatsResponse(
        player=_player_to_response(player, repos),
        games_played=stats.games_played,
        games_started=stats.games_started,
        minutes_per_game=stats.minutes_per_game,
        points_per_game=stats.points_per_game,
        rebounds_per_game=stats.rebounds_per_game,
        assists_per_game=stats.assists_per_game,
        steals_per_game=stats.steals_per_game,
        blocks_per_game=stats.blocks_per_game,
        turnovers_per_game=stats.turnovers_per_game,
        fg_pct=stats.fg_pct,
        fg3_pct=stats.fg3_pct,
        ft_pct=stats.ft_pct,
        efg_pct=stats.efg_pct,
        ts_pct=stats.ts_pct,
        per=stats.per,
        usage_rate=stats.usage_rate,
        win_shares=stats.win_shares,
    )


@router.get("/{player_id}/game-log")
async def get_game_log(
    player_id: int,
    season_id: Optional[int] = None,
    limit: int = 20,
    repos: RepositoryFactory = Depends(get_repos)
):
    """Log de jogos do jogador."""
    player = repos.players.get_by_id(player_id)
    if not player:
        raise HTTPException(404, "Jogador não encontrado")

    if not season_id:
        season = repos.seasons.get_current()
        if season:
            season_id = season.id

    logs = repos.game_logs.get_player_game_logs(player_id, season_id, limit)

    return [
        {
            "game_id": log.game_id,
            "date": log.game.played_at.isoformat() if log.game and log.game.played_at else None,
            "opponent": log.game.away_team.abbreviation if log.game and log.game.home_team_id == log.team_id else log.game.home_team.abbreviation if log.game else "?",
            "is_home": log.game.home_team_id == log.team_id if log.game else True,
            "minutes": log.minutes,
            "pts": log.points,
            "reb": log.rebounds,
            "ast": log.assists,
            "stl": log.steals,
            "blk": log.blocks,
            "to": log.turnovers,
            "pf": log.personal_fouls,
            "fg": f"{log.fgm}/{log.fga}",
            "fg3": f"{log.fg3m}/{log.fg3a}",
            "ft": f"{log.ftm}/{log.fta}",
            "plus_minus": log.plus_minus,
            "result": "W" if (log.game and ((log.game.home_team_id == log.team_id and log.game.home_score > log.game.away_score) or (log.game.away_team_id == log.team_id and log.game.away_score > log.game.home_score))) else "L" if log.game else "?",
        }
        for log in logs
    ]


@router.put("/{player_id}", response_model=PlayerResponse)
async def update_player(player_id: int, player_data: PlayerUpdate, repos: RepositoryFactory = Depends(get_repos)):
    """Atualiza jogador."""
    player = repos.players.update(player_id, **player_data.model_dump(exclude_unset=True))
    if not player:
        raise HTTPException(404, "Jogador não encontrado")
    return _player_to_response(player, repos)


@router.delete("/{player_id}")
async def delete_player(player_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Remove jogador (move para free agency)."""
    player = repos.players.get_by_id(player_id)
    if not player:
        raise HTTPException(404, "Jogador não encontrado")

    repos.players.update(player_id, team_id=None)
    return {"message": "Jogador movido para free agency"}


@router.post("/{player_id}/sign")
async def sign_player(
    player_id: int,
    team_id: int,
    years: int,
    annual_salary: float,
    repos: RepositoryFactory = Depends(get_repos)
):
    """Assina jogador como free agent."""
    player = repos.players.get_by_id(player_id)
    if not player:
        raise HTTPException(404, "Jogador não encontrado")

    if player.team_id:
        raise HTTPException(400, "Jogador já tem contrato")

    team = repos.teams.get_by_id(team_id)
    if not team:
        raise HTTPException(404, "Time não encontrado")

    # Verificar salary cap
    # TODO: Implementar verificação de salary cap

    repos.players.update(player_id,
        team_id=team_id,
        contract_years=years,
        annual_salary=annual_salary,
    )

    return {"message": f"{player.full_name} assinou com {team.name}"}


@router.get("/{player_id}/career")
async def get_player_career(
    player_id: int,
    repos: RepositoryFactory = Depends(get_repos)
):
    """Estatísticas de carreira do jogador."""
    player = repos.players.get_by_id(player_id)
    if not player:
        raise HTTPException(404, "Jogador não encontrado")

    career_stats = repos.player_stats.get_player_career(player_id)

    return [
        {
            "season_id": s.season_id,
            "season": {"name": s.season.name} if s.season else {"name": "Desconhecida"},
            "team": {
                "abbreviation": s.team.abbreviation,
                "primary_color": s.team.primary_color,
                "secondary_color": s.team.secondary_color,
            } if s.team else None,
            "games_played": s.games_played,
            "games_started": s.games_started,
            "min_per_game": s.minutes_per_game,
            "pts_per_game": s.points_per_game,
            "reb_per_game": s.rebounds_per_game,
            "ast_per_game": s.assists_per_game,
            "stl_per_game": s.steals_per_game,
            "blk_per_game": s.blocks_per_game,
            "fg_pct": s.fg_pct,
            "three_pct": s.fg3_pct,
            "ft_pct": s.ft_pct,
            "per": s.per,
            "win_shares": s.win_shares,
        }
        for s in career_stats
    ]


def _player_to_response(player, repos) -> PlayerResponse:
    team_abbr = None
    if player.team:
        team_abbr = player.team.abbreviation

    return PlayerResponse(
        id=player.id,
        first_name=player.first_name,
        last_name=player.last_name,
        full_name=player.full_name,
        jersey_number=player.jersey_number,
        position=player.position,
        team_id=player.team_id,
        team_abbr=team_abbr,
        height_cm=player.height_cm,
        weight_kg=player.weight_kg,
        age=player.age,
        overall=player.overall,
        potential=player.potential,
        is_active=player.is_active,
        is_injured=player.is_injured,
        annual_salary=player.annual_salary,
        contract_years=player.contract_years,
    )