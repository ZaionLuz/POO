"""Médias de 40 jogos devem ficar perto da NBA (faixas largas para não oscilar)."""
import random
import statistics as st

from src.services.game_service import GameService


def test_league_averages_close_to_nba(session):
    random.seed(11)
    svc = GameService(session)
    team = {k: [] for k in ("pts", "fga", "fgm", "tpa", "tpm", "fta", "reb", "ast", "to")}
    max_min, top_pts = [], []
    for i in range(40):
        home, away = 1 + i % 10, 1 + (i + 1 + i // 10) % 10
        if home == away:
            away = 1 + (away % 10)
        res = svc.new_game(home, away).simulate_rest()
        for side in ("home", "away"):
            ps = res["stats"][side]["players"]
            sp = lambda k, i: sum(int(p[k].split("/")[i]) for p in ps)
            team["pts"].append(sum(p["pts"] for p in ps))
            team["fga"].append(sp("fg", 1)); team["fgm"].append(sp("fg", 0))
            team["tpa"].append(sp("3pt", 1)); team["tpm"].append(sp("3pt", 0))
            team["fta"].append(sp("ft", 1))
            team["reb"].append(sum(p["reb"] for p in ps))
            team["ast"].append(sum(p["ast"] for p in ps))
            team["to"].append(sum(p["to"] for p in ps))
            max_min.append(max(p["min"] for p in ps))
            top_pts.append(max(p["pts"] for p in ps))
    m = {k: st.mean(v) for k, v in team.items()}
    assert 102 <= m["pts"] <= 122
    assert 0.44 <= m["fgm"] / m["fga"] <= 0.51
    assert 0.32 <= m["tpm"] / m["tpa"] <= 0.40
    assert 28 <= m["tpa"] <= 42
    assert 16 <= m["fta"] <= 28
    assert 39 <= m["reb"] <= 50
    assert 21 <= m["ast"] <= 31
    assert 10 <= m["to"] <= 17
    assert 32 <= st.mean(max_min) <= 40       # ninguém joga 45+ minutos
    assert 22 <= st.mean(top_pts) <= 36       # cestinha do jogo em faixa realista
