"""Games API Routes."""

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from src.web.schemas import (
    GameCreate, GameResponse, GameLiveUpdate,
    PlayByPlayEvent, ShotChartData, BoxScoreResponse,
    SimulationRequest, SimulationResult
)
from src.storage.database import get_db_session
from src.storage.repository import RepositoryFactory
from src.simulation.engine import SimulationEngine, GameConfig
from src.simulation.play_by_play import PlayByPlayEngine
from src.tecnico import Tecnico
from src.jogador import Armador, Ala, Pivo
from src.atributos import Atributo

router = APIRouter()


def get_repos() -> RepositoryFactory:
    with get_db_session() as session:
        yield RepositoryFactory(session)


@router.post("/", response_model=GameResponse, status_code=201)
async def create_game(game_data: GameCreate, repos: RepositoryFactory = Depends(get_repos)):
    """Cria nova partida."""
    # Validar times
    home_team = repos.teams.get_by_id(game_data.home_team_id)
    away_team = repos.teams.get_by_id(game_data.away_team_id)

    if not home_team or not away_team:
        raise HTTPException(404, "Time não encontrado")

    if home_team.id == away_team.id:
        raise HTTPException(400, "Times devem ser diferentes")

    # Criar coaches com elencos
    home_coach = _create_coach_from_team(home_team, repos)
    away_coach = _create_coach_from_team(away_team, repos)

    # Configurar simulação
    config = game_data.config or GameConfig()
    sim_config = GameConfig(
        quarter_length=config.quarter_length,
        overtime_length=config.overtime_length,
        shot_clock=config.shot_clock,
        enable_fatigue=config.enable_fatigue,
        enable_injuries=config.enable_injuries,
        enable_momentum=config.enable_momentum,
        home_court_advantage=config.home_court_advantage,
        difficulty=config.difficulty,
    )

    engine = SimulationEngine(sim_config)

    # Simular
    result = engine.simulate_game(home_coach, away_coach, game_data.home_court)

    # Salvar no banco
    game = repos.games.create(
        game_id=result.game_id,
        home_team_id=home_team.id,
        away_team_id=away_team.id,
        home_score=result.home_score,
        away_score=result.away_score,
        home_q1=0,  # TODO: extrair do resultado
        home_q2=0,
        home_q3=0,
        home_q4=0,
        away_q1=0,
        away_q2=0,
        away_q3=0,
        away_q4=0,
        mode=result.mode,
        quarter_length=sim_config.quarter_length,
        play_by_play=result.play_by_play,
        momentum_data=result.momentum_summary,
        box_score=result.stats,
        played_at=datetime.fromisoformat(result.date),
    )

    # Salvar game logs
    _save_game_logs(repos, game.id, result)

    # Atualizar standings se for temporada
    if result.mode.value == "season":
        repos.team_stats.update_from_game(result.season_id, game)
        for log in repos.game_logs.get_team_game_logs(game.id, home_team.id):
            repos.player_stats.update_from_game_log(result.season_id, log)
        for log in repos.game_logs.get_team_game_logs(game.id, away_team.id):
            repos.player_stats.update_from_game_log(result.season_id, log)

    return _game_to_response(game, repos)


@router.post("/simulate", response_model=SimulationResult)
async def simulate_game(sim_request: SimulationRequest, repos: RepositoryFactory = Depends(get_repos)):
    """Simula partida e retorna resultado detalhado (não salva)."""
    home_team = repos.teams.get_by_id(sim_request.home_team_id)
    away_team = repos.teams.get_by_id(sim_request.away_team_id)

    if not home_team or not away_team:
        raise HTTPException(404, "Time não encontrado")

    home_coach = _create_coach_from_team(home_team, repos)
    away_coach = _create_coach_from_team(away_team, repos)

    config = sim_request.config or GameConfig()
    sim_config = GameConfig(
        quarter_length=config.quarter_length,
        overtime_length=config.overtime_length,
        shot_clock=config.shot_clock,
        enable_fatigue=config.enable_fatigue,
        enable_injuries=config.enable_injuries,
        enable_momentum=config.enable_momentum,
        home_court_advantage=config.home_court_advantage,
        difficulty=config.difficulty,
    )

    engine = SimulationEngine(sim_config)
    result = engine.simulate_game(home_coach, away_coach, sim_request.home_court)

    # Converter para resposta
    return SimulationResult(
        game=_game_result_to_response(result, home_team, away_team, sim_config),
        box_score=_build_box_score(result),
        play_by_play=_build_pbp(result),
        shot_chart=_build_shot_chart(result),
        momentum_summary=result.momentum_summary,
    )


@router.get("/", response_model=List[GameResponse])
async def list_games(
    team_id: Optional[int] = None,
    season_id: Optional[int] = None,
    limit: int = Query(20, le=100),
    repos: RepositoryFactory = Depends(get_repos)
):
    """Lista jogos."""
    if team_id:
        games = repos.games.get_team_games(team_id, season_id, limit)
    elif season_id:
        games = repos.games.get_season_games(season_id)
    else:
        games = repos.games.get_recent_games(limit)

    return [_game_to_response(g, repos) for g in games]


@router.get("/{game_id}", response_model=GameResponse)
async def get_game(game_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Obtém detalhes de um jogo."""
    game = repos.games.get_by_id(game_id)
    if not game:
        raise HTTPException(404, "Jogo não encontrado")
    return _game_to_response(game, repos)


@router.get("/{game_id}/live", response_model=GameLiveUpdate)
async def get_live_game(game_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Estado atual do jogo ao vivo."""
    game = repos.games.get_by_id(game_id)
    if not game:
        raise HTTPException(404, "Jogo não encontrado")

    # Para jogos finalizados, retorna estado final
    return GameLiveUpdate(
        game_id=game.id,
        quarter=4,
        time_remaining=0,
        home_score=game.home_score,
        away_score=game.away_score,
        home_possession=False,
        shot_clock=0,
        last_play=game.play_by_play[-1] if game.play_by_play else None,
        momentum=game.momentum_data,
    )


@router.get("/{game_id}/pbp", response_model=List[PlayByPlayEvent])
async def get_play_by_play(game_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Play-by-play completo."""
    game = repos.games.get_by_id(game_id)
    if not game:
        raise HTTPException(404, "Jogo não encontrado")

    pbp = game.play_by_play or []
    return [
        PlayByPlayEvent(
            quarter=e.get("quarter", 1),
            time=e.get("time", "00:00"),
            team=e.get("team", ""),
            description=e.get("description", ""),
            points=e.get("points", 0),
            player=e.get("player"),
            play_type=e.get("play_type"),
        )
        for e in pbp
    ]


@router.get("/{game_id}/shot-chart", response_model=ShotChartData)
async def get_shot_chart(game_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Dados do shot chart."""
    game = repos.games.get_by_id(game_id)
    if not game:
        raise HTTPException(404, "Jogo não encontrado")

    # Extrair arremessos do play-by-play
    shots = []
    for e in game.play_by_play or []:
        if e.get("play_type") in ["shot", "made_shot", "missed_shot"]:
            shots.append({
                "x": e.get("x", 0),
                "y": e.get("y", 0),
                "made": e.get("points", 0) > 0,
                "player": e.get("player"),
                "points": e.get("points", 0),
                "quarter": e.get("quarter", 1),
            })

    return ShotChartData(shots=shots)


@router.get("/{game_id}/box-score", response_model=BoxScoreResponse)
async def get_box_score(game_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Box score completo."""
    game = repos.games.get_by_id(game_id)
    if not game:
        raise HTTPException(404, "Jogo não encontrado")

    box = game.box_score or {}
    return BoxScoreResponse(
        home=box.get("home", {}),
        away=box.get("away", {}),
        summary={
            "home_score": game.home_score,
            "away_score": game.away_score,
            "winner": game.home_team_id if game.home_score > game.away_score else game.away_team_id,
        }
    )


@router.delete("/{game_id}")
async def delete_game(game_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Exclui jogo."""
    game = repos.games.get_by_id(game_id)
    if not game:
        raise HTTPException(404, "Jogo não encontrado")

    # TODO: Implementar delete
    raise HTTPException(501, "Não implementado")


# Helper functions
def _create_coach_from_team(team, repos) -> Tecnico:
    """Cria objeto Tecnico a partir do time do banco."""
    coach_db = repos.coaches.get_by_team(team.id)
    coach = Tecnico(coach_db.name if coach_db else f"{team.name} Coach")

    # Aplicar táticas do coach_db
    if coach_db:
        from src.tecnico import EsquemaOfensivo, EsquemaDefensivo
        try:
            coach.definir_esquema_ofensivo(EsquemaOfensivo(coach_db.offensive_scheme))
        except:
            pass
        try:
            coach.definir_esquema_defensivo(EsquemaDefensivo(coach_db.defensive_scheme))
        except:
            pass
        coach.tatica.ritmo = coach_db.pace
        coach.tatica.arremessos_3 = coach_db.three_point_rate
        coach.tatica.ataque_interior = coach_db.inside_rate
        coach.tatica.pressao_defensiva = coach_db.defensive_pressure
        coach.tatica.rebote_ofensivo = coach_db.offensive_rebound_rate

    players = repos.players.get_by_team(team.id)
    for p in players:
        if p.position.value == "PG":
            jogador = Armador(p.full_name, p.jersey_number)
        elif p.position.value in ("SG", "SF"):
            jogador = Ala(p.full_name, p.jersey_number)
        else:
            jogador = Pivo(p.full_name, p.jersey_number)

        _apply_player_attributes(jogador, p)
        coach.adicionar_jogador(jogador)

    return coach


def _apply_player_attributes(jogador, p_db) -> None:
    """Aplica atributos do banco ao jogador."""
    attr_map = {
        'shooting_2': Atributo.ARREMESSO_2,
        'shooting_3': Atributo.ARREMESSO_3,
        'layup': Atributo.LAYUP,
        'passing': Atributo.PASSE,
        'ball_handling': Atributo.MANEJO,
        'perimeter_defense': Atributo.PERIMETRO,
        'interior_defense': Atributo.INTERIOR,
        'steal': Atributo.ROUBO,
        'block': Atributo.TOCO,
        'speed': Atributo.VELOCIDADE,
        'strength': Atributo.FORCA,
        'stamina': Atributo.RESISTENCIA,
        'vertical': Atributo.SALTO,
        'basketball_iq': Atributo.IQ,
        'leadership': Atributo.LIDERANCA,
        'composure': Atributo.COMPOSTURA,
    }

    for db_attr, skill_attr in attr_map.items():
        value = getattr(p_db, db_attr, 50)
        jogador._habilidades.set(skill_attr, value)


def _save_game_logs(repos, game_id: int, result: dict) -> None:
    """Salva game logs dos jogadores."""
    logs_data = []

    for side in ['home', 'away']:
        for p_stat in result['stats'][side]['players']:
            logs_data.append({
                'game_id': game_id,
                'player_id': 0,  # TODO: mapear nome para ID
                'team_id': result['stats'][side].get('team_id', 0),
                'minutes': p_stat.get('min', 0),
                'fgm': 0,  # TODO: calcular
                'fga': 0,
                'fg3m': 0,
                'fg3a': 0,
                'ftm': 0,
                'fta': 0,
                'points': p_stat.get('pts', 0),
                'offensive_rebounds': 0,
                'defensive_rebounds': p_stat.get('reb', 0),
                'assists': p_stat.get('ast', 0),
                'steals': p_stat.get('stl', 0),
                'blocks': p_stat.get('blk', 0),
                'turnovers': p_stat.get('to', 0),
                'personal_fouls': p_stat.get('pf', 0),
                'plus_minus': p_stat.get('plus_minus', 0),
                'started': True,
            })

    if logs_data:
        repos.game_logs.bulk_create(logs_data)


def _game_to_response(game, repos) -> GameResponse:
    """Converte Game model para response."""
    home = repos.teams.get_by_id(game.home_team_id)
    away = repos.teams.get_by_id(game.away_team_id)

    return GameResponse(
        id=game.id,
        game_id=game.game_id,
        home_team=TeamResponse(
            id=home.id, abbreviation=home.abbreviation, name=home.name,
            city=home.city, conference=home.conference, division=home.division,
            arena=home.arena, primary_color=home.primary_color, secondary_color=home.secondary_color
        ),
        away_team=TeamResponse(
            id=away.id, abbreviation=away.abbreviation, name=away.name,
            city=away.city, conference=away.conference, division=away.division,
            arena=away.arena, primary_color=away.primary_color, secondary_color=away.secondary_color
        ),
        home_score=game.home_score,
        away_score=game.away_score,
        home_q1=game.home_q1, home_q2=game.home_q2, home_q3=game.home_q3, home_q4=game.home_q4, home_ot=game.home_ot,
        away_q1=game.away_q1, away_q2=game.away_q2, away_q3=game.away_q3, away_q4=game.away_q4, away_ot=game.away_ot,
        mode=game.mode,
        quarter_length=game.quarter_length,
        status="final" if game.home_score > 0 or game.away_score > 0 else "scheduled",
        played_at=game.played_at,
        mvp_id=game.mvp_player_id,
    )


def _game_result_to_response(result, home_team, away_team, config):
    return GameResponse(
        id=0,
        game_id=result.game_id,
        home_team=TeamResponse(id=home_team.id, abbreviation=home_team.abbreviation, name=home_team.name, city=home_team.city),
        away_team=TeamResponse(id=away_team.id, abbreviation=away_team.abbreviation, name=away_team.name, city=away_team.city),
        home_score=result.home_score,
        away_score=result.away_score,
        mode=result.mode,
        quarter_length=config.quarter_length,
        status="final",
        played_at=datetime.fromisoformat(result.date),
    )


def _build_box_score(result):
    return BoxScoreResponse(
        home=result.stats["home"],
        away=result.stats["away"],
        summary={}
    )


def _build_pbp(result):
    return [
        PlayByPlayEvent(
            quarter=1,  # TODO: extrair quarter real
            time="00:00",
            team="",
            description=e,
            points=0,
        )
        for e in result.play_by_play
    ]


def _build_shot_chart(result):
    shots = []
    return ShotChartData(shots=shots)