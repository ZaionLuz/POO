"""Main TUI Application."""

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
from src.storage.database import get_db_manager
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
        font-size: 24;
        color: $primary;
    }

    .stat-label {
        text-align: center;
        color: $text-muted;
        text-style: uppercase;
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

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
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
        self.db_manager = get_db_manager("basketball.db")
        self.repos = RepositoryFactory(self.db_manager.get_session_sync())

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

    def start_new_game(self, home: Tecnico, away: Tecnico, home_court: bool = True) -> None:
        """Inicia novo jogo."""
        self.home_coach = home
        self.away_coach = away

        # Reset coaches
        home.zerar_stats_jogo()
        away.zerar_stats_jogo()

        # Iniciar simulação
        self.current_game = PlayByPlayEngine(
            home, away, home_court,
            callbacks=self.engine.callbacks
        )

        # Atualizar UI
        self._update_game_ui()
        self.notify(f"Jogo iniciado: {home.nome} vs {away.nome}", severity="information")

    def _simulate_single_play(self) -> None:
        """Simula uma única posse."""
        if not self.current_game or self.current_game.state.time_remaining <= 0:
            return

        # Escolher jogada
        from src.simulation.play_by_play import PlayType
        play_type = self.current_game._choose_play_type()
        result = self.current_game._simulate_possession(play_type)

        # Atualizar UI
        self._update_game_ui()
        self._add_play_to_log(result)

        # Verificar fim de quarto/jogo
        if self.current_game.state.time_remaining <= 0:
            self._handle_quarter_end()

    def _simulate_quarter(self) -> None:
        """Simula quarto completo."""
        if not self.current_game:
            return

        quarter = self.current_game.state.quarter
        while (self.current_game.state.time_remaining > 0 and
               self.current_game.state.quarter == quarter and
               self.auto_simulate):
            self._simulate_single_play()
            # Pequeno delay para UI não travar
            self.call_later(0.01, self._simulate_quarter)
            return

        if self.current_game.state.time_remaining <= 0:
            self._handle_quarter_end()

    def _simulate_full_game(self) -> None:
        """Simula jogo completo em background."""
        if not self.current_game:
            return

        # Simular tudo de uma vez
        result = self.current_game.simulate_game()

        # Atualizar UI final
        self._update_game_ui()
        self._show_game_result(result)

        self.auto_simulate = False
        self.is_simulating = False

    def _handle_quarter_end(self) -> None:
        """Processa fim de quarto."""
        quarter = self.current_game.state.quarter

        if quarter < 4:
            # Próximo quarto
            self.notify(f"Fim do Q{quarter}! Iniciando Q{quarter+1}...", severity="information")
            # A simulação continua automaticamente
        elif self.current_game.state.home_score == self.current_game.state.away_score:
            # Prorrogação
            self.notify("Empate! Prorrogação!", severity="warning")
        else:
            # Fim de jogo
            result = {
                "home_score": self.current_game.state.home_score,
                "away_score": self.current_game.state.away_score,
                "winner": self.home_coach.nome if self.current_game.state.home_score > self.current_game.state.away_score else self.away_coach.nome,
                "stats": self.current_game._get_final_stats(),
                "play_by_play": self.current_game._get_play_by_play_summary(),
                "momentum_summary": self.current_game.momentum.get_momentum_summary(),
            }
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

    def _add_play_to_log(self, result) -> None:
        """Adiciona jogada ao log visual."""
        try:
            pbp_log = self.query_one("#play-by-play-log", Static)
            play_text = result.description

            # Colorir baseado no resultado
            if result.points_scored > 0:
                style = "play-made"
            elif result.turnover_type:
                style = "play-turnover"
            elif result.shot_outcome and not result.shot_outcome.made:
                style = "play-missed"
            else:
                style = "play-defensive"

            current = pbp_log.renderable.plain if pbp_log.renderable else ""
            new_text = f"[{style}]{play_text}[/]\n{current}"
            # Manter apenas últimas 50 linhas
            lines = new_text.split('\n')[:50]
            pbp_log.update('\n'.join(lines))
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
        """Salva jogo no banco."""
        if not self.current_game or not self.repos:
            return

        # Criar registro de jogo
        from src.storage.models import Game, GameModeEnum
        from datetime import datetime

        game = Game(
            game_id=f"GAME_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            home_team_id=1,  # TODO: mapear coach para team
            away_team_id=2,
            home_score=self.current_game.state.home_score,
            away_score=self.current_game.state.away_score,
            mode=GameModeEnum.EXHIBITION,
            quarter_length=12,
            play_by_play=self.current_game._get_play_by_play_summary(),
            momentum_data=self.current_game.momentum.get_momentum_summary(),
            box_score=self.current_game._get_final_stats(),
            played_at=datetime.now(),
        )
        self.repos.games.create(
            game_id=game.game_id,
            home_team_id=game.home_team_id,
            away_team_id=game.away_team_id,
            home_score=game.home_score,
            away_score=game.away_score,
            mode=game.mode,
            quarter_length=game.quarter_length,
            play_by_play=game.play_by_play,
            momentum_data=game.momentum_data,
            box_score=game.box_score,
        )

    # ==================== ENGINE CALLBACKS ====================

    def _on_game_event(self, evento) -> None:
        """Callback para eventos do jogo."""
        pass

    def _on_game_start(self, data: dict) -> None:
        self.call_from_thread(self._update_game_ui)

    def _on_game_end(self, result: dict) -> None:
        self.call_from_thread(lambda: self._show_game_result(result))

    def _on_quarter_start(self, data: dict) -> None:
        q = data.get("quarter", 1)
        self.call_from_thread(lambda: self.notify(f"🏀 Iniciando Q{q}!", severity="information"))

    def _on_quarter_end(self, data: dict) -> None:
        self.call_from_thread(self._update_game_ui)

    def _on_tipoff(self, data: dict) -> None:
        winner = data.get("winner")
        self.call_from_thread(lambda: self.notify(f"🏀 Salto inicial: {winner} ganhou a posse!", severity="information"))


def run_tui():
    """Entry point para executar TUI."""
    app = BasketballTUI()
    app.run()


if __name__ == "__main__":
    run_tui()