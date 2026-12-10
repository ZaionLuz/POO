"""Chave de playoffs desenhada: semifinais e finais de conferência e a grande final."""
from __future__ import annotations

from typing import Dict, Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..theme.manager import ThemeManager, palette
from ..theme.tokens import FONT_DISPLAY
from .common import paint_badge


class BracketWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.series: Dict[str, dict] = {}
        self.teams: Dict[int, object] = {}
        self.champion: Optional[int] = None
        self.setMinimumSize(900, 440)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        ThemeManager.instance().changed.connect(lambda _: self.update())

    def set_data(self, series: Dict[str, dict], teams: Dict[int, object], champion: Optional[int]) -> None:
        self.series, self.teams, self.champion = series, teams, champion
        self.update()

    def _box(self, qp: QPainter, r: QRectF, s: Optional[dict]) -> None:
        p = palette()
        path = QPainterPath(); path.addRoundedRect(r, 10, 10)
        qp.fillPath(path, QColor(p.surface))
        qp.setPen(QPen(QColor(p.border), 1)); qp.drawPath(path)
        rows = []
        if s:
            rows = [(s["high"], s["wins"].get(s["high"], 0)), (s["low"], s["wins"].get(s["low"], 0))]
        h = r.height() / 2
        for i in range(2):
            rr = QRectF(r.left(), r.top() + i * h, r.width(), h)
            if i == 1:
                qp.setPen(QPen(QColor(p.border), 1)); qp.drawLine(rr.topLeft() + QPointF(8, 0), rr.topRight() - QPointF(8, 0))
            if not rows:
                qp.setPen(QColor(p.text_faint))
                qp.drawText(rr.adjusted(12, 0, -12, 0), Qt.AlignVCenter | Qt.AlignLeft, "A definir")
                continue
            tid, wins = rows[i]
            t = self.teams.get(tid)
            won = s["winner"] == tid
            lost = s["winner"] is not None and not won
            if t:
                paint_badge(qp, QRectF(rr.left() + 8, rr.center().y() - 11, 22, 22), t.abbreviation, t.primary_color, t.secondary_color, end=False)
            f = QFont(self.font()); f.setPixelSize(12); f.setWeight(QFont.Bold if won else QFont.Medium)
            qp.setFont(f)
            qp.setPen(QColor(p.text_faint if lost else p.text))
            qp.drawText(rr.adjusted(38, 0, -36, 0), Qt.AlignVCenter | Qt.AlignLeft, f"{t.city} {t.name}" if t else "?")
            f2 = QFont(FONT_DISPLAY); f2.setPixelSize(15); f2.setWeight(QFont.Bold)
            qp.setFont(f2)
            qp.setPen(QColor(p.accent if won else (p.text_faint if lost else p.text)))
            qp.drawText(rr.adjusted(0, 0, -12, 0), Qt.AlignVCenter | Qt.AlignRight, str(wins))

    def paintEvent(self, e):  # noqa: N802
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        p = palette()
        W, H = self.width(), self.height()
        bw, bh = min(230.0, W * 0.2), 64.0
        cols = [16, W * 0.23, W / 2 - bw / 2, W - 16 - bw - W * 0.23 + 16 * 0, W - 16 - bw]
        cols[3] = W - W * 0.23 - bw
        f = QFont(self.font()); f.setPixelSize(11); f.setWeight(QFont.Bold); f.setLetterSpacing(QFont.AbsoluteSpacing, 1.2)
        qp.setFont(f); qp.setPen(QColor(p.text_faint))
        for x, text in ((cols[0], "SEMIFINAL LESTE"), (cols[1], "FINAL LESTE"), (cols[2], "GRANDE FINAL"),
                        (cols[3], "FINAL OESTE"), (cols[4], "SEMIFINAL OESTE")):
            qp.drawText(QRectF(x, 8, bw, 18), Qt.AlignCenter, text)
        sf_y = [H * 0.28 - bh / 2, H * 0.72 - bh / 2]
        mid_y = H / 2 - bh / 2
        boxes = {
            "East-SF1": QRectF(cols[0], sf_y[0], bw, bh), "East-SF2": QRectF(cols[0], sf_y[1], bw, bh),
            "East-CF": QRectF(cols[1], mid_y, bw, bh), "Final": QRectF(cols[2], mid_y, bw, bh),
            "West-CF": QRectF(cols[3], mid_y, bw, bh),
            "West-SF1": QRectF(cols[4], sf_y[0], bw, bh), "West-SF2": QRectF(cols[4], sf_y[1], bw, bh),
        }
        qp.setPen(QPen(QColor(p.border), 2))
        for a, b in (("East-SF1", "East-CF"), ("East-SF2", "East-CF"), ("East-CF", "Final")):
            ra, rb = boxes[a], boxes[b]
            x_mid = (ra.right() + rb.left()) / 2
            path = QPainterPath(QPointF(ra.right(), ra.center().y()))
            path.lineTo(x_mid, ra.center().y()); path.lineTo(x_mid, rb.center().y()); path.lineTo(rb.left(), rb.center().y())
            qp.drawPath(path)
        for a, b in (("West-SF1", "West-CF"), ("West-SF2", "West-CF"), ("West-CF", "Final")):
            ra, rb = boxes[a], boxes[b]
            x_mid = (ra.left() + rb.right()) / 2
            path = QPainterPath(QPointF(ra.left(), ra.center().y()))
            path.lineTo(x_mid, ra.center().y()); path.lineTo(x_mid, rb.center().y()); path.lineTo(rb.right(), rb.center().y())
            qp.drawPath(path)
        for key, r in boxes.items():
            self._box(qp, r, self.series.get(key))
        # campeão
        if self.champion and self.champion in self.teams:
            t = self.teams[self.champion]
            r = QRectF(cols[2], mid_y + bh + 30, bw, 120)
            paint_badge(qp, QRectF(r.center().x() - 34, r.top(), 68, 68), t.abbreviation, t.primary_color, t.secondary_color, end=False)
            f3 = QFont(FONT_DISPLAY); f3.setPixelSize(16); f3.setWeight(QFont.Bold)
            qp.setFont(f3); qp.setPen(QColor(p.gold))
            qp.drawText(QRectF(r.left() - 40, r.top() + 74, r.width() + 80, 22), Qt.AlignCenter, f"CAMPEÃO · {t.city} {t.name}")
        qp.end()
