"""Simulation API Routes."""

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any
import asyncio
import json

from src.web.schemas import (
    SimulationRequest, SimulationResult, GameConfig,
    GameResponse, BoxScoreResponse, PlayByPlayEvent, ShotChartData
)
from src.storage.database import get_db_session
from src.storage.repository import RepositoryFactory
from src.simulation.engine import SimulationEngine, GameConfig as SimGameConfig
from src.tecnico import Tecnico
from src.jogador import Armador, Ala, Pivo
from src.atributos import Atributo

router = APIRouter()


def get_repos() -> RepositoryFactory:
    with get_db_session() as session:
        yield RepositoryFactory(session)


# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, channel: str):
        await websocket.accept()
        if channel not in self.active_connections:
            self.active_connections[channel] = []
        self.active_connections[channel].append(websocket)

    def disconnect(self, websocket: WebSocket, channel: str):
        if channel in self.active_connections:
            self.active_connections[channel].remove(websocket)

    async def broadcast(self, channel: str, message: dict):
        if channel in self.active_connections:
            for connection in self.active_connections[channel]:
                try:
                    await connection.send_json(message)
                except:
                    pass


manager = ConnectionManager()


@router.post("/game", response_model=SimulationResult)
async def simulate_game(request: SimulationRequest, repos: RepositoryFactory = Depends(get_repos)):
    """Simula uma partida única."""
    home_team = repos.teams.get_by_id(request.home_team_id)
    away_team = repos.teams.get_by_id(request.away_team_id)

    if not home_team or not away_team:
        raise HTTPException(404, "Time não encontrado")

    home_coach = _create_coach_from_team(home_team, repos)
    away_coach = _create_coach_from_team(away_team, repos)

    config = request.config or GameConfig()
    sim_config = SimGameConfig(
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

    if request.auto_simulate:
        # Simulação completa
        result = engine.simulate_game(home_coach, away_coach, request.home_court)
        return _build_simulation_result(result, home_team, away_team, sim_config, repos)
    else:
        # Retornar engine para controle via WebSocket
        # TODO: Implementar simulação passo a passo
        result = engine.simulate_game(home_coach, away_coach, request.home_court)
        return _build_simulation_result(result, home_team, away_team, sim_config, repos)


@router.websocket("/game/ws/{game_id}")
async def game_websocket(websocket: WebSocket, game_id: int):
    """WebSocket para simulação ao vivo."""
    await manager.connect(websocket, f"game_{game_id}")

    try:
        while True:
            data = await websocket.receive_json()
            action = data.get("action")

            if action == "next_play":
                # Simular próxima jogada
                await _simulate_next_play(game_id, websocket)
            elif action == "pause":
                # Pausar
                pass
            elif action == "resume":
                # Continuar
                pass
            elif action == "simulate_quarter":
                # Simular quarto
                await _simulate_quarter_ws(game_id, websocket)
            elif action == "simulate_game":
                # Simular jogo completo
                await _simulate_full_game_ws(game_id, websocket)

    except WebSocketDisconnect:
        manager.disconnect(websocket, f"game_{game_id}")


@router.get("/game/{game_id}/state")
async def get_game_state(game_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Estado atual do jogo."""
    game = repos.games.get_by_id(game_id)
    if not game:
        raise HTTPException(404, "Jogo não encontrado")

    return {
        "game_id": game.id,
        "quarter": 4,  # TODO: extrair do box_score
        "time_remaining": 0,
        "home_score": game.home_score,
        "away_score": game.away_score,
        "home_possession": False,
        "shot_clock": 0,
        "status": "final" if game.home_score > 0 or game.away_score > 0 else "ready",
    }


@router.post("/game/{game_id}/play")
async def play_next_possession(game_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Simula próxima posse (para controle manual)."""
    # TODO: Implementar simulação step-by-step persistida
    raise HTTPException(501, "Simulação step-by-step não implementada via REST. Use WebSocket.")


@router.get("/config/presets")
async def get_simulation_presets():
    """Presets de configuração de simulação."""
    return {
        "arcade": {
            "name": "Arcade",
            "description": "Jogo rápido, placares altos, menos realismo",
            "config": {
                "quarter_length": 8,
                "shot_clock": 18,
                "enable_fatigue": False,
                "enable_injuries": False,
                "enable_momentum": True,
                "difficulty": "easy",
            }
        },
        "simulation": {
            "name": "Simulação",
            "description": "Realismo máximo, NBA authentic",
            "config": {
                "quarter_length": 12,
                "shot_clock": 24,
                "enable_fatigue": True,
                "enable_injuries": True,
                "enable_momentum": True,
                "difficulty": "simulation",
            }
        },
        "competitive": {
            "name": "Competitivo",
            "description": "Equilibrado para multiplayer",
            "config": {
                "quarter_length": 10,
                "shot_clock": 24,
                "enable_fatigue": True,
                "enable_injuries": False,
                "enable_momentum": True,
                "difficulty": "normal",
            }
        },
        "quick": {
            "name": "Rápido",
            "description": "Partida de 5 min por quarto",
            "config": {
                "quarter_length": 5,
                "shot_clock": 24,
                "enable_fatigue": False,
                "enable_injuries": False,
                "enable_momentum": True,
                "difficulty": "easy",
            }
        },
    }


async def _simulate_next_play(game_id: int, websocket: WebSocket):
    """Simula próxima jogada e envia update via WebSocket."""
    # TODO: Implementar com engine persistida
    await websocket.send_json({
        "type": "play_result",
        "play": {
            "description": "Simulação step-by-step em desenvolvimento",
            "points": 0,
        },
        "state": {"home_score": 0, "away_score": 0, "quarter": 1, "time": "12:00"}
    })


async def _simulate_quarter_ws(game_id: int, websocket: WebSocket):
    """Simula quarto via WebSocket."""
    for i in range(10):  # ~10 posses por quarto
        await _simulate_next_play(game_id, websocket)
        await asyncio.sleep(0.5)


async def _simulate_full_game_ws(game_id: int, websocket: WebSocket):
    """Simula jogo completo via WebSocket."""
    for quarter in range(1, 5):
        await websocket.send_json({"type": "quarter_start", "quarter": quarter})
        await _simulate_quarter_ws(game_id, websocket)
        await websocket.send_json({"type": "quarter_end", "quarter": quarter})

    await websocket.send_json({"type": "game_end", "winner": "home"})


def _create_coach_from_team(team, repos) -> Tecnico:
    """Cria objeto Tecnico a partir do time do banco."""
    coach_db = repos.coaches.get_by_team(team.id)
    coach = Tecnico(coach_db.name if coach_db else f"{team.name} Coach")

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

        attr_map = {
            'shooting_2': Atributo.ARREMESSO_2, 'shooting_3': Atributo.ARREMESSO_3,
            'layup': Atributo.LAYUP, 'passing': Atributo.PASSE, 'ball_handling': Atributo.MANEJO,
            'perimeter_defense': Atributo.PERIMETRO, 'interior_defense': Atributo.INTERIOR,
            'steal': Atributo.ROUBO, 'block': Atributo.TOCO, 'speed': Atributo.VELOCIDADE,
            'strength': Atributo.FORCA, 'stamina': Atributo.RESISTENCIA, 'vertical': Atributo.SALTO,
            'basketball_iq': Atributo.IQ, 'leadership': Atributo.LIDERANCA, 'composure': Atributo.COMPOSTURA,
        }

        for db_attr, skill_attr in attr_map.items():
            value = getattr(p, db_attr, 50)
            jogador._habilidades.set(skill_attr, value)

        coach.adicionar_jogador(jogador)

    return coach


def _build_simulation_result(result, home_team, away_team, config, repos) -> SimulationResult:
    """Constrói resposta completa da simulação."""
    from datetime import datetime

    game_response = GameResponse(
        id=0,
        game_id=result.game_id,
        home_team=_team_to_response(home_team, repos),
        away_team=_team_to_response(away_team, repos),
        home_score=result.home_score,
        away_score=result.away_score,
        mode=result.mode,
        quarter_length=config.quarter_length,
        status="final",
        played_at=datetime.now(),
    )

    box_score = BoxScoreResponse(
        home=result.home_stats,
        away=result.away_stats,
        summary={
            "home_score": result.home_score,
            "away_score": result.away_score,
            "winner": result.winner,
        }
    )

    play_by_play = [
        PlayByPlayEvent(
            quarter=1,  # TODO: extrair quarter real
            time="00:00",
            team="",
            description=e,
            points=0,
            player=None,
            play_type=None,
        )
        for e in result.play_by_play
    ]

    shot_chart = ShotChartData(shots=[])

    return SimulationResult(
        game=game_response,
        box_score=box_score,
        play_by_play=play_by_play,
        shot_chart=shot_chart,
        momentum_summary=result.momentum_summary,
    )


def _team_to_response(team, repos):
    from src.web.schemas import TeamResponse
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
    )