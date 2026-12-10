"""Main TUI Application."""

import os

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Header, Footer, Label, Button, Static, TabbedContent, TabPane
from textual.screen import Screen
from textual.theme import Theme
from textual.css.query import NoMatches

from .screens import (
    MainMenuScreen,
    GameScreen,
    TeamManagementScreen,
    LeagueScreen,
    PlayerDetailScreen,
    GameReplayScreen,
    SettingsScreen,
)
from .widgets import ScoreboardWidget, ShotChartWidget

from src.simulation.engine import SimulationEngine, GameConfig
from src.simulation.play_by_play import PlayByPlayEngine
from src.tecnico import Tecnico
from src.jogador import Armador, Ala, Pivo
from src.storage.database import DatabaseManager
from src.storage.repository import RepositoryFactory


# Tema personalizado
BASKETBALL_THEME = Theme(
    name="basketball",
    primary="#E67E22",      # Laranja basquete
    secondary="#2C3E50",    # Azul escuro
    accent="#F39C12",       # Dourado
    background="#1A1A2E",   # Fundo escuro
    surface="#16213E",      # Cards
    panel="#0F0F23",        # Painéis
    warning="#E74C3C",      # Vermelho
    success="#27AE60",      # Verde
    error="#C0392B",        # Erro
    foreground="#ECF0F1",   # Texto principal
    variables={
        "border": "#34495E",
        "border-focused": "#E67E22",
        "input-background": "#16213E",
        "input-border": "#34495E",
        "datatable-header-background": "#2C3E50",
        "datatable-row-hover": "#1F3A5F",
    }
)


class BasketballTUI(App):
    """Aplicação principal TUI do Basketball Simulator."""

    TITLE = "🏀 Basketball Simulator Pro"
    SUB_TITLE = "Professional Basketball Simulation"

    CSS = """
    Screen {
        background: $background;
    }

    #main-container {
        layout: horizontal;
        height: 1fr;
    }

    #sidebar {
        width: 28;
        background: $surface;
        border-right: solid $border;
        padding: 1;
    }

    #sidebar-title {
        text-align: center;
        text-style: bold;
        color: $primary;
        margin-bottom: 1;
        height: 3;
    }

    .nav-button {
        width: 100%;
        margin: 1 0;
        background: $surface;
        border: solid $border;
    }

    .nav-button:hover {
        background: $primary;
        color: $background;
        border: solid $primary;
    }

    .nav-button:focus {
        border: solid $primary;
    }

    #content-area {
        width: 1fr;
        padding: 1;
    }

    #scoreboard {
        height: 8;
        margin-bottom: 1;
    }

    .stat-card {
        background: $surface;
        border: solid $border;
        padding: 1;
        margin: 0 1 1 0;
        min-width: 25;
    }

    .stat-value {
        text-align: center;
        text-style: bold;
        color: $primary;
    }

    .stat-label {
        text-align: center;
        color: $text-muted;
        text-style: bold;
    }

    .player-row {
        height: 3;
        border-bottom: solid $border;
    }

    .player-row:hover {
        background: $panel;
    }

    .player-name {
        width: 1fr;
        padding: 0 1;
    }

    .player-stats {
        width: 40;
        text-align: right;
        padding: 0 1;
    }

    TabbedContent {
        height: 1fr;
    }

    TabPane {
        padding: 1;
    }

    #play-by-play {
        height: 1fr;
        overflow-y: auto;
    }

    .play-item {
        padding: 0 1;
        border-bottom: solid $border;
        height: 2;
    }

    .play-made { color: $success; }
    .play-missed { color: $warning; }
    .play-turnover { color: $error; }
    .play-defensive { color: $accent; }

    #shot-chart {
        height: 1fr;
        border: solid $border;
    }

    .momentum-bar {
        height: 4;
        margin: 1 0;
    }

    .momentum-fill {
        height: 100%;
    }

    .momentum-home { background: $success; }
    .momentum-away { background: $accent; }

    .dialog {
        background: $surface;
        border: solid $primary;
        padding: 2;
        width: 60;
        height: auto;
    }

    .dialog-title {
        text-align: center;
        text-style: bold;
        color: $primary;
        margin-bottom: 1;
    }

    .form-row {
        height: 3;
        margin: 1 0;
    }

    .form-label {
        width: 20;
        padding: 1 0;
    }

    .form-input {
        width: 1fr;
    }

    DataTable {
        background: $surface;
    }

    DataTable > .datatable--header {
        background: $primary;
        color: $background;
        text-style: bold;
    }

    DataTable > .datatable--cursor {
        background: $primary 40%;
    }

    #footer-bar {
        height: 3;
        background: $surface;
        border-top: solid $border;
        layout: horizontal;
        align: center middle;
    }

    .key-hint {
        color: $text-muted;
        margin: 0 2;
    }

    .key-hint-key {
        color: $primary;
        text-style: bold;
        background: $panel;
        padding: 0 1;
        border: solid $border;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Sair", show=True),
        Binding("escape", "back", "Voltar", show=True),
        Binding("f1", "help", "Ajuda", show=True),
        Binding("ctrl+s", "save", "Salvar", show=False),
        Binding("ctrl+g", "new_game", "Novo Jogo", show=True),
        Binding("ctrl+t", "teams", "Times", show=True),
        Binding("ctrl+l", "league", "Liga", show=True),
        Binding("ctrl+p", "players", "Jogadores", show=True),
        Binding("space", "pause_resume", "Pausar/Continuar", show=True),
        Binding("right", "next_play", "Próxima Jogada", show=False),
        Binding("f5", "simulate_quarter", "Simular Quarto", show=False),
        Binding("f6", "simulate_game", "Simular Jogo", show=False),
    ]

    def __init__(self, db_path: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self.db_path = db_path or os.environ.get("BASKETBALL_TUI_DB", "basketball.db")
        self.engine: SimulationEngine = None
        self.current_game: PlayByPlayEngine = None
        self.db_manager = None
        self.repos: RepositoryFactory = None
        self.home_coach: Tecnico = None
        self.away_coach: Tecnico = None
        self.is_simulating = False
        self.auto_simulate = False
        self.current_screen = "menu"

        # Initialize engine immediately for non-TUI usage
        config = GameConfig(
            quarter_length=12,
            enable_momentum=True,
            enable_fatigue=True,
            enable_injuries=True,
        )
        self.engine = SimulationEngine(config)
        self.engine.callbacks = {
            "on_event": self._on_game_event,
            "game_start": self._on_game_start,
            "game_end": self._on_game_end,
            "quarter_start": self._on_quarter_start,
            "quarter_end": self._on_quarter_end,
            "tipoff": self._on_tipoff,
        }

    def on_mount(self) -> None:
        """Inicialização da aplicação."""
        self.register_theme(BASKETBALL_THEME)
        self.theme = "basketball"

        # Inicializar banco
        from src.storage.seed import seed_database

        self.db_manager = DatabaseManager(self.db_path)
        session = self.db_manager.get_session_sync()
        seed_database(session)  # só popula se o banco estiver vazio
        self.repos = RepositoryFactory(session)

        # Ir para menu principal
        self.push_screen(MainMenuScreen())

    def on_unmount(self) -> None:
        """Limpeza ao sair."""
        if self.db_manager:
            self.db_manager.close()
        if self.repos:
            self.repos.close()

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield Footer()

    # ==================== ACTIONS ====================

    def action_back(self) -> None:
        """Voltar tela anterior."""
        if self.current_screen != "menu":
            self.pop_screen()
            self.current_screen = "menu"

    def action_new_game(self) -> None:
        """Novo jogo rápido."""
        self.push_screen(GameScreen())
        self.current_screen = "game"

    def action_teams(self) -> None:
        """Gerenciar times."""
        self.push_screen(TeamManagementScreen())
        self.current_screen = "teams"

    def action_league(self) -> None:
        """Modo liga/temporada."""
        self.push_screen(LeagueScreen())
        self.current_screen = "league"

    def action_players(self) -> None:
        """Gerenciar jogadores."""
        self.push_screen(PlayerDetailScreen())
        self.current_screen = "players"

    def action_pause_resume(self) -> None:
        """Pausar/continuar simulação."""
        self.is_simulating = not self.is_simulating
        self._update_simulation_status()

    def action_next_play(self) -> None:
        """Simular próxima jogada."""
        if self.current_game and not self.is_simulating:
            self._simulate_single_play()

    def action_simulate_quarter(self) -> None:
        """Simular quarto inteiro."""
        if self.current_game:
            self.auto_simulate = True
            self.is_simulating = True
            self._simulate_quarter()

    def action_simulate_game(self) -> None:
        """Simular jogo completo."""
        if self.current_game:
            self.auto_simulate = True
            self.is_simulating = True
            self._simulate_full_game()

    def action_save(self) -> None:
        """Salvar estado atual."""
        if self.current_game:
            self._save_game()
            self.notify("Jogo salvo!", severity="information")

    def action_help(self) -> None:
        """Mostrar ajuda."""
        self.push_screen("help")

    # ==================== GAME SIMULATION ====================

    def start_new_game(self, home_team_id: int, away_team_id: int, home_court: bool = True) -> None:
        """Inicia novo jogo usando a mesma camada de serviços do desktop."""
        from src.services.game_service import GameService, GameSettings

        self.game_service = GameService(self.repos.session)
        self.live_game = self.game_service.new_game(
            home_team_id, away_team_id, GameSettings(home_court_advantage=home_court))
        self.current_game = self.live_game.engine
        self.current_game.callbacks = self.engine.callbacks
        self.home_coach = self.live_game.home.coach
        self.away_coach = self.live_game.away.coach
        self.live_game.start()

        self._update_game_ui()
        self.notify(f"Jogo iniciado: {self.home_coach.nome} vs {self.away_coach.nome}", severity="information")

    def _simulate_single_play(self) -> None:
        """Simula uma única posse."""
        if not self.current_game or self.current_game.is_finished:
            return
        play = self.live_game.step()
        self._update_game_ui()
        if play:
            self._add_play_to_log(play)

    def _simulate_quarter(self) -> None:
        """Simula quarto completo."""
        if not self.current_game:
            return

        if self.auto_simulate and not self.current_game.is_finished:
            self._simulate_single_play()
            self.set_timer(0.05, self._simulate_quarter)

    def _simulate_full_game(self) -> None:
        """Simula jogo completo em background."""
        if not self.current_game:
            return

        result = self.live_game.simulate_rest()

        # Atualizar UI final
        self._update_game_ui()
        self._show_game_result(result)

        self.auto_simulate = False
        self.is_simulating = False

    def _show_game_result(self, result: dict) -> None:
        """Mostra resultado final."""
        winner = result["winner"]
        home_score = result["home_score"]
        away_score = result["away_score"]
        mvp = result.get("mvp", "N/A")

        self.notify(
            f"🏁 FIM DE JOGO!\n{self.home_coach.nome} {home_score} x {away_score} {self.away_coach.nome}\n"
            f"🏆 Vencedor: {winner}\n🏅 MVP: {mvp}",
            severity="information",
            timeout=10
        )

    def _update_game_ui(self) -> None:
        """Atualiza widgets da UI do jogo."""
        if not self.current_game:
            return

        try:
            scoreboard = self.query_one("#scoreboard", ScoreboardWidget)
            scoreboard.update_score(
                self.home_coach.nome, self.current_game.state.home_score,
                self.away_coach.nome, self.current_game.state.away_score,
                self.current_game.state.quarter,
                self.current_game.state.time_remaining,
                self.current_game.state.home_possession
            )
        except NoMatches:
            pass

        try:
            pbp = self.query_one("#play-by-play", Static)
            # Atualizar play-by-play será feito via _add_play_to_log
        except NoMatches:
            pass

    def _add_play_to_log(self, play: dict) -> None:
        """Adiciona jogada ao log visual."""
        try:
            pbp_log = self.query_one("#play-by-play-log", Static)
            if play.get("points"):
                color = "green"
            elif play.get("turnover"):
                color = "red"
            elif play.get("injury"):
                color = "magenta"
            elif play.get("shot_type") and not play.get("made"):
                color = "yellow"
            else:
                color = "cyan"
            line = f"[{color}]Q{play['quarter']} {play['clock']}  {play['description']}[/]"
            self._pbp_lines = ([line] + getattr(self, "_pbp_lines", []))[:50]
            pbp_log.update("\n".join(self._pbp_lines))
        except NoMatches:
            pass

    def _update_simulation_status(self) -> None:
        """Atualiza indicador de simulação."""
        status = "🟢 SIMULANDO" if self.is_simulating else "🔴 PAUSADO"
        try:
            status_widget = self.query_one("#sim-status", Label)
            status_widget.update(status)
        except NoMatches:
            pass

    def _save_game(self) -> None:
        """Salva o jogo terminado no banco (mesmo formato do desktop e da web)."""
        if not self.current_game or not getattr(self, "live_game", None):
            return
        if not self.live_game.finished:
            self.notify("Termine o jogo antes de salvar.", severity="warning")
            return
        if getattr(self, "_saved_game", None) is self.live_game:
            return
        self.game_service.save(self.live_game)
        self._saved_game = self.live_game

    # ==================== ENGINE CALLBACKS ====================

    def _on_game_event(self, evento) -> None:
        """Callback para eventos do jogo."""
        pass

    def _ui(self, fn) -> None:
        """Executa na thread da UI (o motor pode rodar na thread principal ou num worker)."""
        try:
            self.call_from_thread(fn)
        except RuntimeError:
            fn()

    def _on_game_start(self, data: dict) -> None:
        self._ui(self._update_game_ui)

    def _on_game_end(self, result: dict) -> None:
        self._ui(lambda: self._show_game_result(result))

    def _on_quarter_start(self, data: dict) -> None:
        q = data.get("quarter", 1)
        self._ui(lambda: self.notify(f"🏀 Iniciando Q{q}!", severity="information"))

    def _on_quarter_end(self, data: dict) -> None:
        self._ui(self._update_game_ui)

    def _on_tipoff(self, data: dict) -> None:
        winner = data.get("winner")
        self._ui(lambda: self.notify(f"🏀 Salto inicial: {winner} ganhou a posse!", severity="information"))


def run_tui():
    """Entry point para executar TUI."""
    app = BasketballTUI()
    app.run()


if __name__ == "__main__":
    run_tui()