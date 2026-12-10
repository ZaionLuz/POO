"""Fantasy: regras puras, serviço (rodadas, preços, ligas) e API."""
import os

import pytest
from fastapi.testclient import TestClient

from src.fantasy import FantasyError, FantasyService, fantasy_points, next_price
from src.storage.models import FantasyRound


def test_scoring_rules():
    assert fantasy_points({"pts": 20, "reb": 5, "ast": 4, "stl": 1, "blk": 1, "tov": 2, "fg3m": 2}) == 37.0
    # duplo-duplo e triplo-duplo
    assert fantasy_points({"pts": 10, "reb": 10}) == 10 + 12 + 2
    assert fantasy_points({"pts": 10, "reb": 10, "ast": 10}) == 10 + 12 + 15 + 2 + 3


def test_price_moves_with_performance():
    assert next_price(10, 45, 25, 3, True) > 10
    assert next_price(10, 5, 25, 3, True) < 10
    assert next_price(10, 0, 0, 0, False) < 10
    assert next_price(10, 500, 25, 3, True) <= 11.2  # teto de 12%
    assert next_price(1.0, 0, 0, 0, False) == 1.0    # preço mínimo


def _auto_lineup(svc, budget):
    market = svc.market()
    slots, spent = {}, 0.0
    for pos in ("PG", "SG", "SF", "PF", "C"):
        p = min((r for r in market if r["position"] == pos), key=lambda r: r["price"])
        slots[pos] = p["id"]
        spent += p["price"]
    bench = sorted((r for r in market if r["id"] not in slots.values()), key=lambda r: r["price"])[:3]
    for i, p in enumerate(bench):
        slots[f"B{i + 1}"] = p["id"]
    return slots


def test_service_round_flow(session):
    svc = FantasyService(session)
    ana, _ = svc.register("ana", "segredo1", "Ana FC")
    bia, _ = svc.register("bia", "segredo1", "Bia FC")
    with pytest.raises(FantasyError):
        svc.register("ana", "outrasenha", "x")
    with pytest.raises(FantasyError):
        svc.login("ana", "errada")

    slots = _auto_lineup(svc, ana.balance)
    with pytest.raises(FantasyError):  # sem capitão válido
        svc.save_lineup(ana, slots, captain_id=slots["B1"])
    wrong = dict(slots, PG=slots["C"], C=slots["PG"])
    with pytest.raises(FantasyError):  # posição errada
        svc.save_lineup(ana, wrong, captain_id=slots["SG"])
    lineup = svc.save_lineup(ana, slots, captain_id=slots["PG"])
    assert lineup["saved"] and lineup["cost"] <= ana.balance

    r1 = svc.current_round().number
    res = svc.process_round()
    assert res["round"] == r1 and res["games"] == 5 and res["next_round"] != r1
    rnd = session.query(FantasyRound).filter_by(number=r1).first()
    assert rnd.status == "closed"
    assert ana.total_points > 0 and bia.total_points == 0
    assert ana.balance != 100.0  # patrimônio acompanhou os preços
    assert [r["username"] for r in svc.ranking()][0] == "ana"

    # escalação anterior é sugerida na rodada seguinte
    assert svc.lineup_dict(ana)["from_previous"]

    lg = svc.create_league(ana, "Amigos do Basquete")
    svc.join_league(bia, lg.code.lower())
    assert {r["username"] for r in svc.ranking(league_id=lg.id)} == {"ana", "bia"}
    with pytest.raises(FantasyError):
        svc.join_league(bia, "ZZZZZZ")


def test_budget_limit(session):
    svc = FantasyService(session)
    user, _ = svc.register("rico", "segredo1", "")
    market = svc.market(sort="price")
    slots = {pos: next(r["id"] for r in market if r["position"] == pos) for pos in ("PG", "SG", "SF", "PF", "C")}
    user.balance = 10.0
    with pytest.raises(FantasyError, match="custa"):
        svc.save_lineup(user, slots, captain_id=slots["PG"])


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("fantasy")
    os.environ["BASKETBALL_WEB_DB"] = str(tmp / "web.db")
    os.environ["FANTASY_ADMIN_KEY"] = "chave-teste"
    from src.storage import database
    database.close_db()
    from src.web.main import app
    with TestClient(app) as c:
        yield c
    database.close_db()
    os.environ.pop("BASKETBALL_WEB_DB", None)
    os.environ.pop("FANTASY_ADMIN_KEY", None)


def test_api_flow(client):
    assert client.get("/app/").status_code == 200
    assert client.get("/app/manifest.webmanifest").status_code == 200
    assert client.get("/api/fantasy/me").status_code == 401

    r = client.post("/api/fantasy/register", json={"username": "carlos", "password": "segredo1", "team_name": "Carlos <b>FC</b>"})
    assert r.status_code == 201
    h = {"Authorization": "Bearer " + r.json()["token"]}
    assert client.get("/api/fantasy/me", headers=h).json()["user"]["balance"] == 100.0

    players = client.get("/api/fantasy/market?sort=price").json()["players"]
    cheap = sorted(players, key=lambda p: p["price"])
    slots = {pos: next(p["id"] for p in cheap if p["position"] == pos) for pos in ("PG", "SG", "SF", "PF", "C")}
    r = client.put("/api/fantasy/lineup", headers=h, json={"slots": slots, "captain_id": slots["SF"]})
    assert r.status_code == 200, r.text
    bad = client.put("/api/fantasy/lineup", headers=h, json={"slots": {"PG": slots["PG"]}, "captain_id": slots["PG"]})
    assert bad.status_code == 400 and "titulares" in bad.json()["detail"]

    assert client.post("/api/fantasy/admin/process-round").status_code == 403
    assert client.post("/api/fantasy/admin/process-round", headers={"X-Admin-Key": "chave-teste"}).status_code == 200
    last = client.get("/api/fantasy/rounds/last", headers=h).json()
    assert last["points"] is not None and last["ranking"][0]["username"] == "carlos"

    lg = client.post("/api/fantasy/leagues", headers=h, json={"name": "Liga Teste"}).json()
    assert client.get(f"/api/fantasy/leagues/{lg['id']}", headers=h).json()["ranking"][0]["username"] == "carlos"
    r2 = client.post("/api/fantasy/register", json={"username": "dani", "password": "segredo1"})
    h2 = {"Authorization": "Bearer " + r2.json()["token"]}
    assert client.get(f"/api/fantasy/leagues/{lg['id']}", headers=h2).status_code == 404  # não é membro
    assert client.post("/api/fantasy/leagues/join", headers=h2, json={"code": lg["code"]}).status_code == 200
    assert len(client.get(f"/api/fantasy/leagues/{lg['id']}", headers=h2).json()["ranking"]) == 2

    client.post("/api/fantasy/logout", headers=h)
    assert client.get("/api/fantasy/me", headers=h).status_code == 401


def test_api_account_endpoints(client):
    from src.fantasy import mailer
    r = client.post("/api/fantasy/register", json={"username": "elisa", "password": "segredo1", "email": "elisa@ex.com"})
    h = {"Authorization": "Bearer " + r.json()["token"]}
    assert client.patch("/api/fantasy/me", headers=h, json={"team_name": "Elisa Hoops"}).json()["user"]["team_name"] == "Elisa Hoops"
    assert client.post("/api/fantasy/me/password", headers=h, json={"current": "errada", "new": "nova123"}).status_code == 400
    mailer.OUTBOX.clear()
    r = client.post("/api/fantasy/password/forgot", json={"identifier": "elisa"})
    assert r.status_code == 200 and mailer.OUTBOX
    token = mailer.OUTBOX[-1].get_content().split("/#/redefinir/")[1].split()[0]
    assert client.post("/api/fantasy/password/reset", json={"token": token, "password": "nova123"}).status_code == 200
    assert client.post("/api/fantasy/login", json={"username": "elisa", "password": "nova123"}).status_code == 200
    assert client.get("/api/fantasy/push/key").json()["enabled"] in (True, False)


def test_api_rate_limit(client):
    from src.web.routes import fantasy as routes
    routes.AUTH_LIMIT.hits.clear()
    codes = [client.post("/api/fantasy/login", json={"username": "ninguem", "password": "x"}).status_code for _ in range(12)]
    assert codes[0] == 401 and codes[-1] == 429
    routes.AUTH_LIMIT.hits.clear()
