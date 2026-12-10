"""Fantasy estilo Cartola: pontuação, mercado, escalações, rodadas e ligas."""
from .rules import fantasy_points, initial_price, next_price, SCORING
from .service import FantasyError, FantasyService

__all__ = ["fantasy_points", "initial_price", "next_price", "SCORING", "FantasyError", "FantasyService"]
