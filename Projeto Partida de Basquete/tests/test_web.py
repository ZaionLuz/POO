import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("web")
    old_cwd = os.getcwd()
    os.chdir(tmp)  # garante que nada depende do cwd
    os.environ["BASKETBALL_WEB_DB"] = str(tmp / "web.db")
    from src.web.main import app
    with TestClient(app) as c:
        yield c
    os.chdir(old_cwd)
    os.environ.pop("BASKETBALL_WEB_DB", None)


@pytest.mark.parametrize("url", ["/", "/teams", "/players", "/league", "/simulation", "/replays", "/settings"])
def test_pages_render(client, url):
    r = client.get(url)
    assert r.status_code == 200
    assert "cdn.tailwindcss.com" not in r.text
    assert "/static/vendor/tailwind.css" in r.text


@pytest.mark.parametrize("asset", [
    "/static/vendor/tailwind.css", "/static/vendor/chart.umd.min.js",
    "/static/vendor/alpine.min.js", "/static/vendor/fontawesome/css/all.min.css",
    "/static/vendor/fonts/fonts.css",
])
def test_static_assets_served_offline(client, asset):
    assert client.get(asset).status_code == 200


def test_api_teams(client):
    r = client.get("/api/teams/")
    assert r.status_code == 200
    assert len(r.json()) >= 10


def test_create_game_saves_quarters_and_logs(client):
    r = client.post("/api/games/", json={"home_team_id": 1, "away_team_id": 2})
    assert r.status_code in (200, 201), r.text
    data = r.json()
    assert data["home_score"] > 0 and data["away_score"] > 0
    assert data["home_q1"] + data["home_q2"] + data["home_q3"] + data["home_q4"] + (data["home_ot"] or 0) == data["home_score"]
