"""Regras puras do fantasy (sem banco): pontuação e precificação."""
from __future__ import annotations

from typing import Dict

# Pontos por estatística (padrão dos fantasy de NBA)
SCORING: Dict[str, float] = {
    "pts": 1.0,     # ponto
    "reb": 1.2,     # rebote
    "ast": 1.5,     # assistência
    "stl": 3.0,     # roubo
    "blk": 3.0,     # toco
    "tov": -1.0,    # erro
    "fg3m": 0.5,    # bônus por bola de 3
    "dd": 2.0,      # duplo-duplo
    "td": 3.0,      # triplo-duplo (somado ao duplo-duplo)
}
CAPTAIN_MULTIPLIER = 1.5
START_BALANCE = 100.0
MIN_PRICE = 1.0
STARTER_SLOTS = ["PG", "SG", "SF", "PF", "C"]
BENCH_SLOTS = ["B1", "B2", "B3"]


def fantasy_points(stats: Dict[str, float]) -> float:
    """stats: pts, reb, ast, stl, blk, tov, fg3m."""
    pts = sum(SCORING[k] * float(stats.get(k, 0) or 0) for k in ("pts", "reb", "ast", "stl", "blk", "tov", "fg3m"))
    tens = sum(1 for k in ("pts", "reb", "ast", "stl", "blk") if (stats.get(k) or 0) >= 10)
    if tens >= 2:
        pts += SCORING["dd"]
    if tens >= 3:
        pts += SCORING["td"]
    return round(pts, 1)


def initial_price(overall: int) -> float:
    """Preço inicial em cartoletas: ~2 C$ (fim de banco) até ~22 C$ (estrelas)."""
    return round(max(MIN_PRICE, 1.5 + max(0, overall - 48) ** 1.9 * 0.017), 2)


def expected_points(price: float, avg_points: float, games: int) -> float:
    """Quanto o mercado 'espera' do jogador: mistura do preço com a média recente."""
    by_price = price * 2.5
    if games <= 0:
        return by_price
    w = min(0.7, 0.2 + games * 0.1)
    return w * avg_points + (1 - w) * by_price


def next_price(price: float, points: float, avg_points: float, games: int, played: bool) -> float:
    """Valoriza quem pontua acima do esperado e desvaloriza quem fica abaixo (máx. ±12% por rodada)."""
    if not played:
        change = -0.03 * price
    else:
        change = (points - expected_points(price, avg_points, games)) * 0.08
        change = max(-0.12 * price, min(0.12 * price, change))
    return round(max(MIN_PRICE, price + change), 2)
