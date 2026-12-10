"""Custom widgets for the TUI."""

from textual.widgets import Static, Label, DataTable, ProgressBar, Button
from textual.containers import Horizontal, Vertical, Container
from textual.reactive import reactive
from textual.app import ComposeResult
from rich.text import Text
from rich.table import Table
from rich.panel import Panel
from typing import Optional, List, Dict, Any


class ScoreboardWidget(Static):
    """Placar principal do jogo."""

    home_name: reactive[str] = reactive("HOME")
    away_name: reactive[str] = reactive("AWAY")
    home_score: reactive[int] = reactive(0)
    away_score: reactive[int] = reactive(0)
    quarter: reactive[int] = reactive(1)
    time_remaining: reactive[int] = reactive(720)
    home_possession: reactive[bool] = reactive(True)

    def compose(self) -> ComposeResult:
        yield Horizontal(
            Vertical(
                Label("", id="home-name", classes="team-name"),
                Label("0", id="home-score", classes="score"),
                classes="team-score home"
            ),
            Vertical(
                Label("", id="quarter-time", classes="quarter-time"),
                Label("●", id="possession-indicator", classes="possession"),
                classes="center-info"
            ),
            Vertical(
                Label("", id="away-name", classes="team-name"),
                Label("0", id="away-score", classes="score"),
                classes="team-score away"
            ),
            id="scoreboard-container"
        )

    def watch_home_name(self, name: str) -> None:
        try:
            self.query_one("#home-name", Label).update(name)
        except:
            pass

    def watch_away_name(self, name: str) -> None:
        try:
            self.query_one("#away-name", Label).update(name)
        except:
            pass

    def watch_home_score(self, score: int) -> None:
        try:
            self.query_one("#home-score", Label).update(str(score))
        except:
            pass

    def watch_away_score(self, score: int) -> None:
        try:
            self.query_one("#away-score", Label).update(str(score))
        except:
            pass

    def watch_quarter(self, q: int) -> None:
        self._update_time_display()

    def watch_time_remaining(self, time: int) -> None:
        self._update_time_display()

    def watch_home_possession(self, has_ball: bool) -> None:
        try:
            indicator = self.query_one("#possession-indicator", Label)
            indicator.update("●" if has_ball else "○")
            indicator.styles.color = "orange" if has_ball else "gray"
        except:
            pass

    def _update_time_display(self) -> None:
        try:
            mins = self.time_remaining // 60
            secs = self.time_remaining % 60
            time_str = f"Q{self.quarter}  {mins:02d}:{secs:02d}"
            self.query_one("#quarter-time", Label).update(time_str)
        except:
            pass

    def update_score(self, home_name: str, home_score: int,
                     away_name: str, away_score: int,
                     quarter: int, time_remaining: int,
                     home_possession: bool) -> None:
        """Atualiza todo o placar de uma vez."""
        self.home_name = home_name
        self.away_name = away_name
        self.home_score = home_score
        self.away_score = away_score
        self.quarter = quarter
        self.time_remaining = time_remaining
        self.home_possession = home_possession


class ShotChartWidget(Static):
    """Gráfico de arremessos (shot chart) em ASCII/Rich."""

    shot_data: reactive[List[Dict]] = reactive([])
    court_width: int = 80
    court_height: int = 30

    def render(self) -> Panel:
        """Renderiza quadra com arremessos."""
        # Criar grid da quadra
        court = [[' ' for _ in range(self.court_width)] for _ in range(self.court_height)]

        # Desenhar linhas da quadra
        self._draw_court_lines(court)

        # Plotar arremessos
        for shot in self.shot_data:
            self._plot_shot(court, shot)

        # Converter para string
        lines = [''.join(row) for row in court]
        content = '\n'.join(lines)

        return Panel(
            content,
            title="📍 Shot Chart",
            border_style="orange",
            padding=(0, 1)
        )

    def _draw_court_lines(self, court: List[List[str]]) -> None:
        """Desenha linhas da quadra."""
        w, h = self.court_width, self.court_height
        cx, cy = w // 2, h // 2

        # Linha de fundo
        for x in range(5, w - 5):
            court[h - 3][x] = '─'
            court[2][x] = '─'

        # Linhas laterais
        for y in range(2, h - 2):
            court[y][5] = '│'
            court[y][w - 6] = '│'

        # Círculo central
        for angle in range(0, 360, 10):
            import math
            rad = math.radians(angle)
            x = int(cx + 8 * math.cos(rad))
            y = int(cy + 4 * math.sin(rad))
            if 0 <= x < w and 0 <= y < h:
                court[y][x] = '·'

        # Garrafões
        # Garrafão casa (embaixo)
        for x in range(cx - 8, cx + 9):
            court[h - 10][x] = '─'
        for y in range(h - 10, h - 2):
            court[cx - 8][y] = '│'
            court[cx + 8][y] = '│'

        # Garrafão visitante (em cima)
        for x in range(cx - 8, cx + 9):
            court[11][x] = '─'
        for y in range(2, 12):
            court[cx - 8][y] = '│'
            court[cx + 8][y] = '│'

        # Linha de 3 pontos (aproximada)
        for angle in range(0, 180, 5):
            import math
            rad = math.radians(angle)
            # Topo (visitor side)
            x = int(cx + 25 * math.cos(rad))
            y = int(cy - 12 * math.sin(rad))
            if 0 <= x < w and 0 <= y < h:
                court[y][x] = '⋯'
            # Base (home side)
            y = int(cy + 12 * math.sin(rad))
            if 0 <= x < w and 0 <= y < h:
                court[y][x] = '⋯'

        # Aros
        court[4][cx] = '○'
        court[h - 5][cx] = '○'

        # Marcações de lance livre
        court[11][cx] = '┴'
        court[h - 12][cx] = '┬'

    def _plot_shot(self, court: List[List[str]], shot: Dict) -> None:
        """Plota um arremesso no grid."""
        x = shot.get('x', 0)  # -25 a 25
        y = shot.get('y', 0)  # 0 a 47
        made = shot.get('made', False)

        # Converter para coordenadas do grid
        w, h = self.court_width, self.court_height
        cx, cy = w // 2, h // 2

        # Escala: 1 pé = ~1.5 chars horizontal, ~0.5 vertical
        gx = int(cx + x * 1.5)
        gy = int(cy - (y - 23.5) * 0.5)  # centrado no meio da quadra

        if 0 <= gx < w and 0 <= gy < h:
            char = '●' if made else '✗'
            court[gy][gx] = char

    def update_shots(self, shots: List[Dict]) -> None:
        """Atualiza dados de arremessos."""
        self.shot_data = shots
        self.refresh()


class PlayerStatsWidget(Static):
    """Widget de estatísticas de jogador."""

    player_data: reactive[Optional[Dict]] = reactive(None)

    def compose(self) -> ComposeResult:
        yield Vertical(
            Label("", id="player-name", classes="player-header"),
            Label("", id="player-info", classes="player-subheader"),
            Horizontal(
                Vertical(
                    Label("PTS", classes="stat-label"),
                    Label("0", id="stat-pts", classes="stat-value"),
                    classes="stat-card"
                ),
                Vertical(
                    Label("REB", classes="stat-label"),
                    Label("0", id="stat-reb", classes="stat-value"),
                    classes="stat-card"
                ),
                Vertical(
                    Label("AST", classes="stat-label"),
                    Label("0", id="stat-ast", classes="stat-value"),
                    classes="stat-card"
                ),
                Vertical(
                    Label("STL", classes="stat-label"),
                    Label("0", id="stat-stl", classes="stat-value"),
                    classes="stat-card"
                ),
                Vertical(
                    Label("BLK", classes="stat-label"),
                    Label("0", id="stat-blk", classes="stat-value"),
                    classes="stat-card"
                ),
                Vertical(
                    Label("TO", classes="stat-label"),
                    Label("0", id="stat-to", classes="stat-value"),
                    classes="stat-card"
                ),
                Vertical(
                    Label("FG%", classes="stat-label"),
                    Label("0%", id="stat-fg", classes="stat-value"),
                    classes="stat-card"
                ),
                Vertical(
                    Label("+/-", classes="stat-label"),
                    Label("0", id="stat-pm", classes="stat-value"),
                    classes="stat-card"
                ),
                classes="stats-row"
            ),
            DataTable(id="shooting-table"),
            classes="player-stats-container"
        )

    def watch_player_data(self, data: Optional[Dict]) -> None:
        if not data:
            return

        try:
            self.query_one("#player-name", Label).update(f"{data.get('name', '')} #{data.get('number', '')}")
            pos = data.get('position', '')
            team = data.get('team', '')
            self.query_one("#player-info", Label).update(f"{pos} | {team} | {data.get('minutes', 0):.1f} min")

            # Stats principais
            self.query_one("#stat-pts", Label).update(str(data.get('pts', 0)))
            self.query_one("#stat-reb", Label).update(str(data.get('reb', 0)))
            self.query_one("#stat-ast", Label).update(str(data.get('ast', 0)))
            self.query_one("#stat-stl", Label).update(str(data.get('stl', 0)))
            self.query_one("#stat-blk", Label).update(str(data.get('blk', 0)))
            self.query_one("#stat-to", Label).update(str(data.get('to', 0)))
            self.query_one("#stat-fg", Label).update(f"{data.get('fg_pct', 0)}%")
            pm = data.get('plus_minus', 0)
            self.query_one("#stat-pm", Label).update(f"{'+' if pm > 0 else ''}{pm}")

            # Tabela de arremessos
            table = self.query_one("#shooting-table", DataTable)
            table.clear(columns=True)
            table.add_columns("Tipo", "Tent.", "Conv.", "%")

            fg = data.get('fg', '0/0')
            fg3 = data.get('fg3', '0/0')
            ft = data.get('ft', '0/0')

            fg_m, fg_a = map(int, fg.split('/'))
            fg3_m, fg3_a = map(int, fg3.split('/'))
            ft_m, ft_a = map(int, ft.split('/'))

            fg_pct = round(fg_m / fg_a * 100, 1) if fg_a > 0 else 0
            fg3_pct = round(fg3_m / fg3_a * 100, 1) if fg3_a > 0 else 0
            ft_pct = round(ft_m / ft_a * 100, 1) if ft_a > 0 else 0

            table.add_row("2pts", str(fg_a - fg3_a), str(fg_m - fg3_m), f"{fg_pct}%")
            table.add_row("3pts", str(fg3_a), str(fg3_m), f"{fg3_pct}%")
            table.add_row("FT", str(ft_a), str(ft_m), f"{ft_pct}%")

        except Exception:
            pass

    def update_player(self, player_dict: Dict) -> None:
        self.player_data = player_dict


class TeamRosterWidget(Static):
    """Widget de elenco do time."""

    team_data: reactive[Optional[Dict]] = reactive(None)
    players: reactive[List[Dict]] = reactive([])
    selected_index: reactive[int] = reactive(0)

    def compose(self) -> ComposeResult:
        yield Vertical(
            Label("", id="team-title", classes="team-header"),
            DataTable(id="roster-table"),
            classes="roster-container"
        )

    def on_mount(self) -> None:
        table = self.query_one("#roster-table", DataTable)
        table.add_columns("#", "Jogador", "Pos", "Idade", "Overall", "Contrato", "Status")
        table.cursor_type = "row"
        table.zebra_stripes = True

    def watch_team_data(self, data: Optional[Dict]) -> None:
        if data:
            self.query_one("#team-title", Label).update(f"{data.get('name', '')} - Elenco ({data.get('wins', 0)}-{data.get('losses', 0)})")

    def watch_players(self, players: List[Dict]) -> None:
        table = self.query_one("#roster-table", DataTable)
        table.clear()

        for i, p in enumerate(players):
            status = "🏀" if p.get('is_starter') else "🪑"
            if p.get('injured'):
                status = "🤕"

            contract = f"${p.get('salary', 0)/1e6:.1f}M" if p.get('salary') else "FA"

            table.add_row(
                str(p.get('number', '')),
                f"{status} {p.get('name', '')}",
                p.get('position', ''),
                str(p.get('age', '')),
                str(p.get('overall', '')),
                contract,
                status,
                key=str(i)
            )

    def update_roster(self, team: Dict, players: List[Dict]) -> None:
        self.team_data = team
        self.players = players


class PlayByPlayWidget(Static):
    """Widget de play-by-play em tempo real."""

    plays: reactive[List[Dict]] = reactive([])
    max_plays: int = 50

    def compose(self) -> ComposeResult:
        yield Vertical(
            Label("📋 Play by Play", classes="section-title"),
            Static("", id="pbp-content", classes="pbp-log"),
            classes="pbp-container"
        )

    def watch_plays(self, plays: List[Dict]) -> None:
        try:
            content = self.query_one("#pbp-content", Static)
            lines = []
            for play in plays[-self.max_plays:]:
                quarter = play.get('quarter', 1)
                time = play.get('time', '00:00')
                team = play.get('team', '')
                desc = play.get('description', '')
                points = play.get('points', 0)

                style = ""
                if points > 0:
                    style = "green"
                elif 'errou' in desc.lower() or 'miss' in desc.lower():
                    style = "yellow"
                elif 'turnover' in desc.lower() or 'perdeu' in desc.lower():
                    style = "red"
                elif 'roubo' in desc.lower() or 'steal' in desc.lower() or 'toco' in desc.lower() or 'block' in desc.lower():
                    style = "orange"

                line = f"[dim]Q{quarter} {time}[/dim] [{style}]{team}[/{style}] {desc}"
                if points > 0:
                    line += f" [bold green]+{points}[/bold green]"
                lines.append(line)

            content.update('\n'.join(reversed(lines)))
        except Exception:
            pass

    def add_play(self, play: Dict) -> None:
        self.plays.append(play)
        if len(self.plays) > self.max_plays * 2:
            self.plays = self.plays[-self.max_plays:]


class MomentumWidget(Static):
    """Widget de momentum/psicologia do jogo."""

    home_momentum: reactive[float] = reactive(0.0)
    away_momentum: reactive[float] = reactive(0.0)
    home_crowd: reactive[float] = reactive(0.0)
    away_crowd: reactive[float] = reactive(0.0)
    home_run: reactive[int] = reactive(0)
    away_run: reactive[int] = reactive(0)

    def compose(self) -> ComposeResult:
        yield Vertical(
            Label("📈 Momentum", classes="section-title"),
            Horizontal(
                Vertical(
                    Label("", id="home-team-momentum", classes="momentum-team-name"),
                    ProgressBar(id="home-momentum-bar", classes="momentum-bar"),
                    Label("", id="home-crowd", classes="momentum-detail"),
                    classes="momentum-team"
                ),
                Vertical(
                    Label("", id="away-team-momentum", classes="momentum-team-name"),
                    ProgressBar(id="away-momentum-bar", classes="momentum-bar"),
                    Label("", id="away-crowd", classes="momentum-detail"),
                    classes="momentum-team"
                ),
            ),
            Horizontal(
                Vertical(
                    Label("Run: 0", id="home-run", classes="run-display"),
                    classes="run-box"
                ),
                Vertical(
                    Label("Run: 0", id="away-run", classes="run-display"),
                    classes="run-box"
                ),
            ),
            classes="momentum-container"
        )

    def watch_home_momentum(self, value: float) -> None:
        try:
            bar = self.query_one("#home-momentum-bar", ProgressBar)
            # Converter -1 a 1 para 0 a 100
            bar.progress = int((value + 1) * 50)
        except:
            pass

    def watch_away_momentum(self, value: float) -> None:
        try:
            bar = self.query_one("#away-momentum-bar", ProgressBar)
            bar.progress = int((value + 1) * 50)
        except:
            pass

    def watch_home_crowd(self, value: float) -> None:
        try:
            label = self.query_one("#home-crowd", Label)
            label.update(f"🏟️ Torcida: {int(value*100)}%")
        except:
            pass

    def watch_away_crowd(self, value: float) -> None:
        try:
            label = self.query_one("#away-crowd", Label)
            label.update(f"🏟️ Torcida: {int(value*100)}%")
        except:
            pass

    def watch_home_run(self, value: int) -> None:
        try:
            label = self.query_one("#home-run", Label)
            label.update(f"🔥 Run: {value}-0" if value >= 6 else f"Run: {value}")
            if value >= 6:
                label.styles.color = "green"
        except:
            pass

    def watch_away_run(self, value: int) -> None:
        try:
            label = self.query_one("#away-run", Label)
            label.update(f"🔥 Run: {value}-0" if value >= 6 else f"Run: {value}")
            if value >= 6:
                label.styles.color = "green"
        except:
            pass

    def update_momentum(self, data: Dict) -> None:
        """Atualiza a partir do summary do momentum system."""
        home = data.get('home', {})
        away = data.get('away', {})

        self.home_momentum = home.get('team_value', 0)
        self.away_momentum = away.get('team_value', 0)
        self.home_crowd = home.get('crowd_energy', 0)
        self.away_crowd = away.get('crowd_energy', 0)
        self.home_run = home.get('current_run', 0)
        self.away_run = away.get('current_run', 0)


class BoxScoreWidget(Static):
    """Widget de box score completo."""

    box_score: reactive[Dict] = reactive({})

    def compose(self) -> ComposeResult:
        yield Vertical(
            Label("📊 Box Score", classes="section-title"),
            TabbedContent(
                TabPane("Time Casa", DataTable(id="home-boxscore")),
                TabPane("Time Visitante", DataTable(id="away-boxscore")),
                TabPane("Resumo", Static(id="summary-content")),
            ),
            classes="boxscore-container"
        )

    def on_mount(self) -> None:
        for table_id in ["home-boxscore", "away-boxscore"]:
            table = self.query_one(f"#{table_id}", DataTable)
            table.add_columns("Jogador", "Min", "PTS", "REB", "AST", "STL", "BLK", "TO", "PF", "FG", "3PT", "FT", "+/-")
            table.zebra_stripes = True

    def watch_box_score(self, data: Dict) -> None:
        if not data:
            return

        try:
            # Preencher tabelas
            for side in ['home', 'away']:
                table = self.query_one(f"#{side}-boxscore", DataTable)
                table.clear()

                players = data.get(side, {}).get('players', [])
                for p in players:
                    table.add_row(
                        f"{p.get('name', '')} #{p.get('number', '')}",
                        f"{p.get('min', 0):.1f}",
                        str(p.get('pts', 0)),
                        str(p.get('reb', 0)),
                        str(p.get('ast', 0)),
                        str(p.get('stl', 0)),
                        str(p.get('blk', 0)),
                        str(p.get('to', 0)),
                        str(p.get('pf', 0)),
                        p.get('fg', '0/0'),
                        p.get('3pt', '0/0'),
                        p.get('ft', '0/0'),
                        f"{p.get('plus_minus', 0):+d}"
                    )

            # Resumo
            summary = self.query_one("#summary-content", Static)
            home_t = data.get('home', {})
            away_t = data.get('away', {})

            summary_text = f"""
[bold]Placar Final:[/bold] {home_t.get('team', 'Casa')} {home_t.get('score', 0)} x {away_t.get('score', 0)} {away_t.get('team', 'Visitante')}

[bold]Estatísticas de Time:[/bold]
                Casa    Visitante
FG%:           {home_t.get('fg_pct', 0)}%       {away_t.get('fg_pct', 0)}%
3PT%:          {home_t.get('fg3_pct', 0)}%       {away_t.get('fg3_pct', 0)}%
FT%:           {home_t.get('ft_pct', 0)}%       {away_t.get('ft_pct', 0)}%
Rebotes:       {home_t.get('rebounds', 0)}         {away_t.get('rebounds', 0)}
Assistências:  {home_t.get('assists', 0)}         {away_t.get('assists', 0)}
Turnovers:     {home_t.get('turnovers', 0)}         {away_t.get('turnovers', 0)}
Faltas:        {home_t.get('fouls', 0)}         {away_t.get('fouls', 0)}
            """
            summary.update(summary_text.strip())

        except Exception:
            pass


class LeagueStandingsWidget(Static):
    """Widget de classificação da liga."""

    standings: reactive[List[Dict]] = reactive([])
    conference: reactive[str] = reactive("all")  # all, east, west

    def compose(self) -> ComposeResult:
        yield Vertical(
            Horizontal(
                Label("🏆 Classificação", classes="section-title"),
                Horizontal(
                    Button("Leste", id="btn-east", variant="primary"),
                    Button("Oeste", id="btn-west", variant="primary"),
                    Button("Geral", id="btn-all", variant="default"),
                    classes="conf-buttons"
                ),
                classes="standings-header"
            ),
            DataTable(id="standings-table"),
            classes="standings-container"
        )

    def on_mount(self) -> None:
        table = self.query_one("#standings-table", DataTable)
        table.add_columns("Pos", "Time", "V-D", "%", "GB", "Casa", "Fora", "Últ. 10", "Streak", "DIFF")
        table.zebra_stripes = True
        table.cursor_type = "row"

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.conference = event.button.id.replace("btn-", "")
        self._update_table()
        # Atualizar estilos dos botões
        for btn_id in ["btn-east", "btn-west", "btn-all"]:
            btn = self.query_one(f"#{btn_id}", Button)
            btn.variant = "primary" if btn_id == f"btn-{self.conference}" else "default"

    def watch_standings(self, data: List[Dict]) -> None:
        self._update_table()

    def _update_table(self) -> None:
        try:
            table = self.query_one("#standings-table", DataTable)
            table.clear()

            filtered = self.standings
            if self.conference == "east":
                filtered = [t for t in self.standings if t.get('conference') == 'East']
            elif self.conference == "west":
                filtered = [t for t in self.standings if t.get('conference') == 'West']

            for i, team in enumerate(filtered, 1):
                gb = team.get('games_behind', 0)
                gb_str = f"{gb:.1f}" if gb > 0 else "—"

                table.add_row(
                    str(i),
                    team.get('name', ''),
                    f"{team.get('wins', 0)}-{team.get('losses', 0)}",
                    f".{int(team.get('win_pct', 0)*1000):03d}",
                    gb_str,
                    f"{team.get('home_wins', 0)}-{team.get('home_losses', 0)}",
                    f"{team.get('away_wins', 0)}-{team.get('away_losses', 0)}",
                    team.get('last_10', '0-0'),
                    team.get('streak', ''),
                    f"{team.get('point_diff', 0):+.1f}"
                )
        except Exception:
            pass