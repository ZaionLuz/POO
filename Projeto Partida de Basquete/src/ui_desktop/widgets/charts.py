"""Gráficos desenhados com QPainter: linhas (evolução do placar/momentum) e radar de atributos."""
from __future__ import annotations

import math
from typing import List, Optional, Sequence, Tuple

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..theme.manager import ThemeManager, palette


class LineChart(QWidget):
    """Séries temporais com eixo, grade, legenda e animação de entrada."""

    def __init__(self, title: str = "", y_zero_line: bool = False, fill: bool = False, parent=None):
        super().__init__(parent)
        self.title = title
        self.series: List[Tuple[str, str, List[float]]] = []
        self.x_marks: List[Tuple[int, str]] = []
        self.y_zero_line = y_zero_line
        self.fill = fill
        self.setMinimumHeight(200)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._reveal = 1.0
        self._anim = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=700)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._set_reveal)
        ThemeManager.instance().changed.connect(lambda _: self.update())

    def _set_reveal(self, v) -> None:
        self._reveal = float(v)
        self.update()

    def set_data(self, series: List[Tuple[str, str, Sequence[float]]],
                 x_marks: Optional[List[Tuple[int, str]]] = None, animate: bool = True) -> None:
        self.series = [(n, c, list(v)) for n, c, v in series]
        self.x_marks = x_marks or []
        if animate:
            self._anim.stop()
            self._anim.start()
        else:
            self._reveal = 1.0
        self.update()

    def paintEvent(self, e):  # noqa: N802
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        p = palette()
        f = QFont(self.font()); f.setPixelSize(11)
        qp.setFont(f)
        area = QRectF(40, 30, self.width() - 56, self.height() - 58)
        values = [v for _, _, s in self.series for v in s]
        if not values:
            qp.setPen(QColor(p.text_faint))
            qp.drawText(self.rect(), Qt.AlignCenter, "Sem dados ainda")
            return
        lo, hi = min(values + [0]), max(values + [1])
        if self.y_zero_line:
            m = max(abs(lo), abs(hi), 0.1)
            lo, hi = -m, m
        span = (hi - lo) or 1
        n = max(len(s) for _, _, s in self.series)
        # grade
        for i in range(5):
            y = area.top() + area.height() * i / 4
            qp.setPen(QPen(QColor(p.border), 1, Qt.DashLine if i not in (0, 4) else Qt.SolidLine))
            qp.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
            val = hi - span * i / 4
            qp.setPen(QColor(p.text_faint))
            txt = f"{val:.0f}" if span > 4 else f"{val:+.1f}"
            qp.drawText(QRectF(0, y - 8, 34, 16), Qt.AlignRight | Qt.AlignVCenter, txt)
        for idx, lab in self.x_marks:
            x = area.left() + area.width() * idx / max(1, n - 1)
            qp.setPen(QPen(QColor(p.border), 1, Qt.DotLine))
            qp.drawLine(QPointF(x, area.top()), QPointF(x, area.bottom()))
            qp.setPen(QColor(p.text_faint))
            qp.drawText(QRectF(x - 30, area.bottom() + 4, 60, 16), Qt.AlignCenter, lab)
        if self.y_zero_line:
            y0 = area.top() + area.height() * (hi - 0) / span
            qp.setPen(QPen(QColor(p.text_muted), 1))
            qp.drawLine(QPointF(area.left(), y0), QPointF(area.right(), y0))
        qp.save()
        qp.setClipRect(QRectF(area.left() - 4, 0, (area.width() + 8) * self._reveal, self.height()))
        for name, color, s in self.series:
            if len(s) < 2:
                continue
            pts = [QPointF(area.left() + area.width() * i / max(1, n - 1),
                           area.top() + area.height() * (hi - v) / span) for i, v in enumerate(s)]
            path = QPainterPath(pts[0])
            for pt in pts[1:]:
                path.lineTo(pt)
            if self.fill:
                fill = QPainterPath(path)
                base_y = area.top() + area.height() * (hi - 0) / span if self.y_zero_line else area.bottom()
                fill.lineTo(pts[-1].x(), base_y)
                fill.lineTo(pts[0].x(), base_y)
                grad = QLinearGradient(0, area.top(), 0, area.bottom())
                c1 = QColor(color); c1.setAlpha(90)
                c2 = QColor(color); c2.setAlpha(0)
                grad.setColorAt(0, c1); grad.setColorAt(1, c2)
                qp.fillPath(fill, grad)
            qp.setPen(QPen(QColor(color), 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            qp.setBrush(Qt.NoBrush)
            qp.drawPath(path)
        qp.restore()
        # legenda
        x = area.left()
        for name, color, _ in self.series:
            qp.setPen(Qt.NoPen); qp.setBrush(QColor(color))
            qp.drawRoundedRect(QRectF(x, 8, 12, 12), 3, 3)
            qp.setPen(QColor(p.text_muted))
            qp.drawText(QRectF(x + 18, 4, 160, 20), Qt.AlignLeft | Qt.AlignVCenter, name)
            x += 26 + qp.fontMetrics().horizontalAdvance(name)
        qp.end()


class RadarChart(QWidget):
    """Gráfico radar de atributos (0-99) com comparação opcional."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.axes: List[str] = []
        self.values: List[float] = []
        self.compare: Optional[List[float]] = None
        self.color = "#E67E22"
        self.setMinimumSize(260, 260)
        self._anim_values: List[float] = []
        self._anim = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=350)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._from: List[float] = []
        self._k = 1.0
        self._anim.valueChanged.connect(self._step)
        ThemeManager.instance().changed.connect(lambda _: self.update())

    def _step(self, v) -> None:
        self._k = float(v)
        self.update()

    def set_data(self, axes: List[str], values: List[float], color: str = "#E67E22",
                 compare: Optional[List[float]] = None, animate: bool = True) -> None:
        self._from = self._current() if len(self._current()) == len(values) else [0.0] * len(values)
        self.axes, self.values, self.color, self.compare = axes, list(values), color, compare
        if animate:
            self._k = 0.0
            self._anim.stop(); self._anim.start()
        else:
            self._k = 1.0
            self.update()

    def _current(self) -> List[float]:
        if not self.values:
            return []
        if not self._from or len(self._from) != len(self.values):
            return list(self.values)
        return [a + (b - a) * self._k for a, b in zip(self._from, self.values)]

    def paintEvent(self, e):  # noqa: N802
        if not self.axes:
            return
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        p = palette()
        c = QPointF(self.width() / 2, self.height() / 2)
        R = min(self.width(), self.height()) / 2 - 42
        n = len(self.axes)

        def pt(i, v):
            a = -math.pi / 2 + 2 * math.pi * i / n
            return QPointF(c.x() + math.cos(a) * R * v / 100, c.y() + math.sin(a) * R * v / 100)

        for ring in (25, 50, 75, 100):
            poly = QPolygonF([pt(i, ring) for i in range(n)])
            qp.setPen(QPen(QColor(p.border), 1))
            qp.setBrush(Qt.NoBrush)
            qp.drawPolygon(poly)
        f = QFont(self.font()); f.setPixelSize(11); f.setWeight(QFont.DemiBold)
        qp.setFont(f)
        cur = self._current()
        for i, name in enumerate(self.axes):
            qp.setPen(QPen(QColor(p.border), 1))
            qp.drawLine(c, pt(i, 100))
            lp = pt(i, 122)
            qp.setPen(QColor(p.text_muted))
            qp.drawText(QRectF(lp.x() - 50, lp.y() - 10, 100, 20), Qt.AlignCenter, f"{name} {int(round(cur[i]))}")
        if self.compare:
            poly = QPolygonF([pt(i, v) for i, v in enumerate(self.compare)])
            qp.setPen(QPen(QColor(p.text_faint), 1.5, Qt.DashLine))
            qp.setBrush(Qt.NoBrush)
            qp.drawPolygon(poly)
        poly = QPolygonF([pt(i, v) for i, v in enumerate(cur)])
        col = QColor(self.color)
        fill = QColor(col); fill.setAlpha(80)
        qp.setPen(QPen(col, 2.2))
        qp.setBrush(fill)
        qp.drawPolygon(poly)
        qp.setBrush(col)
        for i, v in enumerate(cur):
            qp.drawEllipse(pt(i, v), 3.2, 3.2)
        qp.end()
