"""League API Routes."""

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from src.web.schemas import (
    SeasonCreate, SeasonResponse, LeagueAction,
    TradeProposal, FreeAgentSigning, DraftPick
)
from src.storage.database import get_db_session
from src.storage.repository import RepositoryFactory
from src.storage.models import Season, GameModeEnum

router = APIRouter()


def get_repos() -> RepositoryFactory:
    with get_db_session() as session:
        yield RepositoryFactory(session)


@router.post("/seasons", response_model=SeasonResponse, status_code=201)
async def create_season(season_data: SeasonCreate, repos: RepositoryFactory = Depends(get_repos)):
    """Cria nova temporada."""
    # Desativar temporada atual se houver
    current = repos.seasons.get_current()
    if current:
        current.is_active = False

    season = repos.seasons.create(
        name=season_data.name,
        year_start=season_data.year_start,
        year_end=season_data.year_end,
        num_teams=season_data.num_teams,
        games_per_team=season_data.games_per_team,
        salary_cap=season_data.salary_cap,
        luxury_tax=season_data.luxury_tax,
        is_active=True,
        current_phase="preseason",
    )

    # Gerar calendário
    _generate_schedule(season, repos)

    return _season_to_response(season)


@router.get("/seasons", response_model=List[SeasonResponse])
async def list_seasons(repos: RepositoryFactory = Depends(get_repos)):
    """Lista todas as temporadas."""
    seasons = repos.seasons.get_all()
    return [_season_to_response(s) for s in seasons]


@router.get("/seasons/current", response_model=SeasonResponse)
async def get_current_season(repos: RepositoryFactory = Depends(get_repos)):
    """Temporada atual."""
    season = repos.seasons.get_current()
    if not season:
        raise HTTPException(404, "Nenhuma temporada ativa")
    return _season_to_response(season)


@router.get("/seasons/{season_id}", response_model=SeasonResponse)
async def get_season(season_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Obtém temporada por ID."""
    season = repos.seasons.get_by_id(season_id)
    if not season:
        raise HTTPException(404, "Temporada não encontrada")
    return _season_to_response(season)


@router.post("/seasons/{season_id}/activate")
async def activate_season(season_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Ativa temporada."""
    repos.seasons.set_active(season_id)
    return {"message": "Temporada ativada"}


@router.post("/seasons/{season_id}/advance-week")
async def advance_week(
    season_id: int,
    background_tasks: BackgroundTasks,
    repos: RepositoryFactory = Depends(get_repos)
):
    """Avança uma semana da temporada."""
    season = repos.seasons.get_by_id(season_id)
    if not season:
        raise HTTPException(404, "Temporada não encontrada")

    # Simular jogos da semana em background
    background_tasks.add_task(_simulate_week_games, season_id, repos)

    repos.seasons.advance_week(season_id)

    return {"message": f"Semana {season.current_week + 1} iniciada", "week": season.current_week + 1}


@router.post("/seasons/{season_id}/simulate")
async def simulate_season(
    season_id: int,
    background_tasks: BackgroundTasks,
    repos: RepositoryFactory = Depends(get_repos)
):
    """Simula temporada completa até playoffs."""
    season = repos.seasons.get_by_id(season_id)
    if not season:
        raise HTTPException(404, "Temporada não encontrada")

    background_tasks.add_task(_simulate_full_season, season_id, repos)

    return {"message": "Temporada sendo simulada em background"}


@router.post("/seasons/{season_id}/playoffs")
async def start_playoffs(
    season_id: int,
    background_tasks: BackgroundTasks,
    repos: RepositoryFactory = Depends(get_repos)
):
    """Inicia playoffs."""
    season = repos.seasons.get_by_id(season_id)
    if not season:
        raise HTTPException(404, "Temporada não encontrada")

    if season.current_phase != "regular":
        raise HTTPException(400, "Temporada regular deve estar concluída")

    background_tasks.add_task(_run_playoffs, season_id, repos)

    return {"message": "Playoffs iniciados"}


@router.post("/action")
async def league_action(action: LeagueAction, repos: RepositoryFactory = Depends(get_repos)):
    """Executa ação na liga."""
    season = repos.seasons.get_current()
    if not season:
        raise HTTPException(404, "Nenhuma temporada ativa")

    if action.action == "simulate_week":
        return await advance_week(season.id, BackgroundTasks(), repos)
    elif action.action == "simulate_season":
        return await simulate_season(season.id, BackgroundTasks(), repos)
    elif action.action == "start_playoffs":
        return await start_playoffs(season.id, BackgroundTasks(), repos)
    elif action.action == "advance_draft":
        # TODO: Implementar draft
        pass

    raise HTTPException(400, "Ação inválida")


@router.get("/schedule")
async def get_schedule(
    week: Optional[int] = None,
    season_id: Optional[int] = None,
    repos: RepositoryFactory = Depends(get_repos)
):
    """Calendário de jogos."""
    if not season_id:
        season = repos.seasons.get_current()
        if not season:
            raise HTTPException(404, "Nenhuma temporada ativa")
        season_id = season.id
        week = week or season.current_week

    games = repos.games.get_season_games(season_id, week)

    return {
        "week": week,
        "games": [
            {
                "id": g.id,
                "game_id": g.game_id,
                "date": g.played_at.isoformat() if g.played_at else None,
                "home": {"id": g.home_team_id, "abbr": g.home_team.abbreviation if g.home_team else "?"},
                "away": {"id": g.away_team_id, "abbr": g.away_team.abbreviation if g.away_team else "?"},
                "home_score": g.home_score,
                "away_score": g.away_score,
                "status": "final" if g.home_score > 0 or g.away_score > 0 else "scheduled",
                "is_playoffs": g.is_playoffs,
            }
            for g in games
        ],
    }


@router.post("/trade")
async def propose_trade(trade: TradeProposal, repos: RepositoryFactory = Depends(get_repos)):
    """Proposta de troca."""
    # Validar times
    team_from = repos.teams.get_by_id(trade.team_from_id)
    team_to = repos.teams.get_by_id(trade.team_to_id)

    if not team_from or not team_to:
        raise HTTPException(404, "Time não encontrado")

    # Validar jogadores
    for pid in trade.players_from + trade.players_to:
        player = repos.players.get_by_id(pid)
        if not player:
            raise HTTPException(404, f"Jogador {pid} não encontrado")

    # TODO: Verificar salary cap matching

    # Executar troca
    for pid in trade.players_from:
        repos.players.update(pid, team_id=trade.team_to_id)
    for pid in trade.players_to:
        repos.players.update(pid, team_id=trade.team_from_id)

    # Registrar transação
    repos.transactions.create(
        season_id=repos.seasons.get_current().id if repos.seasons.get_current() else None,
        transaction_type="trade",
        team_from_id=trade.team_from_id,
        team_to_id=trade.team_to_id,
        players_involved=trade.players_from + trade.players_to,
        picks_involved=trade.picks_from + trade.picks_to,
    )

    return {"message": "Troca realizada com sucesso"}


@router.post("/free-agent")
async def sign_free_agent(signing: FreeAgentSigning, repos: RepositoryFactory = Depends(get_repos)):
    """Assina free agent."""
    player = repos.players.get_by_id(signing.player_id)
    if not player:
        raise HTTPException(404, "Jogador não encontrado")

    if player.team_id:
        raise HTTPException(400, "Jogador não é free agent")

    team = repos.teams.get_by_id(signing.team_id)
    if not team:
        raise HTTPException(404, "Time não encontrado")

    # TODO: Verificar salary cap

    repos.players.update(signing.player_id,
        team_id=signing.team_id,
        contract_years=signing.years,
        annual_salary=signing.annual_salary,
    )

    repos.transactions.create(
        season_id=repos.seasons.get_current().id if repos.seasons.get_current() else None,
        transaction_type="signing",
        team_to_id=signing.team_id,
        players_involved=[signing.player_id],
    )

    return {"message": f"{player.full_name} assinou com {team.name}"}


@router.get("/transactions")
async def get_transactions(
    team_id: Optional[int] = None,
    season_id: Optional[int] = None,
    limit: int = 50,
    repos: RepositoryFactory = Depends(get_repos)
):
    """Histórico de transações."""
    if not season_id:
        season = repos.seasons.get_current()
        if season:
            season_id = season.id

    if team_id:
        transactions = repos.transactions.get_team_transactions(team_id, season_id)
    else:
        transactions = repos.transactions.get_recent_transactions(limit)

    return [
        {
            "id": t.id,
            "date": t.date.isoformat() if t.date else None,
            "type": t.transaction_type,
            "team_from": t.team_from.abbreviation if t.team_from else None,
            "team_to": t.team_to.abbreviation if t.team_to else None,
            "players": [repos.players.get_by_id(pid).full_name for pid in (t.players_involved or []) if repos.players.get_by_id(pid)],
            "details": t.details,
        }
        for t in transactions
    ]


@router.get("/awards/{season_id}")
async def get_awards(season_id: int, repos: RepositoryFactory = Depends(get_repos)):
    """Prêmios da temporada."""
    from src.storage.models import SeasonAward
    with get_db_session() as session:
        awards = session.query(SeasonAward).filter(SeasonAward.season_id == season_id).all()

        return [
            {
                "award": a.award_type,
                "winner": a.winner.full_name if a.winner else None,
                "team": a.team.abbreviation if a.team else None,
                "votes": a.votes,
                "voting": a.voting_results,
            }
            for a in awards
        ]


# Background tasks
def _generate_schedule(season: Season, repos: RepositoryFactory) -> None:
    """Gera calendário da temporada."""
    teams = repos.teams.get_all()
    if len(teams) < 2:
        return

    # Round-robin simples
    import itertools
    import random

    games_per_pair = season.games_per_team // (len(teams) - 1)
    week = 1

    for home, away in itertools.permutations(teams, 2):
        for _ in range(games_per_pair // 2):
            # Alternar casa/fora
            if random.random() < 0.5:
                h, a = home, away
            else:
                h, a = away, home

            repos.games.create(
                game_id=f"GAME_{season.year_start}_{week}_{h.abbreviation}_{a.abbreviation}",
                home_team_id=h.id,
                away_team_id=a.id,
                season_id=season.id,
                week=week,
                mode=GameModeEnum.SEASON,
                quarter_length=12,
            )

            week += 1
            if week > season.games_per_team:
                week = 1


def _simulate_week_games(season_id: int, repos: RepositoryFactory) -> None:
    """Simula jogos de uma semana."""
    from src.simulation.engine import SimulationEngine, GameConfig

    season = repos.seasons.get_by_id(season_id)
    if not season:
        return

    games = repos.games.get_season_games(season_id, season.current_week)
    config = GameConfig()
    engine = SimulationEngine(config)

    for game in games:
        if game.home_score > 0 or game.away_score > 0:
            continue  # Já jogado

        home_team = repos.teams.get_by_id(game.home_team_id)
        away_team = repos.teams.get_by_id(game.away_team_id)

        if not home_team or not away_team:
            continue

        home_coach = _create_coach_from_team(home_team, repos)
        away_coach = _create_coach_from_team(away_team, repos)

        result = engine.simulate_game(home_coach, away_coach, True)
        result.mode = GameModeEnum.SEASON
        result.season_id = season_id

        # Atualizar jogo
        game.home_score = result.home_score
        game.away_score = result.away_score
        game.play_by_play = result.play_by_play
        game.momentum_data = result.momentum_summary
        game.box_score = result.stats
        game.played_at = datetime.fromisoformat(result.date)
        game.mvp_player_id = _get_mvp_id(result, repos)

        # Atualizar standings
        repos.team_stats.update_from_game(season_id, game)

        # Atualizar player stats
        for log in repos.game_logs.get_team_game_logs(game.id, home_team.id):
            repos.player_stats.update_from_game_log(season_id, log)
        for log in repos.game_logs.get_team_game_logs(game.id, away_team.id):
            repos.player_stats.update_from_game_log(season_id, log)

    # Verificar fim da temporada regular
    if season.current_week >= season.games_per_team:
        season.current_phase = "playoffs"
        _calculate_awards(season_id, repos)


def _simulate_full_season(season_id: int, repos: RepositoryFactory) -> None:
    """Simula temporada completa."""
    season = repos.seasons.get_by_id(season_id)
    if not season:
        return

    # Simular semanas restantes
    for week in range(season.current_week, season.games_per_team + 1):
        _simulate_week_games(season_id, repos)
        season.current_week = week + 1

    # Playoffs
    _run_playoffs(season_id, repos)


def _run_playoffs(season_id: int, repos: RepositoryFactory) -> None:
    """Executa playoffs."""
    from src.simulation.engine import SimulationEngine, GameConfig

    season = repos.seasons.get_by_id(season_id)
    if not season:
        return

    # Get playoff teams (top 8)
    standings = repos.team_stats.get_standings(season_id)
    playoff_teams = [repos.teams.get_by_id(s.team_id) for s in standings[:8]]

    config = GameConfig()
    engine = SimulationEngine(config)

    # Simples: bracket fixo 1v8, 2v7, 3v6, 4v5
    matchups = [
        (playoff_teams[0], playoff_teams[7]),
        (playoff_teams[1], playoff_teams[6]),
        (playoff_teams[2], playoff_teams[5]),
        (playoff_teams[3], playoff_teams[4]),
    ]

    round_names = ["First Round", "Semifinals", "Conference Finals", "Finals"]
    current_teams = playoff_teams

    for round_name in round_names:
        if len(current_teams) <= 1:
            break

        next_teams = []
        for i in range(0, len(current_teams), 2):
            if i + 1 >= len(current_teams):
                next_teams.append(current_teams[i])
                continue

            home = current_teams[i]
            away = current_teams[i + 1]

            home_coach = _create_coach_from_team(home, repos)
            away_coach = _create_coach_from_team(away, repos)

            # Best of 7
            series = _simulate_series(engine, home_coach, away_coach, repos, season_id, round_name)
            next_teams.append(series["winner_team"])

        current_teams = next_teams

    if current_teams:
        champion = current_teams[0]
        # MVP das finais
        # TODO: determinar FMVP
        fmvp = champion.titulares[0] if champion.titulares else None

        repos.seasons.complete_season(season_id, champion.id, fmvp.id if fmvp else 0)


def _simulate_series(engine, home_coach, away_coach, repos, season_id, round_name) -> dict:
    """Simula série melhor de 7."""
    home_wins = 0
    away_wins = 0
    games = []

    for game_num in range(7):
        is_home = game_num in [0, 1, 4, 6]  # Formato 2-2-1-1-1

        result = engine.simulate_game(home_coach, away_coach, is_home)
        result.mode = GameModeEnum.PLAYOFFS
        result.season_id = season_id

        games.append(result)

        if result.winner == home_coach.nome:
            home_wins += 1
        else:
            away_wins += 1

        if home_wins >= 4 or away_wins >= 4:
            break

    winner_team = home_coach if home_wins > away_wins else away_coach
    loser_team = away_coach if home_wins > away_wins else home_coach

    return {
        "home_team": home_coach.nome,
        "away_team": away_coach.nome,
        "home_wins": home_wins,
        "away_wins": away_wins,
        "winner_team": winner_team,
        "games": games,
    }


def _create_coach_from_team(team, repos):
    from src.tecnico import Tecnico
    coach_db = repos.coaches.get_by_team(team.id)
    coach = Tecnico(coach_db.name if coach_db else f"{team.name} Coach")

    players = repos.players.get_by_team(team.id)
    for p in players:
        from src.jogador import Armador, Ala, Pivo
        from src.atributos import Atributo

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


def _get_mvp_id(result, repos):
    """Retorna ID do MVP."""
    mvp_name = result.get("mvp")
    if not mvp_name:
        return None

    # Buscar jogador pelo nome
    for p in repos.players.get_top_players(500):
        if p.full_name == mvp_name:
            return p.id
    return None


def _calculate_awards(season_id: int, repos: RepositoryFactory) -> None:
    """Calcula prêmios da temporada."""
    # TODO: Implementar votação de prêmios
    pass


def _season_to_response(season) -> SeasonResponse:
    return SeasonResponse(
        id=season.id,
        name=season.name,
        year_start=season.year_start,
        year_end=season.year_end,
        is_active=season.is_active,
        is_completed=season.is_completed,
        current_week=season.current_week,
        current_phase=season.current_phase,
        champion_id=season.champion_team_id,
    )


# Export endpoints
@router.get("/export")
async def export_data(
    format: str = "json",
    repos: RepositoryFactory = Depends(get_repos)
):
    """Exporta todos os dados da liga."""
    import json
    import csv
    import io
    from datetime import datetime

    if format == "json":
        # Exportar tudo em JSON
        teams = repos.teams.get_all()
        players = repos.players.get_top_players(1000)
        seasons = repos.seasons.get_all()
        games = repos.games.get_recent_games(1000)

        data = {
            "exported_at": datetime.now().isoformat(),
            "teams": [
                {
                    "id": t.id,
                    "abbreviation": t.abbreviation,
                    "name": t.name,
                    "city": t.city,
                    "conference": t.conference,
                    "division": t.division,
                    "arena": t.arena,
                    "primary_color": t.primary_color,
                    "secondary_color": t.secondary_color,
                    "founded_year": t.founded_year,
                }
                for t in teams
            ],
            "players": [
                {
                    "id": p.id,
                    "first_name": p.first_name,
                    "last_name": p.last_name,
                    "jersey_number": p.jersey_number,
                    "position": p.position.value,
                    "team_id": p.team_id,
                    "height_cm": p.height_cm,
                    "weight_kg": p.weight_kg,
                    "age": p.age,
                    "overall": p.overall,
                    "potential": p.potential,
                    "nationality": p.nationality,
                    "annual_salary": p.annual_salary,
                    "contract_years": p.contract_years,
                }
                for p in players
            ],
            "seasons": [
                {
                    "id": s.id,
                    "name": s.name,
                    "year_start": s.year_start,
                    "year_end": s.year_end,
                    "num_teams": s.num_teams,
                    "games_per_team": s.games_per_team,
                    "salary_cap": s.salary_cap,
                    "luxury_tax": s.luxury_tax,
                    "is_completed": s.is_completed,
                }
                for s in seasons
            ],
            "games": [
                {
                    "id": g.id,
                    "game_id": g.game_id,
                    "home_team_id": g.home_team_id,
                    "away_team_id": g.away_team_id,
                    "season_id": g.season_id,
                    "week": g.week,
                    "mode": g.mode.value if g.mode else None,
                    "home_score": g.home_score,
                    "away_score": g.away_score,
                    "played_at": g.played_at.isoformat() if g.played_at else None,
                }
                for g in games
            ],
        }

        from fastapi.responses import Response
        return Response(
            content=json.dumps(data, ensure_ascii=False, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f"attachment; filename=basketball_export_{datetime.now().strftime('%Y%m%d')}.json"}
        )

    elif format == "csv":
        # Exportar em múltiplos CSVs zipados
        import zipfile
        buffer = io.BytesIO()

        with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
            # Teams CSV
            teams = repos.teams.get_all()
            teams_csv = io.StringIO()
            writer = csv.writer(teams_csv)
            writer.writerow(["id", "abbreviation", "name", "city", "conference", "division", "arena", "primary_color", "secondary_color", "founded_year"])
            for t in teams:
                writer.writerow([t.id, t.abbreviation, t.name, t.city, t.conference, t.division, t.arena, t.primary_color, t.secondary_color, t.founded_year])
            zf.writestr("teams.csv", teams_csv.getvalue())

            # Players CSV
            players = repos.players.get_top_players(1000)
            players_csv = io.StringIO()
            writer = csv.writer(players_csv)
            writer.writerow(["id", "first_name", "last_name", "jersey_number", "position", "team_id", "height_cm", "weight_kg", "age", "overall", "potential", "nationality", "annual_salary", "contract_years"])
            for p in players:
                writer.writerow([p.id, p.first_name, p.last_name, p.jersey_number, p.position.value, p.team_id or "", p.height_cm, p.weight_kg, p.age, p.overall, p.potential, p.nationality, p.annual_salary, p.contract_years])
            zf.writestr("players.csv", players_csv.getvalue())

        from fastapi.responses import Response
        buffer.seek(0)
        return Response(
            content=buffer.getvalue(),
            media_type="application/zip",
            headers={"Content-Disposition": f"attachment; filename=basketball_export_{datetime.now().strftime('%Y%m%d')}.zip"}
        )

    raise HTTPException(400, "Formato inválido. Use 'json' ou 'csv'")


# Admin endpoints
@router.delete("/seasons/current/clear")
async def clear_current_season(repos: RepositoryFactory = Depends(get_repos)):
    """Limpa a temporada atual (remove jogos, stats, mantém times/jogadores)."""
    season = repos.seasons.get_current()
    if not season:
        raise HTTPException(404, "Nenhuma temporada ativa")

    # Deletar jogos da temporada
    repos.games.delete_season_games(season.id)

    # Resetar team stats
    repos.team_stats.delete_season_stats(season.id)

    # Resetar player stats
    repos.player_stats.delete_season_stats(season.id)

    # Deletar game logs
    repos.game_logs.delete_season_logs(season.id)

    # Deletar transações
    repos.transactions.delete_season_transactions(season.id)

    # Deletar prêmios
    from src.storage.models import SeasonAward
    with get_db_session() as session:
        session.query(SeasonAward).filter(SeasonAward.season_id == season.id).delete()
        session.commit()

    # Resetar temporada
    season.current_week = 0
    season.current_phase = "preseason"
    season.is_completed = False
    season.champion_team_id = None

    return {"message": "Temporada limpa com sucesso"}


@router.delete("/admin/reset-all")
async def reset_all_data(repos: RepositoryFactory = Depends(get_repos)):
    """RESETA TODOS OS DADOS - IRREVERSÍVEL."""
    # Deletar tudo em ordem de dependência
    repos.games.delete_all()
    repos.game_logs.delete_all()
    repos.player_stats.delete_all()
    repos.team_stats.delete_all()
    repos.transactions.delete_all()
    repos.seasons.delete_all()
    repos.players.delete_all()
    repos.coaches.delete_all()
    repos.teams.delete_all()

    # Resetar banco (opcional: recriar schema)
    return {"message": "Todos os dados foram apagados permanentemente"}