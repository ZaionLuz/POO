"""TUI Screens."""

from textual.screen import Screen
from textual.app import ComposeResult
from textual.containers import Container, Horizontal, Vertical, Center
from textual.widgets import (
    Header, Footer, Button, Label, Static, DataTable,
    Input, Select, Checkbox, TabbedContent, TabPane,
    RichLog, ProgressBar
)
from textual.binding import Binding
from textual.reactive import reactive
from rich.text import Text
from rich.table import Table
from rich.panel import Panel
from typing import List, Dict, Optional

from .widgets import (
    ScoreboardWidget, ShotChartWidget, PlayerStatsWidget,
    TeamRosterWidget, PlayByPlayWidget, MomentumWidget,
    BoxScoreWidget, LeagueStandingsWidget
)
from src.tecnico import Tecnico
from src.jogador import Armador, Ala, Pivo
from src.simulation.engine import SimulationEngine, GameConfig
from src.storage.repository import RepositoryFactory


class MainMenuScreen(Screen):
    """Tela principal do menu."""

    BINDINGS = [
        Binding("1", "new_game", "Novo Jogo"),
        Binding("2", "teams", "Gerenciar Times"),
        Binding("3", "league", "Modo Liga"),
        Binding("4", "players", "Jogadores"),
        Binding("5", "settings", "Configurações"),
        Binding("q", "quit", "Sair"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Center(
                Vertical(
                    Label("🏀 BASKETBALL SIMULATOR PRO", id="title", classes="title"),
                    Label("Simulação Profissional de Basquete", id="subtitle", classes="subtitle"),
                    Static("", classes="spacer"),
                    Button("🎮  Novo Jogo Rápido", id="btn-new-game", variant="primary", classes="menu-btn"),
                    Button("🏀  Gerenciar Times", id="btn-teams", variant="default", classes="menu-btn"),
                    Button("🏆  Modo Liga/Temporada", id="btn-league", variant="default", classes="menu-btn"),
                    Button("👥  Jogadores & Elencos", id="btn-players", variant="default", classes="menu-btn"),
                    Button("⚙️  Configurações", id="btn-settings", variant="default", classes="menu-btn"),
                    Button("🚪  Sair", id="btn-quit", variant="error", classes="menu-btn"),
                    classes="menu-container"
                )
            ),
            classes="main-menu-screen"
        )
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        actions = {
            "btn-new-game": "new_game",
            "btn-teams": "teams",
            "btn-league": "league",
            "btn-players": "players",
            "btn-settings": "settings",
            "btn-quit": "quit",
        }
        action = actions.get(event.button.id)
        if action:
            self.app.action_back()  # Close any open screen
            getattr(self.app, f"action_{action}")()

    def action_new_game(self) -> None:
        self.app.push_screen(QuickGameSetupScreen())

    def action_teams(self) -> None:
        self.app.push_screen(TeamManagementScreen())

    def action_league(self) -> None:
        self.app.push_screen(LeagueScreen())

    def action_players(self) -> None:
        self.app.push_screen(PlayerDetailScreen())

    def action_settings(self) -> None:
        self.app.push_screen(SettingsScreen())

    def action_quit(self) -> None:
        self.app.exit()


class QuickGameSetupScreen(Screen):
    """Tela de configuração de jogo rápido."""

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Vertical(
                Label("🎮 Configurar Jogo Rápido", classes="screen-title"),
                Static("", classes="spacer"),

                Label("Time da Casa:", classes="form-label"),
                Horizontal(
                    Select([], id="home-team-select", classes="form-input"),
                    Button("Criar Time", id="btn-create-home", variant="primary", classes="form-btn"),
                    classes="form-row"
                ),

                Label("Time Visitante:", classes="form-label"),
                Horizontal(
                    Select([], id="away-team-select", classes="form-input"),
                    Button("Criar Time", id="btn-create-away", variant="primary", classes="form-btn"),
                    classes="form-row"
                ),

                Checkbox("Vantagem de quadra para time da casa", id="home-court", value=True),

                Static("", classes="spacer"),
                Horizontal(
                    Button("✅ Iniciar Jogo", id="btn-start", variant="success", classes="action-btn"),
                    Button("⬅️ Voltar", id="btn-back", variant="default", classes="action-btn"),
                    classes="button-row"
                ),
                classes="setup-container"
            ),
            classes="setup-screen"
        )
        yield Footer()

    def on_mount(self) -> None:
        self._load_teams()

    def _load_teams(self) -> None:
        """Carrega times do banco."""
        try:
            repos = self.app.repos
            teams = repos.teams.get_all()

            home_select = self.query_one("#home-team-select", Select)
            away_select = self.query_one("#away-team-select", Select)

            options = [(f"{t.abbreviation} - {t.name}", t.id) for t in teams]
            home_select.set_options(options)
            away_select.set_options(options)

            if len(teams) >= 2:
                home_select.value = teams[0].id
                away_select.value = teams[1].id
        except Exception:
            pass

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-start":
            self._start_game()
        elif event.button.id == "btn-back":
            self.app.pop_screen()

    def _start_game(self) -> None:
        """Inicia o jogo com times selecionados."""
        try:
            home_id = self.query_one("#home-team-select", Select).value
            away_id = self.query_one("#away-team-select", Select).value
            home_court = self.query_one("#home-court", Checkbox).value

            if home_id == away_id:
                self.notify("Selecione times diferentes!", severity="error")
                return

            # Carregar times completos
            repos = self.app.repos
            home_team = repos.teams.get_by_id(home_id)
            away_team = repos.teams.get_by_id(away_id)

            if not home_team or not away_team:
                self.notify("Erro ao carregar times!", severity="error")
                return

            # Criar coaches com jogadores
            home_coach = self._create_coach_from_team(home_team, repos)
            away_coach = self._create_coach_from_team(away_team, repos)

            # Iniciar jogo
            self.app.start_new_game(home_coach, away_coach, home_court)

            # Ir para tela de jogo
            self.app.push_screen(GameScreen())
            self.app.pop_screen()  # Remove setup screen

        except Exception as e:
            self.notify(f"Erro: {e}", severity="error")

    def _create_coach_from_team(self, team, repos) -> Tecnico:
        """Cria objeto Tecnico a partir do time do banco."""
        coach_db = repos.coaches.get_by_team(team.id)
        coach = Tecnico(coach_db.name if coach_db else f"{team.name} Coach")

        players = repos.players.get_by_team(team.id)
        for p in players:
            if p.position.value == "PG":
                jogador = Armador(p.full_name, p.jersey_number)
            elif p.position.value in ("SG", "SF"):
                jogador = Ala(p.full_name, p.jersey_number)
            else:
                jogador = Pivo(p.full_name, p.jersey_number)

            # Definir atributos do banco
            self._apply_player_attributes(jogador, p)
            coach.adicionar_jogador(jogador)

        return coach

    def _apply_player_attributes(self, jogador, p_db) -> None:
        """Aplica atributos do banco ao jogador."""
        # Mapear atributos do banco para habilidades
        attr_map = {
            'shooting_2': 'arremesso_2',
            'shooting_3': 'arremesso_3',
            'layup': 'layup',
            'passing': 'passe',
            'ball_handling': 'manejo',
            'perimeter_defense': 'perimetro',
            'interior_defense': 'interior',
            'steal': 'roubo',
            'block': 'toco',
            'speed': 'velocidade',
            'strength': 'forca',
            'stamina': 'resistencia',
            'vertical': 'salto',
            'basketball_iq': 'iq',
            'leadership': 'lideranca',
            'composure': 'compostura',
        }

        from src.atributos import Atributo
        for db_attr, skill_attr in attr_map.items():
            value = getattr(p_db, db_attr, 50)
            try:
                attr_enum = Atributo(skill_attr)
                jogador._habilidades.set(attr_enum, value)
            except ValueError:
                pass


class GameScreen(Screen):
    """Tela principal do jogo em andamento."""

    BINDINGS = [
        Binding("space", "pause_resume", "Pausar/Continuar"),
        Binding("right", "next_play", "Próxima Jogada"),
        Binding("f5", "simulate_quarter", "Simular Quarto"),
        Binding("f6", "simulate_game", "Simular Jogo"),
        Binding("ctrl+s", "save", "Salvar"),
        Binding("escape", "back", "Voltar ao Menu"),
        Binding("1", "view_boxscore", "Box Score"),
        Binding("2", "view_shotchart", "Shot Chart"),
        Binding("3", "view_momentum", "Momentum"),
        Binding("4", "view_pbp", "Play-by-Play"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Horizontal(
                # Sidebar esquerda - Info do jogo
                Vertical(
                    ScoreboardWidget(id="scoreboard"),
                    Static("", id="game-info", classes="info-panel"),
                    MomentumWidget(id="momentum"),
                    classes="left-sidebar"
                ),
                # Área central - Play by play / Shot chart
                Vertical(
                    TabbedContent(
                        TabPane("📋 Play-by-Play", PlayByPlayWidget(id="play-by-play")),
                        TabPane("📍 Shot Chart", ShotChartWidget(id="shot-chart")),
                        TabPane("📊 Box Score", BoxScoreWidget(id="box-score")),
                        id="main-tabs"
                    ),
                    classes="center-area"
                ),
                # Sidebar direita - Stats do jogador selecionado
                Vertical(
                    Label("👤 Jogador Selecionado", classes="section-title"),
                    PlayerStatsWidget(id="player-stats"),
                    Label("📈 Estatísticas Avançadas", classes="section-title"),
                    Static(id="advanced-stats", classes="stats-panel"),
                    classes="right-sidebar"
                ),
                classes="game-layout"
            ),
            classes="game-screen"
        )
        yield Footer()

    def on_mount(self) -> None:
        self._update_game_info()

    def _update_game_info(self) -> None:
        """Atualiza painel de informações do jogo."""
        if not self.app.current_game:
            return

        game = self.app.current_game
        state = game.state

        info = f"""
[bold]Status:[/bold] {'🔴 AO VIVO' if self.app.is_simulating else '⏸️ PAUSADO'}
[bold]Posse:[/bold] {'🏀 Casa' if state.home_possession else '🏀 Fora'}
[bold]Shot Clock:[/bold] {state.shot_clock:.1f}s
[bold]Faltas Time:[/bold] Casa {state.home_team_fouls} x {state.away_team_fouls} Fora
[bold]Timeouts:[/bold] Casa {state.home_timeouts} x {state.away_timeouts} Fora
[bold]Posse de Bola:[/bold] Casa {state.home_possessions} x {state.away_possessions} Fora
        """
        try:
            self.query_one("#game-info", Static).update(info.strip())
        except:
            pass

    def on_tabbed_content_tab_activated(self, event) -> None:
        """Atualiza widgets quando aba muda."""
        tab = event.tab.id
        if tab == "tab-box-score" and self.app.current_game:
            box = self.query_one("#box-score", BoxScoreWidget)
            box.box_score = self.app.current_game._get_final_stats()
        elif tab == "tab-shot-chart" and self.app.current_game:
            self._update_shot_chart()

    def _update_shot_chart(self) -> None:
        """Atualiza shot chart com dados do jogo."""
        if not self.app.current_game:
            return

        # Coletar arremessos do play-by-play
        shots = []
        for evento in self.app.current_game.event_log.eventos:
            if evento.tipo.value in ('ponto_2', 'ponto_3', 'erro_arremesso'):
                # Extrair coordenadas (simplificado)
                shots.append({
                    'x': 0,  # TODO: extrair coordenadas reais
                    'y': 0,
                    'made': evento.pontos > 0
                })

        chart = self.query_one("#shot-chart", ShotChartWidget)
        chart.update_shots(shots)

    def action_pause_resume(self) -> None:
        self.app.action_pause_resume()
        self._update_game_info()

    def action_next_play(self) -> None:
        self.app.action_next_play()
        self._update_game_info()

    def action_simulate_quarter(self) -> None:
        self.app.action_simulate_quarter()

    def action_simulate_game(self) -> None:
        self.app.action_simulate_game()

    def action_save(self) -> None:
        self.app.action_save()

    def action_back(self) -> None:
        self.app.pop_screen()

    def action_view_boxscore(self) -> None:
        self.query_one("#main-tabs", TabbedContent).active = "tab-box-score"

    def action_view_shotchart(self) -> None:
        self.query_one("#main-tabs", TabbedContent).active = "tab-shot-chart"

    def action_view_momentum(self) -> None:
        pass

    def action_view_pbp(self) -> None:
        self.query_one("#main-tabs", TabbedContent).active = "tab-play-by-play"


class TeamManagementScreen(Screen):
    """Tela de gerenciamento de times."""

    BINDINGS = [
        Binding("n", "new_team", "Novo Time"),
        Binding("e", "edit_team", "Editar"),
        Binding("d", "delete_team", "Excluir"),
        Binding("r", "view_roster", "Ver Elenco"),
        Binding("escape", "back", "Voltar"),
    ]

    selected_team_id: reactive[Optional[int]] = reactive(None)

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Horizontal(
                # Lista de times
                Vertical(
                    Label("🏀 Times", classes="section-title"),
                    DataTable(id="teams-table"),
                    Horizontal(
                        Button("➕ Novo Time", id="btn-new-team", variant="success"),
                        Button("✏️ Editar", id="btn-edit-team", variant="primary"),
                        Button("🗑️ Excluir", id="btn-delete-team", variant="error"),
                        Button("👥 Elenco", id="btn-roster", variant="default"),
                        classes="button-bar"
                    ),
                    classes="teams-list"
                ),
                # Detalhes do time / Elenco
                Vertical(
                    Label("📋 Detalhes do Time", classes="section-title"),
                    TeamRosterWidget(id="roster-widget"),
                    classes="team-details"
                ),
                classes="teams-layout"
            ),
            classes="teams-screen"
        )
        yield Footer()

    def on_mount(self) -> None:
        self._load_teams()

    def _load_teams(self) -> None:
        try:
            repos = self.app.repos
            teams = repos.teams.get_all()

            table = self.query_one("#teams-table", DataTable)
            table.clear(columns=True)
            table.add_columns("ID", "Sigla", "Time", "Cidade", "Conferência", "V-D", "%", "Arena")
            table.cursor_type = "row"
            table.zebra_stripes = True

            for t in teams:
                # Buscar record da temporada atual
                season = repos.seasons.get_current()
                record = "0-0"
                pct = ".000"
                if season:
                    stats = repos.team_stats.get_or_create(season.id, t.id)
                    record = f"{stats.wins}-{stats.losses}"
                    pct = f".{int(stats.win_pct*1000):03d}"

                table.add_row(
                    str(t.id),
                    t.abbreviation,
                    t.name,
                    t.city,
                    t.conference or "—",
                    record,
                    pct,
                    t.arena or "—",
                    key=str(t.id)
                )
        except Exception as e:
            self.notify(f"Erro ao carregar times: {e}", severity="error")

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        self.selected_team_id = int(event.row_key.value)
        self._load_roster()

    def _load_roster(self) -> None:
        if not self.selected_team_id:
            return

        try:
            repos = self.app.repos
            team = repos.teams.get_by_id(self.selected_team_id)
            players = repos.players.get_by_team(self.selected_team_id)

            team_dict = {
                'name': team.name,
                'abbreviation': team.abbreviation,
                'wins': 0,
                'losses': 0,
            }

            players_list = []
            for p in players:
                players_list.append({
                    'name': p.full_name,
                    'number': p.jersey_number,
                    'position': p.position.value,
                    'age': p.age,
                    'overall': p.overall,
                    'salary': p.annual_salary,
                    'is_starter': True,  # TODO: determinar titulares
                    'injured': p.is_injured,
                })

            roster_widget = self.query_one("#roster-widget", TeamRosterWidget)
            roster_widget.update_roster(team_dict, players_list)

        except Exception as e:
            self.notify(f"Erro ao carregar elenco: {e}", severity="error")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-new-team":
            self.app.push_screen(CreateTeamScreen())
        elif event.button.id == "btn-edit-team":
            if self.selected_team_id:
                self.app.push_screen(EditTeamScreen(self.selected_team_id))
            else:
                self.notify("Selecione um time primeiro!", severity="warning")
        elif event.button.id == "btn-delete-team":
            if self.selected_team_id:
                self._confirm_delete()
            else:
                self.notify("Selecione um time primeiro!", severity="warning")
        elif event.button.id == "btn-roster":
            self._load_roster()

    def _confirm_delete(self) -> None:
        """Confirma exclusão do time."""
        # TODO: Implementar dialog de confirmação
        pass

    def action_new_team(self) -> None:
        self.app.push_screen(CreateTeamScreen())

    def action_back(self) -> None:
        self.app.pop_screen()


class CreateTeamScreen(Screen):
    """Tela de criação de novo time."""

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Vertical(
                Label("➕ Criar Novo Time", classes="screen-title"),

                Horizontal(
                    Label("Sigla (3 letras):", classes="form-label"),
                    Input(placeholder="EX: LAL", id="input-abbr", max_length=3, classes="form-input"),
                    classes="form-row"
                ),
                Horizontal(
                    Label("Nome:", classes="form-label"),
                    Input(placeholder="Los Angeles Lakers", id="input-name", classes="form-input"),
                    classes="form-row"
                ),
                Horizontal(
                    Label("Cidade:", classes="form-label"),
                    Input(placeholder="Los Angeles", id="input-city", classes="form-input"),
                    classes="form-row"
                ),
                Horizontal(
                    Label("Conferência:", classes="form-label"),
                    Select([("Leste", "East"), ("Oeste", "West")], id="input-conf", classes="form-input"),
                    classes="form-row"
                ),
                Horizontal(
                    Label("Divisão:", classes="form-label"),
                    Input(placeholder="Atlantic", id="input-div", classes="form-input"),
                    classes="form-row"
                ),
                Horizontal(
                    Label("Arena:", classes="form-label"),
                    Input(placeholder="Crypto.com Arena", id="input-arena", classes="form-input"),
                    classes="form-row"
                ),
                Horizontal(
                    Label("Cor Primária:", classes="form-label"),
                    Input(placeholder="#552583", id="input-color1", classes="form-input"),
                    classes="form-row"
                ),
                Horizontal(
                    Label("Cor Secundária:", classes="form-label"),
                    Input(placeholder="#FDB927", id="input-color2", classes="form-input"),
                    classes="form-row"
                ),

                Static("", classes="spacer"),
                Horizontal(
                    Button("✅ Criar Time", id="btn-create", variant="success", classes="action-btn"),
                    Button("❌ Cancelar", id="btn-cancel", variant="default", classes="action-btn"),
                    classes="button-row"
                ),
                classes="create-team-container"
            ),
            classes="create-team-screen"
        )
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-create":
            self._create_team()
        elif event.button.id == "btn-cancel":
            self.app.pop_screen()

    def _create_team(self) -> None:
        try:
            abbr = self.query_one("#input-abbr", Input).value.upper()
            name = self.query_one("#input-name", Input).value
            city = self.query_one("#input-city", Input).value
            conf = self.query_one("#input-conf", Select).value
            div = self.query_one("#input-div", Input).value
            arena = self.query_one("#input-arena", Input).value
            color1 = self.query_one("#input-color1", Input).value or "#000000"
            color2 = self.query_one("#input-color2", Input).value or "#FFFFFF"

            if not all([abbr, name, city]):
                self.notify("Preencha campos obrigatórios!", severity="error")
                return

            if len(abbr) != 3:
                self.notify("Sigla deve ter 3 letras!", severity="error")
                return

            repos = self.app.repos
            team = repos.teams.create(
                abbreviation=abbr,
                name=name,
                city=city,
                conference=conf,
                division=div,
                arena=arena,
                primary_color=color1,
                secondary_color=color2,
            )

            self.notify(f"Time {name} criado com sucesso!", severity="information")
            self.app.pop_screen()

        except Exception as e:
            self.notify(f"Erro: {e}", severity="error")


class EditTeamScreen(Screen):
    """Tela de edição de time."""

    def __init__(self, team_id: int):
        super().__init__()
        self.team_id = team_id

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Vertical(
                Label("✏️ Editar Time", classes="screen-title"),
                # Similar ao CreateTeamScreen mas preenchido
                Static("Em implementação...", classes="placeholder"),
                Horizontal(
                    Button("⬅️ Voltar", id="btn-back", variant="default"),
                    classes="button-row"
                ),
            ),
            classes="edit-team-screen"
        )
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-back":
            self.app.pop_screen()


class LeagueScreen(Screen):
    """Tela de modo liga/temporada."""

    BINDINGS = [
        Binding("s", "simulate_week", "Simular Semana"),
        Binding("p", "playoffs", "Iniciar Playoffs"),
        Binding("d", "draft", "Draft"),
        Binding("t", "transactions", "Transações"),
        Binding("a", "awards", "Prêmios"),
        Binding("escape", "back", "Voltar"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Horizontal(
                Vertical(
                    Label("🏆 Modo Liga", classes="section-title"),
                    LeagueStandingsWidget(id="standings"),
                    classes="standings-area"
                ),
                Vertical(
                    Label("📅 Calendário & Ações", classes="section-title"),
                    DataTable(id="schedule-table"),
                    Horizontal(
                        Button("▶️ Simular Semana", id="btn-sim-week", variant="success"),
                        Button("🏁 Simular até Playoffs", id="btn-sim-season", variant="primary"),
                        Button("🏆 Iniciar Playoffs", id="btn-playoffs", variant="warning"),
                        Button("📋 Draft", id="btn-draft", variant="default"),
                        classes="button-bar"
                    ),
                    Static("", id="league-info", classes="info-panel"),
                    classes="schedule-area"
                ),
                classes="league-layout"
            ),
            classes="league-screen"
        )
        yield Footer()

    def on_mount(self) -> None:
        self._load_league_data()

    def _load_league_data(self) -> None:
        try:
            repos = self.app.repos
            season = repos.seasons.get_current()

            if not season:
                self.query_one("#league-info", Static).update(
                    "[yellow]Nenhuma temporada ativa. Crie uma nova temporada nas configurações.[/yellow]"
                )
                return

            # Carregar classificação
            standings_data = repos.teams.get_standings(season.id)
            standings_widget = self.query_one("#standings", LeagueStandingsWidget)
            standings_widget.standings = standings_data

            # Carregar próximos jogos
            self._load_schedule(season.id)

            # Info da liga
            info = f"""
[bold]Temporada:[/bold] {season.name}
[bold]Semana:[/bold] {season.current_week} / {season.games_per_team // 2}
[bold]Fase:[/bold] {season.current_phase}
[bold]Salary Cap:[/bold] ${season.salary_cap/1e6:.0f}M
            """
            self.query_one("#league-info", Static).update(info.strip())

        except Exception as e:
            self.notify(f"Erro: {e}", severity="error")

    def _load_schedule(self, season_id: int) -> None:
        try:
            repos = self.app.repos
            season = repos.seasons.get_by_id(season_id)
            if not season:
                return

            games = repos.games.get_season_games(season_id, season.current_week)

            table = self.query_one("#schedule-table", DataTable)
            table.clear(columns=True)
            table.add_columns("Dia", "Visitante", "@", "Casa", "Horário", "Status", "Placar")
            table.zebra_stripes = True

            for g in games[:20]:  # Próximos 20 jogos
                home = repos.teams.get_by_id(g.home_team_id)
                away = repos.teams.get_by_id(g.away_team_id)

                status = "Finalizado" if g.home_score > 0 or g.away_score > 0 else "Agendado"
                score = f"{g.away_score}-{g.home_score}" if status == "Finalizado" else "—"

                table.add_row(
                    f"Semana {g.week}",
                    away.abbreviation if away else "?",
                    "@",
                    home.abbreviation if home else "?",
                    "19:00",
                    status,
                    score
                )
        except Exception:
            pass

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-sim-week":
            self._simulate_week()
        elif event.button.id == "btn-sim-season":
            self._simulate_full_season()
        elif event.button.id == "btn-playoffs":
            self._start_playoffs()
        elif event.button.id == "btn-draft":
            self.app.push_screen(DraftScreen())

    def _simulate_week(self) -> None:
        self.notify("Simulando semana...", severity="information")
        # TODO: Implementar simulação de semana

    def _simulate_full_season(self) -> None:
        self.notify("Simulando temporada completa...", severity="information")
        # TODO: Implementar

    def _start_playoffs(self) -> None:
        self.notify("Iniciando playoffs...", severity="information")
        # TODO: Implementar

    def action_back(self) -> None:
        self.app.pop_screen()


class DraftScreen(Screen):
    """Tela de draft."""

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Vertical(
                Label("📋 Draft", classes="screen-title"),
                Static("Em implementação...", classes="placeholder"),
                Button("⬅️ Voltar", id="btn-back", variant="default"),
            ),
            classes="draft-screen"
        )
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-back":
            self.app.pop_screen()


class PlayerDetailScreen(Screen):
    """Tela de detalhes de jogador."""

    BINDINGS = [
        Binding("n", "new_player", "Novo Jogador"),
        Binding("e", "edit_player", "Editar"),
        Binding("t", "trade_player", "Trocar"),
        Binding("w", "waive_player", "Dispensar"),
        Binding("escape", "back", "Voltar"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Horizontal(
                Vertical(
                    Label("👥 Jogadores", classes="section-title"),
                    DataTable(id="players-table"),
                    Horizontal(
                        Button("➕ Novo", id="btn-new-player", variant="success"),
                        Button("✏️ Editar", id="btn-edit-player", variant="primary"),
                        Button("🔄 Trocar", id="btn-trade", variant="default"),
                        Button("🗑️ Dispensar", id="btn-waive", variant="error"),
                        classes="button-bar"
                    ),
                    classes="players-list"
                ),
                Vertical(
                    Label("📋 Perfil do Jogador", classes="section-title"),
                    PlayerStatsWidget(id="player-detail"),
                    classes="player-detail"
                ),
                classes="players-layout"
            ),
            classes="players-screen"
        )
        yield Footer()

    def on_mount(self) -> None:
        self._load_players()

    def _load_players(self) -> None:
        try:
            repos = self.app.repos
            players = repos.players.get_top_players(100)

            table = self.query_one("#players-table", DataTable)
            table.clear(columns=True)
            table.add_columns("ID", "Jogador", "Time", "Pos", "Idade", "OVR", "POT", "Salário", "Contrato")
            table.cursor_type = "row"
            table.zebra_stripes = True

            for p in players:
                team_name = p.team.abbreviation if p.team else "FA"
                salary = f"${p.annual_salary/1e6:.1f}M" if p.annual_salary else "—"
                contract = f"{p.contract_years}a" if p.contract_years else "FA"

                table.add_row(
                    str(p.id),
                    p.full_name,
                    team_name,
                    p.position.value,
                    str(p.age),
                    str(p.overall),
                    str(p.potential),
                    salary,
                    contract,
                    key=str(p.id)
                )
        except Exception as e:
            self.notify(f"Erro: {e}", severity="error")

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        player_id = int(event.row_key.value)
        self._load_player_detail(player_id)

    def _load_player_detail(self, player_id: int) -> None:
        try:
            repos = self.app.repos
            player = repos.players.get_by_id(player_id)
            if not player:
                return

            # Buscar stats da temporada atual
            season = repos.seasons.get_current()
            stats_dict = {
                'name': player.full_name,
                'number': player.jersey_number,
                'position': player.position.value,
                'team': player.team.name if player.team else 'FA',
                'age': player.age,
                'pts': 0, 'reb': 0, 'ast': 0, 'stl': 0, 'blk': 0, 'to': 0,
                'fg_pct': 0, 'fg': '0/0', 'fg3': '0/0', 'ft': '0/0',
                'plus_minus': 0, 'minutes': 0,
            }

            if season:
                pstats = repos.player_stats.get_player_season(season.id, player_id)
                if pstats:
                    stats_dict.update({
                        'pts': pstats.points_per_game,
                        'reb': pstats.rebounds_per_game,
                        'ast': pstats.assists_per_game,
                        'stl': pstats.steals_per_game,
                        'blk': pstats.blocks_per_game,
                        'to': pstats.turnovers_per_game,
                        'fg_pct': pstats.fg_pct,
                        'fg': f"{pstats.fgm}/{pstats.fga}",
                        'fg3': f"{pstats.fg3m}/{pstats.fg3a}",
                        'ft': f"{pstats.ftm}/{pstats.fta}",
                        'minutes': pstats.minutes_per_game,
                    })

            detail_widget = self.query_one("#player-detail", PlayerStatsWidget)
            detail_widget.update_player(stats_dict)

        except Exception as e:
            self.notify(f"Erro: {e}", severity="error")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-new-player":
            self.app.push_screen(CreatePlayerScreen())
        # TODO: Implementar edit, trade, waive

    def action_back(self) -> None:
        self.app.pop_screen()


class CreatePlayerScreen(Screen):
    """Tela de criação de jogador."""

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Vertical(
                Label("➕ Criar Novo Jogador", classes="screen-title"),
                Static("Em implementação...", classes="placeholder"),
                Button("⬅️ Voltar", id="btn-back", variant="default"),
            ),
            classes="create-player-screen"
        )
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-back":
            self.app.pop_screen()


class GameReplayScreen(Screen):
    """Tela de replay de jogo salvo."""

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Vertical(
                Label("🎬 Replay de Jogos", classes="screen-title"),
                DataTable(id="replay-table"),
                Horizontal(
                    Button("▶️ Assistir", id="btn-watch", variant="success"),
                    Button("📊 Box Score", id="btn-boxscore", variant="primary"),
                    Button("🗑️ Excluir", id="btn-delete-replay", variant="error"),
                    Button("⬅️ Voltar", id="btn-back", variant="default"),
                    classes="button-bar"
                ),
            ),
            classes="replay-screen"
        )
        yield Footer()

    def on_mount(self) -> None:
        self._load_replays()

    def _load_replays(self) -> None:
        try:
            repos = self.app.repos
            games = repos.games.get_recent_games(50)

            table = self.query_one("#replay-table", DataTable)
            table.clear(columns=True)
            table.add_columns("Data", "Visitante", "Casa", "Placar", "MVP", "Modo")
            table.cursor_type = "row"
            table.zebra_stripes = True

            for g in games:
                mvp_name = g.mvp.full_name if g.mvp else "—"
                table.add_row(
                    g.played_at.strftime("%d/%m/%Y %H:%M") if g.played_at else "—",
                    g.away_team.abbreviation if g.away_team else "?",
                    g.home_team.abbreviation if g.home_team else "?",
                    f"{g.away_score}-{g.home_score}",
                    mvp_name,
                    g.mode.value if g.mode else "—",
                    key=str(g.id)
                )
        except Exception as e:
            self.notify(f"Erro: {e}", severity="error")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-back":
            self.app.pop_screen()


class SettingsScreen(Screen):
    """Tela de configurações."""

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Vertical(
                Label("⚙️ Configurações", classes="screen-title"),

                Label("🎮 Simulação", classes="subsection-title"),
                Horizontal(
                    Label("Duração do Quarto (min):", classes="form-label"),
                    Input(value="12", id="quarter-length", classes="form-input"),
                    classes="form-row"
                ),
                Horizontal(
                    Label("Shot Clock (seg):", classes="form-label"),
                    Input(value="24", id="shot-clock", classes="form-input"),
                    classes="form-row"
                ),
                Horizontal(
                    Checkbox("Fadiga Ativada", id="enable-fatigue", value=True),
                    Checkbox("Lesões Ativadas", id="enable-injuries", value=True),
                    Checkbox("Momentum Ativado", id="enable-momentum", value=True),
                    classes="form-row"
                ),
                Horizontal(
                    Checkbox("Vantagem Casa", id="home-advantage", value=True),
                    classes="form-row"
                ),

                Label("🎨 Interface", classes="subsection-title"),
                Horizontal(
                    Label("Tema:", classes="form-label"),
                    Select([("Basquete (Padrão)", "basketball"), ("Escuro", "dark"), ("Claro", "light")], id="theme-select", classes="form-input"),
                    classes="form-row"
                ),
                Horizontal(
                    Label("Animações:", classes="form-label"),
                    Checkbox("Ativar animações", id="animations", value=True),
                    classes="form-row"
                ),

                Label("💾 Dados", classes="subsection-title"),
                Horizontal(
                    Button("💾 Backup do Banco", id="btn-backup", variant="default"),
                    Button("🔄 Restaurar Backup", id="btn-restore", variant="default"),
                    Button("🧹 Limpar Dados Antigos", id="btn-cleanup", variant="warning"),
                    classes="button-bar"
                ),

                Static("", classes="spacer"),
                Horizontal(
                    Button("✅ Salvar", id="btn-save", variant="success", classes="action-btn"),
                    Button("⬅️ Voltar", id="btn-back", variant="default", classes="action-btn"),
                    classes="button-row"
                ),
                classes="settings-container"
            ),
            classes="settings-screen"
        )
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-save":
            self._save_settings()
        elif event.button.id == "btn-backup":
            self._backup_db()
        elif event.button.id == "btn-restore":
            self._restore_db()
        elif event.button.id == "btn-cleanup":
            self._cleanup_db()
        elif event.button.id == "btn-back":
            self.app.pop_screen()

    def _save_settings(self) -> None:
        self.notify("Configurações salvas!", severity="information")
        # TODO: Persistir configurações

    def _backup_db(self) -> None:
        try:
            import datetime
            backup_path = f"basketball_backup_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
            self.app.db_manager.backup(backup_path)
            self.notify(f"Backup salvo em {backup_path}", severity="information")
        except Exception as e:
            self.notify(f"Erro no backup: {e}", severity="error")

    def _restore_db(self) -> None:
        self.notify("Selecione arquivo de backup...", severity="information")
        # TODO: File picker

    def _cleanup_db(self) -> None:
        self.app.db_manager.vacuum()
        self.notify("Banco otimizado!", severity="information")

    def action_back(self) -> None:
        self.app.pop_screen()