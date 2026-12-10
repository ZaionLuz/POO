"""Configurações: regras da partida, simulação, aparência, tela e áudio (persistidas em QSettings)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QGridLayout, QMessageBox, QSlider,
                               QSpinBox)

from ..theme.manager import ThemeManager
from ..theme.tokens import SP3
from ..widgets.common import Card, IconButton, PageHeader, Segmented, hbox, label, vbox
from .base import Page

RESOLUTIONS = ["1280x720", "1366x768", "1440x900", "1600x900", "1920x1080"]


class SettingsView(Page):
    def __init__(self, ctx, nav, parent=None):
        super().__init__(ctx, nav, parent=parent)
        st = ctx.settings
        header = PageHeader("Configurações", "Salvas automaticamente")
        reset = IconButton("Restaurar padrões", "refresh-cw")
        reset.clicked.connect(self._reset)
        header.actions.addWidget(reset)
        self.layout_.addWidget(header)
        grid = QGridLayout(); grid.setSpacing(SP3)

        game = Card("Partida", "Regras aplicadas aos próximos jogos")
        self.quarter = QSpinBox(); self.quarter.setRange(1, 12); self.quarter.setSuffix(" min")
        self.quarter.valueChanged.connect(lambda v: st.set("game/quarter_length", v))
        self.home = QCheckBox("Vantagem de jogar em casa")
        self.home.toggled.connect(lambda v: st.set("game/home_court", v))
        self.mom = QCheckBox("Momentum (corridas e torcida)")
        self.mom.toggled.connect(lambda v: st.set("game/momentum", v))
        self.fat = QCheckBox("Fadiga")
        self.fat.toggled.connect(lambda v: st.set("game/fatigue", v))
        self.inj = QCheckBox("Lesões")
        self.inj.toggled.connect(lambda v: st.set("game/injuries", v))
        game.add(self._row("Duração do quarto", self.quarter))
        for w in (self.home, self.mom, self.fat, self.inj):
            game.add(w)
        game.add(label("Lesões: o motor atual ainda não simula lesões durante a partida (opção reservada).", "Faint", wrap=True))
        grid.addWidget(game, 0, 0)

        sim = Card("Simulação", "Jogo ao vivo e temporada")
        self.speed = Segmented(["1x", "2x", "4x", "Instantâneo"])
        self.speed.changed.connect(lambda i: st.set("game/default_speed", i))
        self.best_of = QComboBox()
        for n in (1, 3, 5, 7):
            self.best_of.addItem(f"Melhor de {n}", n)
        self.best_of.currentIndexChanged.connect(lambda _: st.set("league/best_of", self.best_of.currentData()))
        sim.add(self._row("Velocidade padrão", self.speed))
        sim.add(self._row("Séries de playoffs", self.best_of))
        sim.body.addStretch(1)
        grid.addWidget(sim, 0, 1)

        look = Card("Aparência e tela")
        self.theme = Segmented(["Escuro", "Claro"])
        self.theme.changed.connect(self._theme)
        self.res = QComboBox(); self.res.addItems(RESOLUTIONS)
        self.res.currentTextChanged.connect(self._resolution)
        self.full = QCheckBox("Tela cheia (F11)")
        self.full.toggled.connect(self._fullscreen)
        look.add(self._row("Tema", self.theme))
        look.add(self._row("Resolução da janela", self.res))
        look.add(self.full)
        look.body.addStretch(1)
        grid.addWidget(look, 1, 0)

        audio = Card("Áudio", "Apito, torcida, swish e buzina")
        self.volume = QSlider(Qt.Horizontal); self.volume.setRange(0, 100)
        self.vol_label = label("", "Muted"); self.vol_label.setFixedWidth(40)
        self.volume.valueChanged.connect(lambda v: (st.set("audio/volume", v), self.vol_label.setText(f"{v}%")))
        self.volume.sliderReleased.connect(lambda: ctx.sound.play("swish"))
        self.mute = QCheckBox("Sem som")
        self.mute.toggled.connect(lambda v: st.set("audio/muted", v))
        test = IconButton("Testar", "volume-2")
        test.clicked.connect(lambda: ctx.sound.play("whistle"))
        audio.add(self._row("Volume", hbox(self.volume, self.vol_label)))
        audio.add(hbox(self.mute, None, test))
        audio.body.addStretch(1)
        grid.addWidget(audio, 1, 1)
        grid.setColumnStretch(0, 1); grid.setColumnStretch(1, 1)
        self.layout_.addLayout(grid)
        info = Card("Dados")
        info.add(label(f"Banco de dados: {ctx.db_path}", "Faint", wrap=True))
        info.add(label(f"Log: {ctx.log_path}", "Faint", wrap=True))
        self.layout_.addWidget(info)
        self.layout_.addStretch(1)

    @staticmethod
    def _row(text, widget):
        lay = vbox(label(text.upper(), "Overline"), spacing=6)
        from PySide6.QtWidgets import QLayout
        if isinstance(widget, QLayout):
            lay.addLayout(widget)
        else:
            lay.addWidget(widget)
        return lay

    def on_enter(self, **kw):
        st = self.ctx.settings
        for w in (self.quarter, self.home, self.mom, self.fat, self.inj, self.best_of, self.res, self.full, self.volume, self.mute):
            w.blockSignals(True)
        self.quarter.setValue(st.get("game/quarter_length"))
        self.home.setChecked(st.get("game/home_court"))
        self.mom.setChecked(st.get("game/momentum"))
        self.fat.setChecked(st.get("game/fatigue"))
        self.inj.setChecked(st.get("game/injuries"))
        self.speed.set_current(st.get("game/default_speed"))
        self.best_of.setCurrentIndex(max(0, self.best_of.findData(st.get("league/best_of"))))
        self.theme.set_current(0 if st.get("ui/theme") == "dark" else 1)
        self.res.setCurrentText(st.get("ui/resolution"))
        self.full.setChecked(self.window().isFullScreen())
        self.volume.setValue(st.get("audio/volume"))
        self.vol_label.setText(f"{st.get('audio/volume')}%")
        self.mute.setChecked(st.get("audio/muted"))
        for w in (self.quarter, self.home, self.mom, self.fat, self.inj, self.best_of, self.res, self.full, self.volume, self.mute):
            w.blockSignals(False)

    def _theme(self, i: int):
        name = "dark" if i == 0 else "light"
        self.ctx.settings.set("ui/theme", name)
        ThemeManager.instance().apply(name)

    def _resolution(self, text: str):
        self.ctx.settings.set("ui/resolution", text)
        w, h = (int(x) for x in text.split("x"))
        win = self.window()
        if not win.isFullScreen():
            screen = QApplication.primaryScreen().availableGeometry()
            win.resize(min(w, screen.width()), min(h, screen.height()))

    def _fullscreen(self, on: bool):
        win = self.window()
        if on != win.isFullScreen():
            win.toggle_fullscreen()

    def _reset(self):
        if QMessageBox.question(self, "Restaurar padrões", "Voltar todas as configurações ao padrão?") == QMessageBox.Yes:
            self.ctx.settings.reset()
            ThemeManager.instance().apply(self.ctx.settings.get("ui/theme"))
            self.on_enter()
