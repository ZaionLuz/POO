"""Splash/loading: logo animado e barra de progresso enquanto o banco é preparado."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPixmap, QRadialGradient
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QSplashScreen

from ..theme.manager import ASSETS
from ..theme.tokens import FONT_DISPLAY, GOLD, ORANGE
from .. import __version__


class Splash(QSplashScreen):
    W, H = 560, 340

    def __init__(self):
        pm = QPixmap(self.W * 2, self.H * 2)
        pm.setDevicePixelRatio(2)
        pm.fill(Qt.transparent)
        super().__init__(pm)
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.progress = 0
        self.message = "Iniciando..."
        self._logo = QSvgRenderer(str(ASSETS / "app_icon.svg"))

    def set_progress(self, value: int, message: str) -> None:
        self.progress, self.message = value, message
        self.repaint()
        QApplication.processEvents()

    def drawContents(self, qp: QPainter):  # noqa: N802
        qp.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0, 0, self.W, self.H).adjusted(8, 8, -8, -8)
        path = QPainterPath()
        path.addRoundedRect(r, 24, 24)
        grad = QLinearGradient(r.topLeft(), r.bottomRight())
        grad.setColorAt(0, QColor("#1F2A44"))
        grad.setColorAt(1, QColor("#0D0E18"))
        qp.fillPath(path, grad)
        glow = QRadialGradient(r.center().x(), r.top() + 120, 260)
        c = QColor(ORANGE); c.setAlpha(70)
        glow.setColorAt(0, c); glow.setColorAt(1, QColor(0, 0, 0, 0))
        qp.fillPath(path, glow)
        self._logo.render(qp, QRectF(r.center().x() - 48, r.top() + 40, 96, 96))
        f = QFont(FONT_DISPLAY); f.setPixelSize(30); f.setWeight(QFont.Bold)
        qp.setFont(f); qp.setPen(QColor("#FFFFFF"))
        qp.drawText(QRectF(r.left(), r.top() + 148, r.width(), 40), Qt.AlignCenter, "Basketball Simulator")
        f2 = QFont(FONT_DISPLAY); f2.setPixelSize(13); f2.setWeight(QFont.Bold); f2.setLetterSpacing(QFont.AbsoluteSpacing, 6)
        qp.setFont(f2); qp.setPen(QColor(GOLD))
        qp.drawText(QRectF(r.left(), r.top() + 188, r.width(), 20), Qt.AlignCenter, "PRO")
        bar = QRectF(r.left() + 80, r.bottom() - 70, r.width() - 160, 6)
        qp.setPen(Qt.NoPen); qp.setBrush(QColor(255, 255, 255, 30))
        qp.drawRoundedRect(bar, 3, 3)
        fill = QRectF(bar.left(), bar.top(), bar.width() * self.progress / 100, bar.height())
        g2 = QLinearGradient(fill.topLeft(), fill.topRight())
        g2.setColorAt(0, QColor(ORANGE)); g2.setColorAt(1, QColor(GOLD))
        qp.setBrush(g2)
        qp.drawRoundedRect(fill, 3, 3)
        f3 = QFont(); f3.setPixelSize(12)
        qp.setFont(f3); qp.setPen(QColor(200, 205, 225))
        qp.drawText(QRectF(r.left(), bar.bottom() + 10, r.width(), 20), Qt.AlignCenter, self.message)
        qp.setPen(QColor(120, 126, 150))
        qp.drawText(QRectF(r.left() + 20, r.bottom() - 28, r.width() - 40, 20), Qt.AlignRight, f"v{__version__}")
