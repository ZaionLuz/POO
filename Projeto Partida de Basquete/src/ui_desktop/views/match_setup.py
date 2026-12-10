"""Seleção de times para um jogo avulso, com comparação de força dos elencos."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QProgressBar, QVBoxLayout, QWidget

from src.services.game_service import GameService

from ..theme.tokens import SP2, SP3, SP4
from ..viewmodels import queries
from ..widgets.common import team_accent, Card, IconButton, PageHeader, TeamBadge, hbox, label, vbox
from .base import Page


class TeamPicker(Card):
    def __init__(self, title: str, parent=None):
        super().__init__(title, padding=SP4)
        self.combo = QComboBox()
        self.combo.setMinimumWidth(240)
        self.badge = TeamBadge("", "#555", "#fff", 120)
        self.name = label("", "H2")
        self.name.setAlignment(Qt.AlignCenter)
        self.info = label("", "Muted")
        self.info.setAlignment(Qt.AlignCenter)
        self.ovr = QProgressBar()
        self.ovr.setRange(40, 90)
        self.ovr.setTextVisible(False)
        self.ovr_label = label("", "Faint")
        self.add(self.combo)
        bl = QHBoxLayout(); bl.addStretch(1); bl.addWidget(self.badge); bl.addStretch(1)
        self.add(bl)
        self.add(self.name)
        self.add(self.info)
        self.add(hbox(label("FORÇA DO ELENCO", "Overline"), None, self.ovr_label))
        self.add(self.ovr)

    def show_team(self, team, rating: int, players: int):
        self.badge.set_team(team.abbreviation, team.primary_color, team.secondary_color)
        self.name.setText(f"{team.city} {team.name}")
        conf = {"East": "Leste", "West": "Oeste"}.get(team.conference, team.conference or "")
        self.info.setText(f"Conferência {conf} · {team.arena or ''} · {players} jogadores")
        self.ovr.setValue(rating)
        self.ovr.setStyleSheet(f"QProgressBar::chunk {{ background: {team_accent(team.primary_color, team.secondary_color)}; border-radius: 4px; }}")
        self.ovr_label.setText(f"OVR {rating}")


class MatchSetupView(Page):
    def __init__(self, ctx, nav, parent=None):
        super().__init__(ctx, nav, parent=parent)
        header = PageHeader("Jogo rápido", "Escolha os times e decida: ao vivo ou simulação instantânea")
        self.layout_.addWidget(header)
        row = QHBoxLayout()
        row.setSpacing(SP3)
        self.away = TeamPicker("Visitante")
        self.home = TeamPicker("Mandante")
        vs = label("VS")
        vs.setStyleSheet("font-family:'Space Grotesk'; font-size:34px; font-weight:800; color:#F39C12;")
        vs.setAlignment(Qt.AlignCenter)
        swap = IconButton("", "arrow-left-right", "Ghost")
        swap.setToolTip("Inverter mando")
        swap.clicked.connect(self._swap)
        row.addWidget(self.away, 1)
        row.addLayout(vbox(None, vs, swap, None, spacing=SP2))
        row.addWidget(self.home, 1)
        self.layout_.addLayout(row)
        self.live_btn = IconButton("Jogar ao vivo", "play", "Primary")
        self.live_btn.setMinimumHeight(44)
        self.quick_btn = IconButton("Simulação instantânea", "fast-forward")
        self.quick_btn.setMinimumHeight(44)
        self.live_btn.clicked.connect(self._live)
        self.quick_btn.clicked.connect(self._quick)
        self.layout_.addLayout(hbox(None, self.quick_btn, self.live_btn))
        self.layout_.addStretch(1)
        self.away.combo.currentIndexChanged.connect(lambda _: self._update(self.away))
        self.home.combo.currentIndexChanged.connect(lambda _: self._update(self.home))
        self._teams = []

    def on_enter(self, **kw):
        s = self.ctx.session
        s.expire_all()
        self._teams = queries.teams(s)
        for picker, default in ((self.away, 1), (self.home, 0)):
            cur = picker.combo.currentData()
            picker.combo.blockSignals(True)
            picker.combo.clear()
            for t in self._teams:
                picker.combo.addItem(f"{t.city} {t.name}", t.id)
            idx = picker.combo.findData(cur) if cur else -1
            picker.combo.setCurrentIndex(idx if idx >= 0 else min(default, picker.combo.count() - 1))
            picker.combo.blockSignals(False)
            self._update(picker)

    def _update(self, picker):
        tid = picker.combo.currentData()
        team = next((t for t in self._teams if t.id == tid), None)
        if team:
            n = len(queries.roster_rows(self.ctx.session, tid))
            picker.show_team(team, queries.team_rating(self.ctx.session, tid), n)
        same = self.home.combo.currentData() == self.away.combo.currentData()
        self.live_btn.setEnabled(not same)
        self.quick_btn.setEnabled(not same)

    def _swap(self):
        a, h = self.away.combo.currentIndex(), self.home.combo.currentIndex()
        self.away.combo.setCurrentIndex(h)
        self.home.combo.setCurrentIndex(a)

    def _ids(self):
        return self.home.combo.currentData(), self.away.combo.currentData()

    def _live(self):
        h, a = self._ids()
        self.nav.go("live", home_id=h, away_id=a)

    def _quick(self):
        h, a = self._ids()
        try:
            game = GameService(self.ctx.session).quick_sim(h, a, self.ctx.settings.game_settings())
        except Exception as exc:
            self.nav.error(str(exc))
            return
        self.ctx.sound.play("buzzer")
        self.ctx.refresh("games")
        self.nav.go("boxscore", game_id=game.id)
