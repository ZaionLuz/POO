from src.services import GameService, LeagueService, build_team
from src.services.league_service import round_robin
from src.storage.models import Game, GameLog, Player, Team
from src.storage.repository import PlayerRepository, TeamRepository
from src.storage.seed import seed_database


def test_seed_creates_teams_and_players(session):
    assert session.query(Team).count() == 10
    assert session.query(Player).count() >= 120
    assert seed_database(session) is False  # não duplica


def test_seed_reset_recreates(session):
    seed_database(session, reset=True, seed=1)
    assert session.query(Team).count() == 10


def test_team_repository_crud(session):
    repo = TeamRepository(session)
    t = repo.create(name="Tigres", abbreviation="TIG", city="Recife", conference="East")
    assert repo.get_by_abbreviation("TIG").id == t.id
    repo.update(t.id, city="Olinda")
    assert repo.get_by_id(t.id).city == "Olinda"
    assert repo.delete(t.id)


def test_player_repository_queries(session):
    repo = PlayerRepository(session)
    team = session.query(Team).first()
    assert len(repo.get_by_team(team.id)) >= 12
    top = repo.get_top_players(5)
    assert len(top) == 5
    assert top[0].overall >= top[-1].overall


def test_build_team_has_valid_lineup(session):
    team = session.query(Team).first()
    built = build_team(session, team)
    assert built.coach.validar_time()
    assert len(set(built.player_ids)) == len(built.player_ids)


def test_game_is_saved_with_box_score(session):
    t1, t2 = [t.id for t in session.query(Team).limit(2)]
    game = GameService(session).quick_sim(t1, t2)
    saved = session.get(Game, game.id)
    assert saved.home_score > 0 and saved.away_score > 0
    assert saved.home_q1 + saved.home_q2 + saved.home_q3 + saved.home_q4 + saved.home_ot == saved.home_score
    assert saved.box_score["home"]["players"]
    assert saved.play_by_play and "x" in saved.play_by_play[0]
    logs = session.query(GameLog).filter(GameLog.game_id == game.id).all()
    assert sum(l.points for l in logs if l.team_id == t1) == saved.home_score


def test_round_robin_every_pair_once():
    days = round_robin([1, 2, 3, 4], double=False)
    pairs = {frozenset(p) for d in days for p in d}
    assert len(pairs) == 6


def test_full_season_with_playoffs(session):
    league = LeagueService(session)
    season = league.create_season(2026)
    league.simulate_days(season, 3)
    rows = league.standings(season)
    assert sum(r["gp"] for r in rows) == 3 * 5 * 2
    league.simulate_until_end(season)
    assert season.is_completed
    assert season.champion_team_id is not None
    series = league.series(season)
    assert series["Final"]["winner"] == season.champion_team_id
