"""UI Routes - HTML Pages."""

from fastapi import APIRouter, Request, Depends, Query
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from typing import Optional

from src.web.templates import templates
from src.storage.database import get_db_session
from src.storage.repository import RepositoryFactory

router = APIRouter()


def get_repos() -> RepositoryFactory:
    """Dependency para repositórios."""
    with get_db_session() as session:
        yield RepositoryFactory(session)


@router.get("/", response_class=HTMLResponse)
async def dashboard(request: Request, repos: RepositoryFactory = Depends(get_repos)):
    """Dashboard principal."""
    # Estatísticas rápidas
    season = repos.seasons.get_current()
    recent_games = repos.games.get_recent_games(5)
    top_players = repos.players.get_top_players(10)

    return templates.TemplateResponse(request, "index.html", {
        "request": request,
        "season": season,
        "recent_games": recent_games,
        "top_players": top_players,
        "standings": [],
    })


@router.get("/game/{game_id}", response_class=HTMLResponse)
async def game_view(request: Request, game_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Visualização de jogo."""
    game = repos.games.get_by_id(game_id)
    if not game:
        return templates.TemplateResponse(request, "404.html", {"request": request}, status_code=404)

    # Box score
    box_score = game.box_score or {}

    # Play by play
    pbp = game.play_by_play or []

    # Momentum
    momentum = game.momentum_data or {}

    return templates.TemplateResponse(request, "game.html", {
        "request": request,
        "game": game,
        "box_score": box_score,
        "play_by_play": pbp,
        "momentum": momentum,
    })


@router.get("/games", response_class=HTMLResponse)
async def games_list(
    request: Request,
    page: int = 1,
    per_page: int = 20,
    repos: RepositoryFactory = Depends(get_repos)
):
    """Lista de jogos."""
    games = repos.games.get_recent_games(per_page * page)

    return templates.TemplateResponse(request, "games.html", {
        "request": request,
        "games": games,
        "page": page,
        "per_page": per_page,
    })


@router.get("/teams", response_class=HTMLResponse)
async def teams_list(request: Request, repos: RepositoryFactory = Depends(get_repos)):
    """Lista de times."""
    teams = repos.teams.get_all()
    season = repos.seasons.get_current()

    # Adicionar record da temporada
    teams_data = []
    for team in teams:
        record = {"wins": 0, "losses": 0, "win_pct": 0}
        if season:
            stats = repos.team_stats.get_or_create(season.id, team.id)
            record = {
                "wins": stats.wins,
                "losses": stats.losses,
                "win_pct": stats.win_pct,
            }
        teams_data.append({"team": team, "record": record})

    return templates.TemplateResponse(request, "teams.html", {
        "request": request,
        "teams": teams_data,
        "season": season,
    })


@router.get("/teams/{team_id}", response_class=HTMLResponse)
async def team_detail(request: Request, team_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Detalhes do time."""
    team = repos.teams.get_by_id(team_id)
    if not team:
        return templates.TemplateResponse(request, "404.html", {"request": request}, status_code=404)

    players = repos.players.get_by_team(team_id)
    season = repos.seasons.get_current()

    # Stats da temporada
    team_stats = None
    if season:
        team_stats = repos.team_stats.get_or_create(season.id, team_id)

    # Jogos recentes
    recent_games = repos.games.get_team_games(team_id, season.id if season else None, 10)

    return templates.TemplateResponse(request, "team_detail.html", {
        "request": request,
        "team": team,
        "players": players,
        "team_stats": team_stats,
        "recent_games": recent_games,
        "season": season,
    })


@router.get("/players", response_class=HTMLResponse)
async def players_list(
    request: Request,
    position: Optional[str] = None,
    team_id: Optional[int] = None,
    search: Optional[str] = None,
    page: int = 1,
    repos: RepositoryFactory = Depends(get_repos)
):
    """Lista de jogadores."""
    if search:
        players = repos.players.search(search, 50)
    elif team_id:
        players = repos.players.get_by_team(team_id)
    elif position:
        from src.storage.models import PositionEnum
        players = repos.players.get_top_players(100, PositionEnum(position))
    else:
        players = repos.players.get_top_players(100)

    teams = repos.teams.get_all()

    return templates.TemplateResponse(request, "players.html", {
        "request": request,
        "players": players,
        "teams": teams,
        "current_position": position,
        "current_team": team_id,
        "search": search,
    })


@router.get("/players/{player_id}", response_class=HTMLResponse)
async def player_detail(request: Request, player_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Detalhes do jogador."""
    player = repos.players.get_by_id(player_id)
    if not player:
        return templates.TemplateResponse(request, "404.html", {"request": request}, status_code=404)

    season = repos.seasons.get_current()
    game_logs = []
    season_stats = None

    if season:
        season_stats = repos.player_stats.get_player_season(season.id, player_id)
        game_logs = repos.game_logs.get_player_game_logs(player_id, season.id, 20)

    return templates.TemplateResponse(request, "player_detail.html", {
        "request": request,
        "player": player,
        "season_stats": season_stats,
        "game_logs": game_logs,
        "season": season,
    })


@router.get("/league", response_class=HTMLResponse)
async def league_view(request: Request, repos: RepositoryFactory = Depends(get_repos)):
    """Modo liga."""
    season = repos.seasons.get_current()

    standings = []
    schedule = []

    if season:
        standings = repos.teams.get_standings(season.id)
        schedule = repos.games.get_season_games(season.id, season.current_week)

    return templates.TemplateResponse(request, "league.html", {
        "request": request,
        "season": season,
        "standings": standings,
        "schedule": schedule,
    })


@router.get("/simulation", response_class=HTMLResponse)
async def simulation_setup(request: Request, repos: RepositoryFactory = Depends(get_repos)):
    """Configuração de simulação."""
    teams = repos.teams.get_all()

    return templates.TemplateResponse(request, "simulation.html", {
        "request": request,
        "teams": teams,
    })


@router.get("/replays", response_class=HTMLResponse)
async def replays_list(request: Request, repos: RepositoryFactory = Depends(get_repos)):
    """Lista de replays."""
    games = repos.games.get_recent_games(50)

    return templates.TemplateResponse(request, "replays.html", {
        "request": request,
        "games": games,
    })


@router.get("/settings", response_class=HTMLResponse)
async def settings_view(request: Request):
    """Configurações."""
    return templates.TemplateResponse(request, "settings.html", {"request": request})


@router.get("/teams/new", response_class=HTMLResponse)
async def team_create(request: Request, repos: RepositoryFactory = Depends(get_repos)):
    """Criar novo time."""
    return templates.TemplateResponse(request, "team_form.html", {"request": request, "team": None})


@router.get("/teams/{team_id}/edit", response_class=HTMLResponse)
async def team_edit(request: Request, team_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Editar time."""
    team = repos.teams.get_by_id(team_id)
    if not team:
        return templates.TemplateResponse(request, "404.html", {"request": request}, status_code=404)
    return templates.TemplateResponse(request, "team_form.html", {"request": request, "team": team})


@router.get("/players/new", response_class=HTMLResponse)
async def player_create(request: Request, repos: RepositoryFactory = Depends(get_repos)):
    """Criar novo jogador."""
    teams = repos.teams.get_all()
    return templates.TemplateResponse(request, "player_form.html", {"request": request, "player": None, "teams": teams})


@router.get("/players/{player_id}/edit", response_class=HTMLResponse)
async def player_edit(request: Request, player_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Editar jogador."""
    player = repos.players.get_by_id(player_id)
    if not player:
        return templates.TemplateResponse(request, "404.html", {"request": request}, status_code=404)
    teams = repos.teams.get_all()
    return templates.TemplateResponse(request, "player_form.html", {"request": request, "player": player, "teams": teams})


@router.get("/replays", response_class=HTMLResponse)
async def replays_view(request: Request, repos: RepositoryFactory = Depends(get_repos)):
    """Lista de replays."""
    return templates.TemplateResponse(request, "replays.html", {"request": request})