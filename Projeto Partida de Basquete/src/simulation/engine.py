"""Motor principal de simulação - orquestra todos os subsistemas."""

from dataclasses import dataclass, field
from typing import Optional, Dict, List, Callable, Any
from enum import Enum
import json
from datetime import datetime

from .play_by_play import PlayByPlayEngine, GameState
from .momentum import MomentumSystem
from .physics import ShotPhysics, ReboundPhysics
from src.tecnico import Tecnico
from src.jogador import Jogador, Posicao
from src.eventos import GerenciadorEventos, Evento, TipoEvento


class GameMode(Enum):
    """Modos de jogo."""
    EXHIBITION = "exhibition"      # Partida única
    SEASON = "season"              # Temporada regular
    PLAYOFFS = "playoffs"          # Playoffs
    TOURNAMENT = "tournament"      # Torneio
    CAREER = "career"              # Modo carreira (GM)


@dataclass
class GameConfig:
    """Configuração da partida."""
    quarter_length: int = 12  # minutos
    overtime_length: int = 5  # minutos
    shot_clock: int = 24  # segundos
    foul_limit: int = 6  # faltas por jogador
    team_foul_limit: int = 4  # faltas de time por quarto para bonus
    enable_fatigue: bool = True
    enable_injuries: bool = True
    enable_momentum: bool = True
    home_court_advantage: bool = True
    difficulty: str = "normal"  # easy, normal, hard, simulation


@dataclass
class GameResult:
    """Resultado completo da partida."""
    game_id: str
    date: str
    mode: GameMode
    config: GameConfig
    home_team: str
    away_team: str
    home_score: int
    away_score: int
    winner: str
    mvp: str
    mvp_stats: dict
    quarter_scores: List[dict]
    home_stats: dict
    away_stats: dict
    play_by_play: List[str]
    momentum_summary: dict
    injuries: List[dict] = field(default_factory=list)
    ejections: List[dict] = field(default_factory=list)


class SimulationEngine:
    """
    Motor principal que coordena simulação completa de partidas,
    temporadas, playoffs e modo carreira.
    """

    def __init__(self, config: Optional[GameConfig] = None,
                 callbacks: Optional[Dict[str, Callable]] = None):
        self.config = config or GameConfig()
        self.callbacks = callbacks or {}
        self.current_game: Optional[PlayByPlayEngine] = None
        self.game_history: List[GameResult] = []
        self.season_schedule: List[dict] = []
        self.standings: Dict[str, dict] = {}

    def simulate_game(self, home_coach: Tecnico, away_coach: Tecnico,
                      home_court: bool = True) -> GameResult:
        """Simula uma partida única."""
        game_id = f"GAME_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{id(home_coach)}"

        # Configurar callbacks
        game_callbacks = self._merge_callbacks({
            "on_event": self._on_game_event,
            "game_start": self._on_game_start,
            "game_end": lambda r: self._on_game_end(r, game_id, home_coach, away_coach),
            "quarter_start": self._on_quarter_start,
            "quarter_end": self._on_quarter_end,
            "overtime_start": self._on_overtime_start,
            "overtime_end": self._on_overtime_end,
            "tipoff": self._on_tipoff,
        })

        # Criar engine play-by-play
        self.current_game = PlayByPlayEngine(
            home_coach, away_coach, home_court and self.config.home_court_advantage,
            game_callbacks, quarter_length=self.config.quarter_length,
            overtime_length=self.config.overtime_length,
        )

        # Simular
        result = self.current_game.simulate_game()

        # Construir resultado completo
        game_result = GameResult(
            game_id=game_id,
            date=datetime.now().isoformat(),
            mode=GameMode.EXHIBITION,
            config=self.config,
            home_team=home_coach.nome,
            away_team=away_coach.nome,
            home_score=result["home_score"],
            away_score=result["away_score"],
            winner=result["winner"],
            mvp=result["mvp"],
            mvp_stats=self._get_mvp_stats(result["mvp"], home_coach, away_coach),
            quarter_scores=result.get("quarters", []),
            home_stats=result["stats"]["home"],
            away_stats=result["stats"]["away"],
            play_by_play=result["play_by_play"],
            momentum_summary=result["momentum_summary"],
        )

        self.game_history.append(game_result)
        return game_result

    def simulate_season(self, teams: List[Tecnico], schedule: List[dict]) -> dict:
        """Simula temporada regular completa."""
        self.season_schedule = schedule
        self.standings = {t.nome: {"W": 0, "L": 0, "PF": 0, "PA": 0, "streak": ""} for t in teams}

        results = []
        for game_info in schedule:
            home = next(t for t in teams if t.nome == game_info["home"])
            away = next(t for t in teams if t.nome == game_info["away"])

            result = self.simulate_game(home, away, home_court=True)
            result.mode = GameMode.SEASON

            # Atualizar standings
            self._update_standings(result)
            results.append(result)

            if "on_season_game" in self.callbacks:
                self.callbacks["on_season_game"](result, self.standings)

        # Playoffs
        playoff_teams = self._get_playoff_teams(teams)
        playoff_results = self.simulate_playoffs(playoff_teams)

        return {
            "regular_season": results,
            "standings": self.standings,
            "playoffs": playoff_results,
            "champion": playoff_results["champion"] if playoff_results else None,
        }

    def simulate_playoffs(self, teams: List[Tecnico]) -> dict:
        """Simula playoffs (eliminação direta, melhor de 7)."""
        # Seed teams by standings
        teams.sort(key=lambda t: self.standings[t.nome]["W"], reverse=True)

        bracket = self._generate_playoff_bracket(teams)
        results = {"rounds": [], "champion": None}

        for round_name, matchups in bracket.items():
            round_results = []
            winners = []

            for home, away in matchups:
                series_result = self._simulate_series(home, away, best_of=7)
                round_results.append(series_result)
                winners.append(series_result["winner_team"])

            results["rounds"].append({"name": round_name, "series": round_results})
            teams = winners

            if len(teams) == 1:
                results["champion"] = teams[0].nome
                break

        return results

    def _simulate_series(self, home: Tecnico, away: Tecnico, best_of: int = 7) -> dict:
        """Simula uma série de playoffs (melhor de 7)."""
        home_wins = 0
        away_wins = 0
        games = []

        # Formato 2-2-1-1-1
        home_games = [0, 1, 4, 6]  # índices dos jogos em casa

        for game_num in range(best_of):
            is_home_game = game_num in home_games
            result = self.simulate_game(home, away, home_court=is_home_game)
            result.mode = GameMode.PLAYOFFS
            games.append(result)

            if result.winner == home.nome:
                home_wins += 1
            else:
                away_wins += 1

            # Verificar se série acabou
            needed = (best_of // 2) + 1
            if home_wins >= needed or away_wins >= needed:
                break

        winner_team = home if home_wins > away_wins else away
        loser_team = away if home_wins > away_wins else home

        return {
            "home_team": home.nome,
            "away_team": away.nome,
            "home_wins": home_wins,
            "away_wins": away_wins,
            "winner": winner_team.nome,
            "loser": loser_team.nome,
            "games": games,
        }

    def _generate_playoff_bracket(self, teams: List[Tecnico]) -> dict:
        """Gera chaveamento de playoffs."""
        n = len(teams)
        bracket = {}

        # Primeira rodada
        matchups = []
        for i in range(n // 2):
            matchups.append((teams[i], teams[n - 1 - i]))
        bracket["first_round"] = matchups

        # Rodadas subsequentes (serão preenchidas conforme avançam)
        round_names = ["semifinals", "conference_finals", "finals"]
        for rn in round_names:
            bracket[rn] = []

        return bracket

    def _get_playoff_teams(self, teams: List[Tecnico]) -> List[Tecnico]:
        """Retorna times classificados para playoffs (top 8 de cada conferência)."""
        # Simplificado: top 8 geral
        teams.sort(key=lambda t: self.standings[t.nome]["W"], reverse=True)
        return teams[:8]

    def _update_standings(self, result: GameResult) -> None:
        """Atualiza classificação da temporada."""
        home_rec = self.standings[result.home_team]
        away_rec = self.standings[result.away_team]

        if result.winner == result.home_team:
            home_rec["W"] += 1
            away_rec["L"] += 1
            home_rec["streak"] = "W" + (home_rec["streak"].count("W") + 1) * "W" if home_rec["streak"].startswith("W") else "W1"
            away_rec["streak"] = "L" + (away_rec["streak"].count("L") + 1) * "L" if away_rec["streak"].startswith("L") else "L1"
        else:
            away_rec["W"] += 1
            home_rec["L"] += 1
            away_rec["streak"] = "W" + (away_rec["streak"].count("W") + 1) * "W" if away_rec["streak"].startswith("W") else "W1"
            home_rec["streak"] = "L" + (home_rec["streak"].count("L") + 1) * "L" if home_rec["streak"].startswith("L") else "L1"

        home_rec["PF"] += result.home_score
        home_rec["PA"] += result.away_score
        away_rec["PF"] += result.away_score
        away_rec["PA"] += result.home_score

    def _merge_callbacks(self, extra: dict) -> dict:
        merged = self.callbacks.copy()
        merged.update(extra)
        return merged

    def _get_mvp_stats(self, mvp_name: str, home: Tecnico, away: Tecnico) -> dict:
        for j in home.todos_jogadores + away.todos_jogadores:
            if j.nome == mvp_name:
                s = j.stats
                return {
                    "pts": s.pontos, "reb": s.rebotes, "ast": s.assistencias,
                    "stl": s.roubos, "blk": s.tocos, "fg_pct": s.fg_pct,
                    "min": round(s.minutos_jogados, 1)
                }
        return {}

    # Callbacks internos
    def _on_game_event(self, evento: Evento) -> None:
        if "on_event" in self.callbacks:
            self.callbacks["on_event"](evento)

    def _on_game_start(self, data: dict) -> None:
        if "on_game_start" in self.callbacks:
            self.callbacks["on_game_start"](data)

    def _on_game_end(self, result: dict, game_id: str, home: Tecnico, away: Tecnico) -> None:
        if "on_game_end" in self.callbacks:
            self.callbacks["on_game_end"](result)

    def _on_quarter_start(self, data: dict) -> None:
        if "on_quarter_start" in self.callbacks:
            self.callbacks["on_quarter_start"](data)

    def _on_quarter_end(self, data: dict) -> None:
        if "on_quarter_end" in self.callbacks:
            self.callbacks["on_quarter_end"](data)

    def _on_overtime_start(self, data: dict) -> None:
        if "on_overtime_start" in self.callbacks:
            self.callbacks["on_overtime_start"](data)

    def _on_overtime_end(self, data: dict) -> None:
        if "on_overtime_end" in self.callbacks:
            self.callbacks["on_overtime_end"](data)

    def _on_tipoff(self, data: dict) -> None:
        if "on_tipoff" in self.callbacks:
            self.callbacks["on_tipoff"](data)

    def export_game_json(self, result: GameResult, filepath: str) -> None:
        """Exporta resultado para JSON."""
        data = {
            "game_id": result.game_id,
            "date": result.date,
            "mode": result.mode.value,
            "home_team": result.home_team,
            "away_team": result.away_team,
            "home_score": result.home_score,
            "away_score": result.away_score,
            "winner": result.winner,
            "mvp": result.mvp,
            "mvp_stats": result.mvp_stats,
            "quarter_scores": result.quarter_scores,
            "home_stats": result.home_stats,
            "away_stats": result.away_stats,
            "play_by_play": result.play_by_play,
            "momentum_summary": result.momentum_summary,
        }
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def get_game_replay(self, game_id: str) -> Optional[GameResult]:
        """Recupera replay de um jogo pelo ID."""
        for g in self.game_history:
            if g.game_id == game_id:
                return g
        return None