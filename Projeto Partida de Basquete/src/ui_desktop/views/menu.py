"""Menu principal: fundo em gradiente com brilho, logo e botões grandes animados."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QRadialGradient
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from .. import APP_NAME, __version__
from ..theme.manager import ASSETS, ThemeManager, palette
from ..theme.tokens import FONT_DISPLAY, GOLD, ORANGE, SP2, SP3, SP4
from ..widgets.common import MenuButton, label


class MenuBackground(QWidget):
    """Fundo animado: gradiente, brilho laranja e linhas de quadra estilizadas."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._t = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(40)
        self._logo = QSvgRenderer(str(ASSETS / "ball.svg"))
        ThemeManager.instance().changed.connect(lambda _: self.update())

    def _tick(self):
        if self.isVisible():
            self._t += 0.02
            self.update()

    def paintEvent(self, e):  # noqa: N802
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        p = palette()
        r = QRectF(self.rect())
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        if p.name == "dark":
            g.setColorAt(0, QColor("#1A1F38")); g.setColorAt(0.6, QColor("#10111D")); g.setColorAt(1, QColor("#0A0A14"))
        else:
            g.setColorAt(0, QColor("#FFFFFF")); g.setColorAt(1, QColor("#E9ECF5"))
        qp.fillRect(r, g)
        for cx, cy, rad, col, a in ((0.78, 0.35, 0.55, ORANGE, 70), (0.15, 0.9, 0.45, "#3B5BDB", 45)):
            x = r.width() * cx + math.sin(self._t + cx * 5) * 30
            y = r.height() * cy + math.cos(self._t * 0.8 + cy * 3) * 20
            rg = QRadialGradient(QPointF(x, y), max(r.width(), r.height()) * rad)
            c = QColor(col); c.setAlpha(a)
            rg.setColorAt(0, c); rg.setColorAt(1, QColor(0, 0, 0, 0))
            qp.fillRect(r, rg)
        # linhas de quadra estilizadas (garrafão e arco de 3) à direita
        lc = QColor(p.text); lc.setAlpha(18)
        qp.setPen(QPen(lc, 2))
        cx, cy = r.width() * 0.78, r.height() * 0.5
        R = min(r.width(), r.height()) * 0.55
        qp.drawEllipse(QPointF(cx, cy), R, R)
        qp.drawEllipse(QPointF(cx, cy), R * 0.28, R * 0.28)
        qp.drawLine(QPointF(cx, 0), QPointF(cx, r.height()))
        # bola grande com leve rotação
        qp.save()
        qp.translate(cx, cy)
        qp.rotate(math.sin(self._t) * 6)
        size = R * 0.9
        qp.setOpacity(0.95)
        self._logo.render(qp, QRectF(-size / 2, -size / 2, size, size))
        qp.restore()


class MenuView(QWidget):
    def __init__(self, ctx, nav, parent=None):
        super().__init__(parent)
        self.ctx, self.nav = ctx, nav
        self.bg = MenuBackground(self)
        root = QHBoxLayout(self)
        root.setContentsMargins(64, 48, 48, 32)
        col = QVBoxLayout()
        col.setSpacing(SP3)
        over = label("SIMULADOR DE BASQUETE", "Overline")
        over.setStyleSheet(f"color: {GOLD}; letter-spacing: 3px;")
        title = label("Basketball\nSimulator Pro")
        f = QFont(FONT_DISPLAY); f.setPixelSize(54); f.setWeight(QFont.Bold)
        title.setFont(f)
        sub = label("Monte seu elenco, jogue partidas ao vivo e conquiste o título.", "Muted")
        col.addStretch(1)
        col.addWidget(over)
        col.addWidget(title)
        col.addWidget(sub)
        col.addSpacing(SP4)
        grid = QGridLayout()
        grid.setSpacing(SP2 + 4)
        items = [
            ("Jogo rápido", "Escolha dois times e jogue ao vivo", "play", lambda: nav.go("match")),
            ("Temporada", "Calendário, classificação e playoffs", "trophy", lambda: nav.go("league")),
            ("Dashboard", "Próximo jogo, resultados e destaques", "layout-dashboard", lambda: nav.go("dashboard")),
            ("Times", "Elencos, atributos e edição", "users", lambda: nav.go("teams")),
            ("Histórico", "Replays, box scores e shot charts", "history", lambda: nav.go("history")),
            ("Configurações", "Regras, tema, áudio e tela", "settings", lambda: nav.go("settings")),
        ]
        self.buttons = {}
        for i, (t, d, ic, fn) in enumerate(items):
            b = MenuButton(t, d, ic)
            b.clicked.connect(fn)
            b.clicked.connect(lambda: ctx.sound.play("click"))
            grid.addWidget(b, i // 2, i % 2)
            self.buttons[t] = b
        col.addLayout(grid)
        col.addStretch(1)
        foot = label(f"{APP_NAME} · versão {__version__}", "Faint")
        col.addWidget(foot)
        wrap = QWidget()
        wrap.setLayout(col)
        wrap.setMaximumWidth(780)
        root.addWidget(wrap, 3)
        root.addStretch(2)

    def resizeEvent(self, e):  # noqa: N802
        self.bg.setGeometry(self.rect())
        super().resizeEvent(e)

    def on_enter(self, **kw):
        pass
