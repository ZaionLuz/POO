"""Repository layer for data access."""

from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime
from sqlalchemy import func, and_, or_, desc, asc, delete, text
from sqlalchemy.orm import Session, joinedload

from .models import (
    Team, Coach, Player, Game, GameLog, Season,
    TeamSeasonStats, PlayerSeasonStats, SeasonAward,
    DraftClass, Transaction, PositionEnum, GameModeEnum
)
from .database import get_db_session


class BaseRepository:
    """Base repository com operações CRUD comuns."""

    def __init__(self, session: Optional[Session] = None):
        self._session = session
        self._owns_session = session is None

    @property
    def session(self) -> Session:
        if self._session is None:
            self._session = get_db_session().__enter__()
        return self._session

    def close(self) -> None:
        if self._owns_session and self._session:
            get_db_session().__exit__(None, None, None)
            self._session = None


class TeamRepository(BaseRepository):
    """Repositório de times."""

    def create(self, **kwargs) -> Team:
        team = Team(**kwargs)
        self.session.add(team)
        self.session.flush()
        return team

    def get_by_id(self, team_id: int) -> Optional[Team]:
        return self.session.query(Team).filter(Team.id == team_id).first()

    def get_by_abbreviation(self, abbr: str) -> Optional[Team]:
        return self.session.query(Team).filter(Team.abbreviation == abbr.upper()).first()

    def get_by_name(self, name: str) -> Optional[Team]:
        return self.session.query(Team).filter(Team.name == name).first()

    def get_all(self, active_only: bool = True) -> List[Team]:
        query = self.session.query(Team)
        if active_only:
            query = query.filter(Team.is_active == True)
        return query.order_by(Team.name).all()

    def get_by_conference(self, conference: str) -> List[Team]:
        return self.session.query(Team).filter(Team.conference == conference).all()

    def update(self, team_id: int, **kwargs) -> Optional[Team]:
        team = self.get_by_id(team_id)
        if team:
            for key, value in kwargs.items():
                setattr(team, key, value)
            team.updated_at = datetime.now()
            self.session.flush()
        return team

    def delete(self, team_id: int) -> bool:
        team = self.get_by_id(team_id)
        if team:
            self.session.delete(team)
            return True
        return False

    def delete_all(self) -> int:
        """Deleta todos os times."""
        result = self.session.execute(delete(Team))
        return result.rowcount

    def get_standings(self, season_id: int) -> List[Dict]:
        """Retorna classificação da temporada."""
        query = text("""
            SELECT t.*, tss.wins, tss.losses, tss.win_pct, tss.conference_rank,
                   tss.division_rank, tss.net_rating, tss.points_per_game,
                   tss.opp_points_per_game, tss.home_wins, tss.home_losses,
                   tss.away_wins, tss.away_losses, tss.current_streak,
                   tss.made_playoffs, tss.playoff_seed
            FROM teams t
            JOIN team_season_stats tss ON t.id = tss.team_id
            WHERE tss.season_id = :season_id
            ORDER BY tss.conference_rank, tss.win_pct DESC
        """)
        result = self.session.execute(query, {"season_id": season_id})
        return [dict(row._mapping) for row in result]


class CoachRepository(BaseRepository):
    """Repositório de técnicos."""

    def create(self, **kwargs) -> Coach:
        coach = Coach(**kwargs)
        self.session.add(coach)
        self.session.flush()
        return coach

    def get_by_id(self, coach_id: int) -> Optional[Coach]:
        return self.session.query(Coach).filter(Coach.id == coach_id).first()

    def get_by_team(self, team_id: int) -> Optional[Coach]:
        return self.session.query(Coach).filter(Coach.team_id == team_id).first()

    def get_all(self) -> List[Coach]:
        return self.session.query(Coach).all()

    def update(self, coach_id: int, **kwargs) -> Optional[Coach]:
        coach = self.get_by_id(coach_id)
        if coach:
            for key, value in kwargs.items():
                setattr(coach, key, value)
            coach.updated_at = datetime.now()
            self.session.flush()
        return coach

    def delete_all(self) -> int:
        """Deleta todos os técnicos."""
        result = self.session.execute(delete(Coach))
        return result.rowcount


class PlayerRepository(BaseRepository):
    """Repositório de jogadores."""

    def _calculate_overall(self, player: Player) -> int:
        """Calcula overall baseado na posição e atributos."""
        weights = player._get_position_weights()
        total = sum(getattr(player, attr, 50) * weight for attr, weight in weights.items())
        return round(total)

    def create(self, **kwargs) -> Player:
        player = Player(**kwargs)
        player.overall = self._calculate_overall(player)
        self.session.add(player)
        self.session.flush()
        return player

    def get_by_id(self, player_id: int) -> Optional[Player]:
        return self.session.query(Player).options(
            joinedload(Player.team)
        ).filter(Player.id == player_id).first()

    def get_by_team(self, team_id: int) -> List[Player]:
        return self.session.query(Player).filter(Player.team_id == team_id).all()

    def get_free_agents(self, position: Optional[PositionEnum] = None,
                        min_overall: int = 0, max_age: int = 40) -> List[Player]:
        query = self.session.query(Player).filter(Player.team_id.is_(None))
        if position:
            query = query.filter(Player.position == position)
        if min_overall > 0:
            query = query.filter(Player.overall >= min_overall)
        query = query.filter(Player.age <= max_age)
        return query.order_by(desc(Player.overall)).all()

    def get_top_players(self, limit: int, position: Optional[PositionEnum] = None) -> List[Player]:
        query = self.session.query(Player).filter(Player.is_active == True)
        if position:
            query = query.filter(Player.position == position)
        return query.order_by(desc(Player.overall)).limit(limit).all()

    def search(self, query_str: str, limit: int = 20) -> List[Player]:
        return self.session.query(Player).filter(
            or_(
                Player.first_name.ilike(f"%{query_str}%"),
                Player.last_name.ilike(f"%{query_str}%")
            )
        ).limit(limit).all()

    def update(self, player_id: int, **kwargs) -> Optional[Player]:
        player = self.get_by_id(player_id)
        if player:
            # Check if any attribute affecting overall is being updated
            attribute_fields = {
                'shooting_2', 'shooting_3', 'layup', 'dunk', 'post_moves', 'passing',
                'ball_handling', 'offensive_rebound', 'perimeter_defense', 'interior_defense',
                'steal', 'block', 'defensive_rebound', 'speed', 'acceleration', 'strength',
                'stamina', 'vertical', 'lateral_quickness', 'basketball_iq', 'leadership',
                'composure', 'consistency', 'clutch', 'work_ethic', 'position'
            }
            attrs_changed = any(k in attribute_fields for k in kwargs)

            for key, value in kwargs.items():
                setattr(player, key, value)
            player.updated_at = datetime.now()

            if attrs_changed:
                player.overall = self._calculate_overall(player)

            self.session.flush()
        return player

    def bulk_create(self, players_data: List[Dict]) -> List[Player]:
        """Cria múltiplos jogadores em batch."""
        players = [Player(**data) for data in players_data]
        self.session.bulk_save_objects(players)
        self.session.flush()
        return players

    def delete_all(self) -> int:
        """Deleta todos os jogadores."""
        result = self.session.execute(delete(Player))
        return result.rowcount


class GameRepository(BaseRepository):
    """Repositório de partidas."""

    def create(self, **kwargs) -> Game:
        game = Game(**kwargs)
        self.session.add(game)
        self.session.flush()
        return game

    def get_by_id(self, game_id: int) -> Optional[Game]:
        return self.session.query(Game).options(
            joinedload(Game.home_team),
            joinedload(Game.away_team),
            joinedload(Game.mvp)
        ).filter(Game.id == game_id).first()

    def get_by_game_id(self, game_id: str) -> Optional[Game]:
        return self.session.query(Game).filter(Game.game_id == game_id).first()

    def get_team_games(self, team_id: int, season_id: Optional[int] = None,
                       limit: int = 10) -> List[Game]:
        query = self.session.query(Game).filter(
            or_(Game.home_team_id == team_id, Game.away_team_id == team_id)
        )
        if season_id:
            query = query.filter(Game.season_id == season_id)
        return query.order_by(desc(Game.played_at)).limit(limit).all()

    def get_season_games(self, season_id: int, week: Optional[int] = None) -> List[Game]:
        query = self.session.query(Game).filter(Game.season_id == season_id)
        if week:
            query = query.filter(Game.week == week)
        return query.order_by(Game.week, Game.played_at).all()

    def get_recent_games(self, limit: int = 10) -> List[Game]:
        return self.session.query(Game).options(
            joinedload(Game.home_team),
            joinedload(Game.away_team)
        ).order_by(desc(Game.played_at)).limit(limit).all()

    def get_head_to_head(self, team1_id: int, team2_id: int,
                         season_id: Optional[int] = None) -> List[Game]:
        query = self.session.query(Game).filter(
            or_(
                and_(Game.home_team_id == team1_id, Game.away_team_id == team2_id),
                and_(Game.home_team_id == team2_id, Game.away_team_id == team1_id)
            )
        )
        if season_id:
            query = query.filter(Game.season_id == season_id)
        return query.order_by(desc(Game.played_at)).all()

    def save_box_score(self, game_id: int, box_score: Dict) -> None:
        game = self.get_by_id(game_id)
        if game:
            game.box_score = box_score
            self.session.flush()

    def save_play_by_play(self, game_id: int, pbp: List) -> None:
        game = self.get_by_id(game_id)
        if game:
            game.play_by_play = pbp
            self.session.flush()

    def delete_season_games(self, season_id: int) -> int:
        """Deleta todos os jogos de uma temporada."""
        result = self.session.execute(delete(Game).where(Game.season_id == season_id))
        return result.rowcount

    def delete_all(self) -> int:
        """Deleta todos os jogos."""
        result = self.session.execute(delete(Game))
        return result.rowcount


class GameLogRepository(BaseRepository):
    """Repositório de logs de jogador por partida."""

    def create(self, **kwargs) -> GameLog:
        log = GameLog(**kwargs)
        self.session.add(log)
        self.session.flush()
        return log

    def get_by_game_and_player(self, game_id: int, player_id: int) -> Optional[GameLog]:
        return self.session.query(GameLog).filter(
            GameLog.game_id == game_id, GameLog.player_id == player_id
        ).first()

    def get_player_game_logs(self, player_id: int, season_id: Optional[int] = None,
                             limit: int = 20) -> List[GameLog]:
        query = self.session.query(GameLog).join(Game).filter(GameLog.player_id == player_id)
        if season_id:
            query = query.filter(Game.season_id == season_id)
        return query.order_by(desc(Game.played_at)).limit(limit).all()

    def get_team_game_logs(self, game_id: int, team_id: int) -> List[GameLog]:
        return self.session.query(GameLog).filter(
            GameLog.game_id == game_id, GameLog.team_id == team_id
        ).all()

    def bulk_create(self, logs_data: List[Dict]) -> List[GameLog]:
        logs = [GameLog(**data) for data in logs_data]
        self.session.bulk_save_objects(logs)
        self.session.flush()
        return logs

    def delete_season_logs(self, season_id: int) -> int:
        """Deleta todos os logs de uma temporada."""
        stmt = delete(GameLog).where(GameLog.game_id.in_(
            self.session.query(Game.id).filter(Game.season_id == season_id)
        ))
        result = self.session.execute(stmt)
        return result.rowcount

    def delete_all(self) -> int:
        """Deleta todos os logs."""
        result = self.session.execute(delete(GameLog))
        return result.rowcount


class SeasonRepository(BaseRepository):
    """Repositório de temporadas."""

    def create(self, **kwargs) -> Season:
        season = Season(**kwargs)
        self.session.add(season)
        self.session.flush()
        return season

    def get_by_id(self, season_id: int) -> Optional[Season]:
        return self.session.query(Season).filter(Season.id == season_id).first()

    def get_current(self) -> Optional[Season]:
        return self.session.query(Season).filter(Season.is_active == True).first()

    def get_latest(self) -> Optional[Season]:
        return self.session.query(Season).order_by(desc(Season.year_start)).first()

    def get_all(self) -> List[Season]:
        return self.session.query(Season).order_by(desc(Season.year_start)).all()

    def set_active(self, season_id: int) -> None:
        # Desativar todas
        self.session.query(Season).update({Season.is_active: False})
        # Ativar a selecionada
        season = self.get_by_id(season_id)
        if season:
            season.is_active = True
            self.session.flush()

    def complete_season(self, season_id: int, champion_id: int, fmvp_id: int) -> Season:
        season = self.get_by_id(season_id)
        if season:
            season.is_completed = True
            season.is_active = False
            season.champion_team_id = champion_id
            season.finals_mvp_id = fmvp_id
            season.current_phase = "offseason"
            self.session.flush()
        return season

    def advance_week(self, season_id: int) -> Season:
        season = self.get_by_id(season_id)
        if season:
            season.current_week += 1
            self.session.flush()
        return season

    def delete_all(self) -> int:
        """Deleta todas as temporadas."""
        result = self.session.execute(delete(Season))
        return result.rowcount


class TeamSeasonStatsRepository(BaseRepository):
    """Repositório de stats de time por temporada."""

    def get_or_create(self, season_id: int, team_id: int) -> TeamSeasonStats:
        stats = self.session.query(TeamSeasonStats).filter(
            TeamSeasonStats.season_id == season_id,
            TeamSeasonStats.team_id == team_id
        ).first()
        if not stats:
            stats = TeamSeasonStats(season_id=season_id, team_id=team_id)
            self.session.add(stats)
            self.session.flush()
        return stats

    def get_standings(self, season_id: int) -> List[TeamSeasonStats]:
        return self.session.query(TeamSeasonStats).options(
            joinedload(TeamSeasonStats.team)
        ).filter(TeamSeasonStats.season_id == season_id).order_by(
            desc(TeamSeasonStats.win_pct)
        ).all()

    def get_conference_standings(self, season_id: int, conference: str) -> List[TeamSeasonStats]:
        return self.session.query(TeamSeasonStats).join(Team).filter(
            TeamSeasonStats.season_id == season_id,
            Team.conference == conference
        ).order_by(desc(TeamSeasonStats.win_pct)).all()

    def update_from_game(self, season_id: int, game: Game) -> None:
        """Atualiza stats baseado no resultado de um jogo."""
        home_stats = self.get_or_create(season_id, game.home_team_id)
        away_stats = self.get_or_create(season_id, game.away_team_id)

        # Atualizar record
        if game.home_score > game.away_score:
            home_stats.wins += 1
            away_stats.losses += 1
            home_stats.home_wins += 1
            away_stats.away_losses += 1
        else:
            home_stats.losses += 1
            away_stats.wins += 1
            home_stats.home_losses += 1
            away_stats.away_wins += 1

        # Médias de pontos (feitos e sofridos)
        for stats, pf, pa in ((home_stats, game.home_score, game.away_score),
                              (away_stats, game.away_score, game.home_score)):
            gp = stats.wins + stats.losses
            stats.points_per_game = ((stats.points_per_game or 0) * (gp - 1) + pf) / gp
            stats.opp_points_per_game = ((stats.opp_points_per_game or 0) * (gp - 1) + pa) / gp
            stats.net_rating = round(stats.points_per_game - stats.opp_points_per_game, 1)
            stats.win_pct = round(stats.wins / gp, 3)

        self.session.flush()

    def delete_season_stats(self, season_id: int) -> int:
        """Deleta todas as stats de uma temporada."""
        result = self.session.execute(delete(TeamSeasonStats).where(TeamSeasonStats.season_id == season_id))
        return result.rowcount

    def delete_all(self) -> int:
        """Deleta todas as stats."""
        result = self.session.execute(delete(TeamSeasonStats))
        return result.rowcount


class PlayerSeasonStatsRepository(BaseRepository):
    """Repositório de stats de jogador por temporada."""

    def get_or_create(self, season_id: int, player_id: int, team_id: int) -> PlayerSeasonStats:
        stats = self.session.query(PlayerSeasonStats).filter(
            PlayerSeasonStats.season_id == season_id,
            PlayerSeasonStats.player_id == player_id
        ).first()
        if not stats:
            stats = PlayerSeasonStats(season_id=season_id, player_id=player_id, team_id=team_id)
            self.session.add(stats)
            self.session.flush()
        return stats

    def get_league_leaders(self, season_id: int, stat: str, limit: int = 10,
                           min_games: int = 20) -> List[PlayerSeasonStats]:
        valid_stats = {
            'points_per_game': PlayerSeasonStats.points_per_game,
            'rebounds_per_game': PlayerSeasonStats.rebounds_per_game,
            'assists_per_game': PlayerSeasonStats.assists_per_game,
            'steals_per_game': PlayerSeasonStats.steals_per_game,
            'blocks_per_game': PlayerSeasonStats.blocks_per_game,
            'fg_pct': PlayerSeasonStats.fg_pct,
            'fg3_pct': PlayerSeasonStats.fg3_pct,
            'ft_pct': PlayerSeasonStats.ft_pct,
            'per': PlayerSeasonStats.per,
            'win_shares': PlayerSeasonStats.win_shares,
        }
        if stat not in valid_stats:
            return []

        return self.session.query(PlayerSeasonStats).options(
            joinedload(PlayerSeasonStats.player)
        ).filter(
            PlayerSeasonStats.season_id == season_id,
            PlayerSeasonStats.games_played >= min_games
        ).order_by(desc(valid_stats[stat])).limit(limit).all()

    def get_player_season(self, season_id: int, player_id: int) -> Optional[PlayerSeasonStats]:
        return self.session.query(PlayerSeasonStats).filter(
            PlayerSeasonStats.season_id == season_id,
            PlayerSeasonStats.player_id == player_id
        ).first()

    def update_from_game_log(self, season_id: int, game_log: GameLog) -> None:
        stats = self.get_or_create(season_id, game_log.player_id, game_log.team_id)

        # Jogos
        stats.games_played += 1
        if game_log.started:
            stats.games_started += 1

        # Minutos
        stats.total_minutes += game_log.minutes
        stats.minutes_per_game = round(stats.total_minutes / stats.games_played, 1)

        # Arremessos
        stats.fgm += game_log.fgm
        stats.fga += game_log.fga
        stats.fg3m += game_log.fg3m
        stats.fg3a += game_log.fg3a
        stats.ftm += game_log.ftm
        stats.fta += game_log.fta

        # Percentuais
        if stats.fga > 0:
            stats.fg_pct = round(stats.fgm / stats.fga * 100, 1)
        if stats.fg3a > 0:
            stats.fg3_pct = round(stats.fg3m / stats.fg3a * 100, 1)
        if stats.fta > 0:
            stats.ft_pct = round(stats.ftm / stats.fta * 100, 1)

        # True shooting
        if stats.fga > 0 or stats.fta > 0:
            ts_attempts = stats.fga + 0.44 * stats.fta
            if ts_attempts > 0:
                stats.ts_pct = round(stats.total_points / (2 * ts_attempts) * 100, 1)

        # eFG%
        if stats.fga > 0:
            stats.efg_pct = round((stats.fgm + 0.5 * stats.fg3m) / stats.fga * 100, 1)

        # Pontos
        stats.total_points += game_log.points
        stats.points_per_game = round(stats.total_points / stats.games_played, 1)

        # Rebotes
        stats.offensive_rebounds += game_log.offensive_rebounds
        stats.defensive_rebounds += game_log.defensive_rebounds
        stats.rebounds_per_game = round(
            (stats.offensive_rebounds + stats.defensive_rebounds) / stats.games_played, 1
        )

        # Outras
        stats.assists += game_log.assists
        stats.assists_per_game = round(stats.assists / stats.games_played, 1)
        stats.steals += game_log.steals
        stats.steals_per_game = round(stats.steals / stats.games_played, 1)
        stats.blocks += game_log.blocks
        stats.blocks_per_game = round(stats.blocks / stats.games_played, 1)
        stats.turnovers += game_log.turnovers
        stats.turnovers_per_game = round(stats.turnovers / stats.games_played, 1)
        stats.personal_fouls += game_log.personal_fouls

        # Usage rate aproximado
        if stats.minutes_per_game > 0:
            stats.usage_rate = round(
                (stats.fga + 0.44 * stats.fta + stats.turnovers) / stats.games_played * 100, 1
            )

        # PER simplificado
        stats.per = round(
            (stats.points_per_game + stats.rebounds_per_game + stats.assists_per_game +
             stats.steals_per_game + stats.blocks_per_game - stats.turnovers_per_game) * 1.2, 1
        )

        # Win shares aproximado
        stats.win_shares = round(stats.per / 15 * stats.games_played / 82 * 0.1, 2)

        self.session.flush()

    def delete_season_stats(self, season_id: int) -> int:
        """Deleta todas as stats de uma temporada."""
        result = self.session.execute(delete(PlayerSeasonStats).where(PlayerSeasonStats.season_id == season_id))
        return result.rowcount

    def delete_all(self) -> int:
        """Deleta todas as stats."""
        result = self.session.execute(delete(PlayerSeasonStats))
        return result.rowcount

    def get_player_career(self, player_id: int) -> List[PlayerSeasonStats]:
        """Retorna todas as stats de carreira do jogador."""
        return self.session.query(PlayerSeasonStats).options(
            joinedload(PlayerSeasonStats.season),
            joinedload(PlayerSeasonStats.team)
        ).filter(PlayerSeasonStats.player_id == player_id).order_by(PlayerSeasonStats.season_id).all()


class DraftRepository(BaseRepository):
    """Repositório de draft."""

    def create_draft_class(self, season_id: int, year: int, prospects: List[Dict]) -> DraftClass:
        draft = DraftClass(
            season_id=season_id,
            year=year,
            prospects=prospects
        )
        self.session.add(draft)
        self.session.flush()
        return draft

    def get_draft_class(self, season_id: int) -> Optional[DraftClass]:
        return self.session.query(DraftClass).filter(DraftClass.season_id == season_id).first()

    def record_pick(self, draft_id: int, pick_number: int, player_id: int, team_id: int) -> None:
        draft = self.session.query(DraftClass).filter(DraftClass.id == draft_id).first()
        if draft:
            drafted = draft.drafted_players or {}
            drafted[str(pick_number)] = {"player_id": player_id, "team_id": team_id}
            draft.drafted_players = drafted
            self.session.flush()

    def complete_draft(self, draft_id: int) -> None:
        draft = self.session.query(DraftClass).filter(DraftClass.id == draft_id).first()
        if draft:
            draft.is_completed = True
            self.session.flush()


class TransactionRepository(BaseRepository):
    """Repositório de transações."""

    def create(self, **kwargs) -> Transaction:
        tx = Transaction(**kwargs)
        self.session.add(tx)
        self.session.flush()
        return tx

    def get_team_transactions(self, team_id: int, season_id: Optional[int] = None) -> List[Transaction]:
        query = self.session.query(Transaction).filter(
            or_(Transaction.team_from_id == team_id, Transaction.team_to_id == team_id)
        )
        if season_id:
            query = query.filter(Transaction.season_id == season_id)
        return query.order_by(desc(Transaction.date)).all()

    def get_recent_transactions(self, limit: int = 20) -> List[Transaction]:
        return self.session.query(Transaction).order_by(desc(Transaction.date)).limit(limit).all()

    def delete_season_transactions(self, season_id: int) -> int:
        """Deleta todas as transações de uma temporada."""
        result = self.session.execute(delete(Transaction).where(Transaction.season_id == season_id))
        return result.rowcount

    def delete_all(self) -> int:
        """Deleta todas as transações."""
        result = self.session.execute(delete(Transaction))
        return result.rowcount


# Factory para criar repositórios
class RepositoryFactory:
    """Factory para criar repositórios com sessão compartilhada."""

    def __init__(self, session: Optional[Session] = None):
        self.session = session
        self._repos = {}

    def _get_repo(self, repo_class):
        if repo_class not in self._repos:
            self._repos[repo_class] = repo_class(self.session)
        return self._repos[repo_class]

    @property
    def teams(self) -> TeamRepository:
        return self._get_repo(TeamRepository)

    @property
    def coaches(self) -> CoachRepository:
        return self._get_repo(CoachRepository)

    @property
    def players(self) -> PlayerRepository:
        return self._get_repo(PlayerRepository)

    @property
    def games(self) -> GameRepository:
        return self._get_repo(GameRepository)

    @property
    def game_logs(self) -> GameLogRepository:
        return self._get_repo(GameLogRepository)

    @property
    def seasons(self) -> SeasonRepository:
        return self._get_repo(SeasonRepository)

    @property
    def team_stats(self) -> TeamSeasonStatsRepository:
        return self._get_repo(TeamSeasonStatsRepository)

    @property
    def player_stats(self) -> PlayerSeasonStatsRepository:
        return self._get_repo(PlayerSeasonStatsRepository)

    @property
    def draft(self) -> DraftRepository:
        return self._get_repo(DraftRepository)

    @property
    def transactions(self) -> TransactionRepository:
        return self._get_repo(TransactionRepository)

    def close(self) -> None:
        for repo in self._repos.values():
            repo.close()