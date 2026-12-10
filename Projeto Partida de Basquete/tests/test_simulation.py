import random

import pytest

from src.jogador import Ala, Armador, Pivo
from src.simulation import SimulationEngine
from src.simulation.engine import GameConfig
from src.simulation.play_by_play import PlayByPlayEngine
from src.tecnico import Tecnico


def make_team(name: str, offset: int = 0) -> Tecnico:
    t = Tecnico(name)
    classes = [Armador, Ala, Ala, Pivo, Pivo, Armador, Ala, Ala, Pivo, Ala]
    for i, cls in enumerate(classes):
        t.adicionar_jogador(cls(f"{name} {i}", i + offset))
    return t


@pytest.fixture(autouse=True)
def _seed():
    random.seed(7)


def test_full_game_has_winner_and_quarters():
    res = PlayByPlayEngine(make_team("A"), make_team("B")).simulate_game()
    assert res["home_score"] != res["away_score"]
    assert len(res["quarters"]) >= 4
    assert sum(q["home"] for q in res["quarters"]) == res["home_score"]
    assert sum(q["away"] for q in res["quarters"]) == res["away_score"]


def test_scores_are_realistic_and_no_empty_possessions():
    res = PlayByPlayEngine(make_team("A"), make_team("B")).simulate_game()
    assert 60 <= res["home_score"] <= 160
    assert 60 <= res["away_score"] <= 160
    assert all(p["shooter"] for p in res["plays"]), "time sem jogadores aptos"


def test_step_api_progresses_and_ends():
    eng = PlayByPlayEngine(make_team("A"), make_team("B"), quarter_length=2)
    plays = []
    while (p := eng.step()) is not None:
        plays.append(p)
    assert eng.is_finished
    assert eng.step() is None
    assert plays[-1]["home_score"] == eng.result["home_score"]
    assert {"x", "y", "momentum", "clock", "quarter"} <= plays[0].keys()


def test_minutes_add_up_to_game_length():
    home = make_team("A")
    eng = PlayByPlayEngine(home, make_team("B"), quarter_length=12)
    res = eng.simulate_game()
    total = sum(j.stats.minutos_jogados for j in home.todos_jogadores)
    expected = 5 * (48 + 5 * (len(res["quarters"]) - 4))
    assert abs(total - expected) < 1


def test_bench_is_used():
    home = make_team("A")
    PlayByPlayEngine(home, make_team("B")).simulate_game()
    assert sum(1 for j in home.todos_jogadores if j.stats.minutos_jogados > 0) > 5


def test_timeout_and_substitution():
    home, away = make_team("A"), make_team("B")
    eng = PlayByPlayEngine(home, away)
    eng.start()
    assert eng.call_timeout(True)
    assert eng.state.home_timeouts == 5
    out, inn = home.titulares[0].nome, home.reservas[0].nome
    assert eng.substitute(True, out, inn)
    assert inn in [j.nome for j in home.titulares]
    assert not eng.substitute(True, "ninguém", inn)


def test_simulation_engine_respects_quarter_length():
    engine = SimulationEngine(GameConfig(quarter_length=5))
    result = engine.simulate_game(make_team("A"), make_team("B"))
    assert result.home_score + result.away_score < 150
    assert result.winner in ("A", "B")


def test_injuries_take_player_off_court():
    random.seed(3)
    home, away = make_team("Casa"), make_team("Fora")
    eng = PlayByPlayEngine(home, away, quarter_length=12, injury_rate=200)
    eng.simulate_game()
    assert eng.injuries
    names = {i["player"] for i in eng.injuries}
    # Lesionado com mais de um quarto fora não pode estar em quadra no fim
    long_out = {i["player"] for i in eng.injuries if i["quarters"] >= 99}
    on_court = {j.nome for j in home.titulares + away.titulares}
    assert not (long_out & on_court)
    assert any(p.get("injury") for p in eng.plays)
    assert names


def test_injuries_can_be_disabled():
    random.seed(3)
    eng = PlayByPlayEngine(make_team("Casa"), make_team("Fora"), enable_injuries=False, injury_rate=200)
    eng.simulate_game()
    assert eng.injuries == []


def test_assists_are_spread_across_positions():
    random.seed(5)
    eng = PlayByPlayEngine(make_team("Casa"), make_team("Fora"))
    res = eng.simulate_game()
    players = res["stats"]["home"]["players"] + res["stats"]["away"]["players"]
    total = sum(p["ast"] for p in players)
    non_guard = sum(p["ast"] for p in players if p["position"] != "Armador")
    assert total > 20
    assert non_guard / total > 0.25
