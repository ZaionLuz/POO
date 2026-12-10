"""Box score, shot chart (pontos e mapa de calor), gráficos de placar/momentum e play-by-play."""
from __future__ import annotations

import math

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QTabWidget, QVBoxLayout, QWidget

from src.storage.models import Game

from ..theme.manager import palette
from ..theme.tokens import SP2, SP3, SP4
from ..widgets.charts import LineChart
from ..widgets.common import Card, IconButton, Segmented, TeamBadge, hbox, label, team_accent, vbox
from ..widgets.court import CourtWidget, ShotMark
from ..widgets.feed import PlayFeed
from ..widgets.tables import Column, DataTable
from .base import Page
from .live_game import describe


def zone(x: float, y: float, shot_type: str | None) -> str:
    if shot_type == "three":
        return "3 pontos"
    d = math.hypot(x, y - 5.25)
    if abs(x) <= 8 and y <= 19:
        return "Garrafão"
    return "Meia distância" if d < 23.75 else "3 pontos"


def box_columns():
    pm = lambda r: palette().success if (r.get("plus_minus") or 0) > 0 else (palette().danger if (r.get("plus_minus") or 0) < 0 else None)  # noqa: E731
    return [
        Column("number", "#", 40, fmt=lambda v: str(v)), Column("name", "Jogador", stretch=True, align=Qt.AlignLeft, bold=True),
        Column("position", "POS", 54), Column("min", "MIN", 56, fmt=lambda v: f"{v:.0f}"), Column("pts", "PTS", 54, bold=True),
        Column("reb", "REB", 54), Column("ast", "AST", 54), Column("stl", "ROU", 54), Column("blk", "TOC", 54),
        Column("to", "ERR", 54), Column("pf", "FAL", 54), Column("fg", "AR", 64), Column("3pt", "3PT", 64),
        Column("ft", "LL", 64), Column("plus_minus", "+/-", 56, fmt=lambda v: f"{v:+d}", color=pm),
    ]


class BoxScoreView(Page):
    def __init__(self, ctx, nav, parent=None):
        super().__init__(ctx, nav, parent=parent)
        self.game = None
        top = QHBoxLayout()
        back = IconButton("Voltar", "arrow-left", "Ghost")
        back.clicked.connect(nav.back)
        self.rematch = IconButton("Revanche ao vivo", "repeat")
        self.rematch.clicked.connect(self._rematch)
        top.addWidget(back)
        top.addStretch(1)
        top.addWidget(self.rematch)
        self.layout_.addLayout(top)

        self.header = Card(padding=SP3)
        hl = QHBoxLayout()
        self.away_badge = TeamBadge("", "#333", "#fff", 64)
        self.home_badge = TeamBadge("", "#333", "#fff", 64)
        self.away_name = label("", "H2"); self.home_name = label("", "H2")
        self.away_rec = label("", "Muted"); self.home_rec = label("", "Muted")
        self.score = label("")
        self.score.setStyleSheet("font-family:'Space Grotesk'; font-size:44px; font-weight:700;")
        self.score.setAlignment(Qt.AlignCenter)
        self.status = label("FINAL", "Pill")
        self.status.setAlignment(Qt.AlignCenter)
        self.meta = label("", "Faint"); self.meta.setAlignment(Qt.AlignCenter)
        self.quarters = QGridLayout()
        self.quarters.setHorizontalSpacing(SP3)
        hl.addWidget(self.away_badge)
        hl.addLayout(vbox(self.away_name, self.away_rec, spacing=2))
        hl.addStretch(1)
        center = vbox(self.score, hbox(None, self.status, None), self.meta, spacing=6)
        hl.addLayout(center)
        hl.addStretch(1)
        right = vbox(self.home_name, self.home_rec, spacing=2)
        self.home_name.setAlignment(Qt.AlignRight); self.home_rec.setAlignment(Qt.AlignRight)
        hl.addLayout(right)
        hl.addWidget(self.home_badge)
        self.header.add(hl)
        self.quarter_card = QWidget()
        self.quarter_card.setLayout(self.quarters)
        hl.insertWidget(3, self.quarter_card)
        hl.insertSpacing(3, SP4)
        self.layout_.addWidget(self.header)

        self.tabs = QTabWidget()
        self.layout_.addWidget(self.tabs, 1)
        # box score
        bw = QWidget(); bl = QVBoxLayout(bw); bl.setContentsMargins(0, SP3, 0, 0); bl.setSpacing(SP3)
        self.away_title = label("", "H3"); self.home_title = label("", "H3")
        self.away_table = DataTable(box_columns()); self.home_table = DataTable(box_columns())
        for t in (self.away_table, self.home_table):
            t.setMinimumHeight(14 * 36 + 40)
        self.mvp = label("", "Muted")
        bl.addWidget(self.mvp)
        bl.addWidget(self.away_title); bl.addWidget(self.away_table)
        bl.addWidget(self.home_title); bl.addWidget(self.home_table)
        self.tabs.addTab(bw, "Box score")
        # shot chart
        sw = QWidget(); sl = QHBoxLayout(sw); sl.setContentsMargins(0, SP3, 0, 0); sl.setSpacing(SP3)
        court_card = Card(padding=SP2)
        self.chart = CourtWidget("chart")
        self.chart.setMinimumHeight(560)
        court_card.add(self.chart)
        sl.addWidget(court_card, 3)
        side = Card("Arremessos", "Filtre por time e visualização")
        self.team_filter = Segmented(["Ambos", "Visitante", "Mandante"])
        self.team_filter.changed.connect(self._filter_changed)
        self.mode = Segmented(["Pontos", "Mapa de calor"])
        self.mode.changed.connect(lambda i: (setattr(self.chart, "heatmap", i == 1), self.chart.update()))
        side.add(self.team_filter)
        side.add(self.mode)
        self.zone_box = QVBoxLayout()
        side.add(self.zone_box)
        legend = label("● certo   ✕ errado   · calor: azul = frio, laranja = quente", "Faint", wrap=True)
        side.add(legend)
        side.body.addStretch(1)
        side.setMaximumWidth(340)
        sl.addWidget(side, 1)
        self.tabs.addTab(sw, "Shot chart")
        # gráficos
        gw = QWidget(); gl = QVBoxLayout(gw); gl.setContentsMargins(0, SP3, 0, 0); gl.setSpacing(SP3)
        c1 = Card("Evolução do placar"); self.score_chart = LineChart(fill=False); self.score_chart.setMinimumHeight(260); c1.add(self.score_chart)
        c2 = Card("Momentum", "Positivo = mandante, negativo = visitante"); self.mom_chart = LineChart(y_zero_line=True, fill=True); self.mom_chart.setMinimumHeight(220); c2.add(self.mom_chart)
        gl.addWidget(c1); gl.addWidget(c2)
        self.tabs.addTab(gw, "Gráficos")
        # play-by-play
        self.feed = PlayFeed(max_items=2000)
        self.feed.setMinimumHeight(560)
        self.tabs.addTab(self.feed, "Play-by-play")
        self.tabs.currentChanged.connect(self._tab_changed)

    def on_enter(self, game_id=None, tab: int = 0, **kw):
        if game_id is None:
            return
        s = self.ctx.session
        s.expire_all()
        g = s.get(Game, game_id)
        if not g:
            self.nav.error("Partida não encontrada.")
            return
        self.game = g
        a, h = g.away_team, g.home_team
        self.away_badge.set_team(a.abbreviation, a.primary_color, a.secondary_color)
        self.home_badge.set_team(h.abbreviation, h.primary_color, h.secondary_color)
        self.away_name.setText(f"{a.city} {a.name}"); self.home_name.setText(f"{h.city} {h.name}")
        self.away_rec.setText("Visitante"); self.home_rec.setText("Mandante")
        self.score.setText(f"{g.away_score}  –  {g.home_score}")
        mode = g.mode.value if hasattr(g.mode, "value") else str(g.mode)
        tag = {"exhibition": "AMISTOSO", "season": "TEMPORADA", "playoffs": "PLAYOFFS"}.get(mode, "FINAL")
        self.status.setText(f"FINAL · {tag}" + (" · PRORROGAÇÃO" if (g.home_ot or g.away_ot) else ""))
        self.meta.setText(f"{h.arena or ''} · {g.played_at:%d/%m/%Y %H:%M}" if g.played_at else "")
        self._quarters(g)
        box = g.box_score or {}
        self.mvp.setText(f"MVP: {box.get('mvp', '-')}")
        self.away_title.setText(f"{a.city} {a.name}")
        self.home_title.setText(f"{h.city} {h.name}")
        self.away_table.set_rows(sorted(box.get("away", {}).get("players", []), key=lambda r: -r["min"]))
        self.home_table.set_rows(sorted(box.get("home", {}).get("players", []), key=lambda r: -r["min"]))
        plays = g.play_by_play or []
        ha, aa = team_accent(h.primary_color, h.secondary_color), team_accent(a.primary_color, a.secondary_color)
        self.chart.set_teams(h.abbreviation, ha, h.secondary_color, a.abbreviation, aa, a.secondary_color)
        self.chart.set_marks([ShotMark(p["x"], p["y"], p["made"], p["offense_home"], p.get("points", 2))
                              for p in plays if p.get("x") is not None and p.get("shot_type") != "free_throw"])
        self.team_filter.set_current(0)
        self.chart.chart_filter = None
        self._zones(plays)
        feed = []
        for p in plays:
            d = dict(p)
            d["_text"] = describe(p, h.abbreviation, a.abbreviation)
            d["_color"] = ha if p.get("offense_home") else aa
            feed.append(d)
        self.feed.set_plays(feed)
        self._plays, self._colors = plays, (ha, aa)
        self.tabs.setCurrentIndex(tab)
        self._charts()

    def _quarters(self, g):
        while self.quarters.count():
            w = self.quarters.takeAt(0).widget()
            if w:
                w.deleteLater()
        heads = ["", "1º", "2º", "3º", "4º"] + (["PRO"] if (g.home_ot or g.away_ot) else []) + ["T"]
        for c, t in enumerate(heads):
            self.quarters.addWidget(label(t, "Overline"), 0, c, Qt.AlignCenter)
        for r, (team, side) in enumerate(((g.away_team, "away"), (g.home_team, "home")), start=1):
            vals = [getattr(g, f"{side}_q{i}") or 0 for i in range(1, 5)]
            if g.home_ot or g.away_ot:
                vals.append(getattr(g, f"{side}_ot") or 0)
            vals.append(getattr(g, f"{side}_score"))
            self.quarters.addWidget(label(team.abbreviation, "H3"), r, 0)
            for c, v in enumerate(vals, start=1):
                lb = label(str(v))
                if c == len(vals):
                    lb.setStyleSheet("font-weight:700;")
                self.quarters.addWidget(lb, r, c, Qt.AlignCenter)

    def _filter_changed(self, i: int):
        self.chart.chart_filter = None if i == 0 else (i == 2)
        self.chart.update()
        self._zones(self._plays)

    def _zones(self, plays):
        while self.zone_box.count():
            it = self.zone_box.takeAt(0)
            if it.layout():
                while it.layout().count():
                    w = it.layout().takeAt(0).widget()
                    if w:
                        w.deleteLater()
            elif it.widget():
                it.widget().deleteLater()
        f = self.chart.chart_filter
        stats = {}
        for p in plays:
            if p.get("x") is None or p.get("shot_type") in (None, "free_throw"):
                continue
            if f is not None and p["offense_home"] != f:
                continue
            z = zone(p["x"], p["y"], p["shot_type"])
            s = stats.setdefault(z, [0, 0])
            s[0] += 1
            s[1] += int(p["made"])
        for z in ("Garrafão", "Meia distância", "3 pontos"):
            att, made = stats.get(z, [0, 0])
            pct = f"{made / att * 100:.0f}%" if att else "-"
            v = label(pct); v.setStyleSheet("font-family:'Space Grotesk'; font-size:20px; font-weight:700;")
            self.zone_box.addLayout(hbox(vbox(label(z.upper(), "Overline"), label(f"{made}/{att} arremessos", "Faint"), spacing=0), None, v))

    def _tab_changed(self, i):
        if i == 2:
            self._charts()

    def _charts(self):
        if not self.game:
            return
        plays = self._plays
        ha, aa = self._colors
        g = self.game
        home = [0] + [p["home_score"] for p in plays]
        away = [0] + [p["away_score"] for p in plays]
        marks, q = [], 1
        for i, p in enumerate(plays):
            if p["quarter"] != q:
                q = p["quarter"]
                marks.append((i, f"{q}º" if q <= 4 else "PRO"))
        self.score_chart.set_data([(g.away_team.abbreviation, aa, away), (g.home_team.abbreviation, ha, home)], marks)
        self.mom_chart.set_data([("Momentum", palette().accent, [0] + [p.get("momentum", 0) for p in plays])], marks)

    def _rematch(self):
        if self.game:
            self.nav.go("live", home_id=self.game.home_team_id, away_id=self.game.away_team_id)
