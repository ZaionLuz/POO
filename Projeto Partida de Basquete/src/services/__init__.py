"""Camada de serviços: liga o banco (storage) ao motor de simulação.

Usada pelo app desktop (e disponível para Web/TUI) para não duplicar lógica.
"""
from .team_builder import BuiltTeam, build_team
from .game_service import GameService, LiveGame
from .league_service import LeagueService

__all__ = ["BuiltTeam", "build_team", "GameService", "LiveGame", "LeagueService"]
