"""Dashboard: próximo jogo, últimos resultados, classificação resumida e destaques."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from src.services.league_service import LeagueService

from ..theme.manager import palette
from ..theme.tokens import SP2, SP3, SP4
from ..viewmodels import queries
from ..widgets.common import Card, Divider, IconButton, PageHeader, StatTile, TeamBadge, hbox, label, vbox
from .base import Page


def clear(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()
        elif item.layout():
            clear(item.layout())


class GameRow(QWidget):
    """Linha compacta de resultado: escudos, siglas e placar."""

    def __init__(self, game, on_click, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.PointingHandCursor)
        self.mousePressEvent = lambda e: on_click(game.id)
        a, h = game.away_team, game.home_team
        away_win = game.away_score > game.home_score
        p = palette()

        def side(team, score, win, right=False):
            b = TeamBadge(team.abbreviation, team.primary_color, team.secondary_color, 28)
            n = label(team.abbreviation)
            n.setStyleSheet(f"font-weight:{700 if win else 500}; color:{p.text if win else p.text_muted};")
            s = label(str(score))
            s.setStyleSheet(f"font-family:'Space Grotesk'; font-size:18px; font-weight:700; color:{p.text if win else p.text_muted};")
            return hbox(s, None, n, b) if right else hbox(b, n, None, s)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 4)
        lay.addLayout(side(a, game.away_score, away_win), 1)
        mid = label("FINAL" + (" / PRO" if (game.home_ot or game.away_ot) else ""), "Faint")
        mid.setAlignment(Qt.AlignCenter)
        mid.setMinimumWidth(70)
        lay.addWidget(mid)
        lay.addLayout(side(h, game.home_score, not away_win, right=True), 1)


class DashboardView(Page):
    def __init__(self, ctx, nav, parent=None):
        super().__init__(ctx, nav, parent=parent)
        self.header = PageHeader("Dashboard", "Visão geral da sua liga")
        play = IconButton("Jogo rápido", "play", "Primary")
        play.clicked.connect(lambda: nav.go("match"))
        self.header.actions.addWidget(play)
        self.layout_.addWidget(self.header)

        tiles = QHBoxLayout()
        tiles.setSpacing(SP3)
        self.t_season = StatTile("Temporada", "-", "", "calendar")
        self.t_games = StatTile("Jogos disputados", "0", "", "chart-bar")
        self.t_ppg = StatTile("Média de pontos", "-", "por time/jogo", "flame")
        self.t_leader = StatTile("Líder", "-", "", "crown")
        for t in (self.t_season, self.t_games, self.t_ppg, self.t_leader):
            tiles.addWidget(t, 1)
        self.layout_.addLayout(tiles)

        grid = QGridLayout()
        grid.setSpacing(SP3)
        self.next_card = Card("Próximo jogo", "Calendário da temporada")
        self.results_card = Card("Últimos resultados", "Clique para abrir o box score")
        self.standings_card = Card("Classificação", "Top 4 por conferência")
        self.leaders_card = Card("Destaques", "Maiores pontuadores (média)")
        grid.addWidget(self.next_card, 0, 0)
        grid.addWidget(self.results_card, 0, 1)
        grid.addWidget(self.standings_card, 1, 0)
        grid.addWidget(self.leaders_card, 1, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self.layout_.addLayout(grid)
        self.layout_.addStretch(1)
        self.next_body = QVBoxLayout(); self.next_card.add(self.next_body)
        self.results_body = QVBoxLayout(); self.results_card.add(self.results_body)
        self.standings_body = QVBoxLayout(); self.standings_card.add(self.standings_body)
        self.leaders_body = QVBoxLayout(); self.leaders_card.add(self.leaders_body)
        ctx.data_changed.connect(lambda _: self.isVisible() and self.on_enter())

    def on_enter(self, **kw):
        s = self.ctx.session
        s.expire_all()
        league = LeagueService(s)
        season = league.current_season()
        games = queries.recent_games(s, 6)
        total = s.query(queries.Game).count()
        self.t_games.set(str(total), "partidas salvas no banco")
        if games:
            avg = sum(g.home_score + g.away_score for g in games) / (2 * len(games))
            self.t_ppg.set(f"{avg:.1f}", "últimos jogos")
        self._next(league, season)
        self._results(games)
        self._standings(league, season)
        self._leaders(season)

    def _next(self, league, season):
        clear(self.next_body)
        if not season:
            self.t_season.set("—", "nenhuma temporada ativa")
            self.next_body.addWidget(label("Nenhuma temporada ativa. Crie uma para ter calendário, classificação e playoffs.", "Muted", wrap=True))
            b = IconButton("Criar temporada", "plus", "Primary")
            b.clicked.connect(lambda: self.nav.go("league", create=True))
            self.next_body.addLayout(hbox(b, None))
            return
        phase = {"regular": "Temporada regular", "playoffs": "Playoffs", "offseason": "Encerrada"}.get(season.current_phase, season.current_phase)
        self.t_season.set(season.name.replace("Temporada ", ""), phase)
        sg = league.next_game(season)
        if not sg:
            champ = season.champion
            self.next_body.addWidget(label(f"Temporada encerrada. Campeão: {champ.city} {champ.name}" if champ else "Temporada encerrada.", "Muted", wrap=True))
            self.t_leader.set(champ.abbreviation if champ else "-", "campeão")
            return
        a, h = sg.away_team, sg.home_team
        row = QHBoxLayout()
        row.addLayout(vbox(TeamBadge(a.abbreviation, a.primary_color, a.secondary_color, 64), label(f"{a.city}\n{a.name}"), spacing=SP2), 1)
        vs = label("@")
        vs.setStyleSheet("font-family:'Space Grotesk'; font-size:26px; font-weight:700;")
        vs.setAlignment(Qt.AlignCenter)
        row.addWidget(vs)
        right = vbox(TeamBadge(h.abbreviation, h.primary_color, h.secondary_color, 64), label(f"{h.city}\n{h.name}"), spacing=SP2)
        for i in range(right.count()):
            it = right.itemAt(i).widget()
            if it:
                right.setAlignment(it, Qt.AlignRight)
        row.addLayout(right, 1)
        self.next_body.addLayout(row)
        stage = "Temporada regular" if sg.stage == "regular" else f"Playoffs · {sg.series_key}"
        self.next_body.addWidget(label(f"Dia {sg.day} · {stage} · {h.arena or ''}", "Faint"))
        live = IconButton("Jogar ao vivo", "play", "Primary")
        live.clicked.connect(lambda: self.nav.go("live", home_id=sg.home_team_id, away_id=sg.away_team_id, scheduled_id=sg.id))
        sim = IconButton("Simular", "fast-forward")
        sim.clicked.connect(lambda: self._quick(league, sg))
        self.next_body.addLayout(hbox(live, sim, None))

    def _quick(self, league, sg):
        league.settings = self.ctx.settings.game_settings()
        game = league.play_scheduled(sg)
        self.ctx.refresh("games")
        self.nav.go("boxscore", game_id=game.id)

    def _results(self, games):
        clear(self.results_body)
        if not games:
            self.results_body.addWidget(label("Nenhum jogo ainda. Que tal um jogo rápido?", "Muted"))
            return
        for i, g in enumerate(games):
            if i:
                self.results_body.addWidget(Divider())
            self.results_body.addWidget(GameRow(g, lambda gid: self.nav.go("boxscore", game_id=gid)))

    def _standings(self, league, season):
        clear(self.standings_body)
        if not season:
            self.standings_body.addWidget(label("Sem temporada ativa.", "Muted"))
            return
        cols = QHBoxLayout()
        cols.setSpacing(SP4)
        leader = None
        for conf, name in (("East", "Leste"), ("West", "Oeste")):
            v = QVBoxLayout()
            v.setSpacing(6)
            v.addWidget(label(f"CONFERÊNCIA {name.upper()}", "Overline"))
            rows = league.standings(season, conf)
            for i, r in enumerate(rows[:4], 1):
                t = r["team"]
                leader = leader or r
                if r["pct"] > leader["pct"]:
                    leader = r
                pos = label(str(i), "Faint"); pos.setFixedWidth(14)
                rec = label(f"{r['w']}-{r['l']}"); rec.setStyleSheet("font-weight:600;")
                v.addLayout(hbox(pos, TeamBadge(t.abbreviation, t.primary_color, t.secondary_color, 24), label(t.abbreviation), None, rec))
            cols.addLayout(v, 1)
        self.standings_body.addLayout(cols)
        if leader and season.current_phase != "offseason":
            self.t_leader.set(leader["abbr"], f"{leader['w']}-{leader['l']} · melhor campanha")

    def _leaders(self, season):
        clear(self.leaders_body)
        rows = queries.top_scorers(self.ctx.session, 5, season.id if season else None)
        if not rows:
            self.leaders_body.addWidget(label("Jogue partidas para ver os destaques.", "Muted"))
            return
        p = palette()
        top = rows[0]["ppg"] or 1
        for i, r in enumerate(rows, 1):
            t = r["team"]
            name = label(r["player"].full_name); name.setStyleSheet("font-weight:600;")
            meta = label(f"{t.abbreviation} · {queries.pos(r['player'])} · {r['gp']} J · {r['rpg']:.1f} REB · {r['apg']:.1f} AST", "Faint")
            val = label(f"{r['ppg']:.1f}")
            val.setStyleSheet(f"font-family:'Space Grotesk'; font-size:20px; font-weight:700; color:{p.accent if i == 1 else p.text};")
            bar = QWidget(); bar.setFixedHeight(4)
            bar.setStyleSheet(f"background:{t.primary_color}; border-radius:2px;")
            bar.setMaximumWidth(int(220 * r["ppg"] / top))
            self.leaders_body.addLayout(hbox(TeamBadge(t.abbreviation, t.primary_color, t.secondary_color, 32),
                                             vbox(name, meta, bar, spacing=2), None, vbox(val, label("PPJ", "Faint"), spacing=0)))
