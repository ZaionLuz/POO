"""Componentes base reutilizáveis: cards, títulos, botões animados, badges de time."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import (Property, QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt,
                            QVariantAnimation, Signal)
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from ..theme.manager import ThemeManager, palette
from ..theme.tokens import FONT_DISPLAY, SP2, SP3, SP4
from .icons import icon, qsize


def label(text: str = "", obj: str = "", wrap: bool = False) -> QLabel:
    lb = QLabel(text)
    if obj:
        lb.setObjectName(obj)
    lb.setWordWrap(wrap)
    return lb


def hbox(*widgets, spacing: int = SP2, margins=(0, 0, 0, 0)) -> QHBoxLayout:
    lay = QHBoxLayout()
    lay.setSpacing(spacing)
    lay.setContentsMargins(*margins)
    for w in widgets:
        if w is None:
            lay.addStretch(1)
        elif isinstance(w, int):
            lay.addSpacing(w)
        elif isinstance(w, (QHBoxLayout, QVBoxLayout)):
            lay.addLayout(w)
        else:
            lay.addWidget(w)
    return lay


def vbox(*widgets, spacing: int = SP2, margins=(0, 0, 0, 0)) -> QVBoxLayout:
    lay = QVBoxLayout()
    lay.setSpacing(spacing)
    lay.setContentsMargins(*margins)
    for w in widgets:
        if w is None:
            lay.addStretch(1)
        elif isinstance(w, int):
            lay.addSpacing(w)
        elif isinstance(w, (QHBoxLayout, QVBoxLayout)):
            lay.addLayout(w)
        else:
            lay.addWidget(w)
    return lay


def shadow(widget: QWidget, blur: int = 28, y: int = 6, alpha: int = 70) -> None:
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(blur)
    eff.setOffset(0, y)
    eff.setColor(QColor(0, 0, 0, alpha))
    widget.setGraphicsEffect(eff)


class Card(QFrame):
    """Superfície com borda arredondada e título opcional."""

    def __init__(self, title: str = "", subtitle: str = "", hoverable: bool = False,
                 padding: int = SP4, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("Card")
        if hoverable:
            self.setProperty("hover", "true")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(padding, padding, padding, padding)
        self.body.setSpacing(SP3)
        if title:
            head = QHBoxLayout()
            col = QVBoxLayout()
            col.setSpacing(2)
            col.addWidget(label(title, "H3"))
            if subtitle:
                col.addWidget(label(subtitle, "Faint"))
            head.addLayout(col)
            head.addStretch(1)
            self.header_right = QHBoxLayout()
            head.addLayout(self.header_right)
            self.body.addLayout(head)

    def add(self, w) -> None:
        if isinstance(w, (QHBoxLayout, QVBoxLayout)):
            self.body.addLayout(w)
        else:
            self.body.addWidget(w)


class PageHeader(QWidget):
    def __init__(self, title: str, subtitle: str = "", parent=None):
        super().__init__(parent)
        self.title = label(title, "H1")
        self.subtitle = label(subtitle, "Muted")
        self.actions = QHBoxLayout()
        self.actions.setSpacing(SP2)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addLayout(vbox(self.title, self.subtitle, spacing=2))
        lay.addStretch(1)
        lay.addLayout(self.actions)


class IconButton(QPushButton):
    """Botão com ícone SVG que acompanha o tema e leve animação de 'lift' no hover."""

    def __init__(self, text: str = "", icon_name: str = "", kind: str = "", size: int = 16,
                 parent: Optional[QWidget] = None):
        super().__init__(text, parent)
        self._icon_name, self._icon_size, self._kind = icon_name, size, kind
        if kind:
            self.setObjectName(kind)
        self.setCursor(Qt.PointingHandCursor)
        self._lift = 0.0
        self._anim = QPropertyAnimation(self, b"lift", self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        ThemeManager.instance().changed.connect(lambda _: self._refresh_icon())
        self._refresh_icon()

    def set_icon_name(self, name: str) -> None:
        self._icon_name = name
        self._refresh_icon()

    def _refresh_icon(self) -> None:
        if not self._icon_name:
            return
        p = palette()
        color = "#FFFFFF" if self._kind == "Primary" else p.text
        if self._kind == "Ghost":
            color = p.text_muted
        self.setIcon(icon(self._icon_name, color, self._icon_size))
        self.setIconSize(qsize(self._icon_size))

    def _get_lift(self) -> float:
        return self._lift

    def _set_lift(self, v: float) -> None:
        self._lift = v
        m = int(round(v))
        self.setContentsMargins(0, 0, 0, m)
        self.update()

    lift = Property(float, _get_lift, _set_lift)

    def enterEvent(self, e):  # noqa: N802
        self._anim.stop()
        self._anim.setEndValue(1.0)
        self._anim.start()
        super().enterEvent(e)

    def leaveEvent(self, e):  # noqa: N802
        self._anim.stop()
        self._anim.setEndValue(0.0)
        self._anim.start()
        super().leaveEvent(e)


class MenuButton(QPushButton):
    """Botão grande do menu principal com ícone, título, descrição e brilho animado no hover."""

    def __init__(self, title: str, description: str, icon_name: str, parent=None):
        super().__init__(parent)
        self.setObjectName("MenuButton")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(78)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._title, self._desc, self._icon = title, description, icon_name
        self._glow = 0.0
        self._anim = QVariantAnimation(self, duration=180, easingCurve=QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)

    def _on_anim(self, v) -> None:
        self._glow = float(v)
        self.update()

    def enterEvent(self, e):  # noqa: N802
        self._anim.stop(); self._anim.setStartValue(self._glow); self._anim.setEndValue(1.0); self._anim.start()
        super().enterEvent(e)

    def leaveEvent(self, e):  # noqa: N802
        self._anim.stop(); self._anim.setStartValue(self._glow); self._anim.setEndValue(0.0); self._anim.start()
        super().leaveEvent(e)

    def paintEvent(self, e):  # noqa: N802
        super().paintEvent(e)
        p = palette()
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        r = self.rect().adjusted(1, 1, -1, -1)
        if self._glow > 0:
            grad = QLinearGradient(r.topLeft(), r.topRight())
            c = QColor(p.accent); c.setAlphaF(0.18 * self._glow)
            grad.setColorAt(0, c); grad.setColorAt(1, QColor(0, 0, 0, 0))
            path = QPainterPath(); path.addRoundedRect(QRectF(r), 16, 16)
            qp.fillPath(path, grad)
        # ícone em "chip"
        chip = QRectF(r.left() + 20, r.center().y() - 20, 40, 40)
        qp.setPen(Qt.NoPen)
        c = QColor(p.accent); c.setAlphaF(0.15 + 0.2 * self._glow)
        qp.setBrush(c)
        qp.drawRoundedRect(chip, 12, 12)
        from .icons import pixmap
        qp.drawPixmap(int(chip.x() + 10), int(chip.y() + 10), pixmap(self._icon, p.accent, 20))
        x = int(chip.right() + 16 + 4 * self._glow)
        f = QFont(FONT_DISPLAY, 13); f.setWeight(QFont.DemiBold)
        qp.setFont(f); qp.setPen(QColor(p.text))
        qp.drawText(x, int(r.center().y() - 2), self._title)
        f2 = QFont(self.font()); f2.setPointSize(9); f2.setWeight(QFont.Normal)
        qp.setFont(f2); qp.setPen(QColor(p.text_muted))
        qp.drawText(x, int(r.center().y() + 16), self._desc)
        # seta
        arrow_x = int(r.right() - 36 + 6 * self._glow)
        qp.drawPixmap(arrow_x, int(r.center().y() - 9), pixmap("chevrons-right", p.text_faint if self._glow < .5 else p.accent, 18))
        qp.end()

    def sizeHint(self):  # noqa: N802
        return QSize(360, 78)


class TeamBadge(QWidget):
    """Escudo do time desenhado com as cores do banco (primária/secundária) e a sigla."""

    def __init__(self, abbr: str = "", primary: str = "#E67E22", secondary: str = "#FFFFFF",
                 size: int = 40, parent=None):
        super().__init__(parent)
        self.abbr, self.primary, self.secondary = abbr, primary, secondary
        self.setFixedSize(size, size)

    def set_team(self, abbr: str, primary: str, secondary: str) -> None:
        self.abbr, self.primary, self.secondary = abbr, primary, secondary
        self.update()

    def paintEvent(self, e):  # noqa: N802
        paint_badge(QPainter(self), QRectF(self.rect()), self.abbr, self.primary, self.secondary)


def readable_on(color: str) -> QColor:
    c = QColor(color)
    lum = 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
    return QColor("#111111") if lum > 160 else QColor("#FFFFFF")


def team_accent(primary: str, secondary: str) -> str:
    """Escolhe uma cor de destaque visível em fundo escuro (para times com cor primária preta)."""
    c = QColor(primary)
    if 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue() < 40:
        return secondary
    return primary


def paint_badge(qp: QPainter, rect: QRectF, abbr: str, primary: str, secondary: str, end: bool = True) -> None:
    qp.setRenderHint(QPainter.Antialiasing)
    r = rect.adjusted(1, 1, -1, -1)
    w, h = r.width(), r.height()
    path = QPainterPath()
    path.moveTo(r.center().x(), r.top())
    path.cubicTo(r.left() + w * 0.55, r.top() + h * 0.08, r.left() + w * 0.12, r.top() + h * 0.1, r.left() + w * 0.08, r.top() + h * 0.16)
    path.lineTo(r.left() + w * 0.08, r.top() + h * 0.52)
    path.cubicTo(r.left() + w * 0.1, r.top() + h * 0.78, r.left() + w * 0.35, r.top() + h * 0.9, r.center().x(), r.bottom())
    path.cubicTo(r.left() + w * 0.65, r.top() + h * 0.9, r.left() + w * 0.9, r.top() + h * 0.78, r.left() + w * 0.92, r.top() + h * 0.52)
    path.lineTo(r.left() + w * 0.92, r.top() + h * 0.16)
    path.cubicTo(r.left() + w * 0.88, r.top() + h * 0.1, r.left() + w * 0.45, r.top() + h * 0.08, r.center().x(), r.top())
    grad = QLinearGradient(r.topLeft(), r.bottomRight())
    base = QColor(primary)
    grad.setColorAt(0, base.lighter(125))
    grad.setColorAt(1, base.darker(130))
    qp.fillPath(path, grad)
    qp.setPen(QPen(QColor(secondary), max(1.5, w * 0.05)))
    qp.drawPath(path)
    f = QFont(FONT_DISPLAY)
    f.setPixelSize(max(8, int(h * 0.3)))
    f.setWeight(QFont.Bold)
    qp.setFont(f)
    qp.setPen(QColor(secondary) if QColor(secondary) != QColor(primary) else readable_on(primary))
    qp.drawText(r.adjusted(0, -h * 0.04, 0, 0), Qt.AlignCenter, abbr)
    if end:
        qp.end()


class StatTile(QFrame):
    """KPI: rótulo, valor grande e detalhe."""

    def __init__(self, title: str, value: str = "-", detail: str = "", icon_name: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(SP3 + 4, SP3, SP3 + 4, SP3)
        lay.setSpacing(4)
        top = QHBoxLayout()
        self.title = label(title.upper(), "Overline")
        top.addWidget(self.title)
        top.addStretch(1)
        if icon_name:
            self.ic = QLabel()
            from .icons import pixmap
            self.ic.setPixmap(pixmap(icon_name, palette().accent, 16))
            top.addWidget(self.ic)
        lay.addLayout(top)
        self.value = label(value, "StatValue")
        self.detail = label(detail, "Faint")
        lay.addWidget(self.value)
        lay.addWidget(self.detail)

    def set(self, value: str, detail: str = "") -> None:
        self.value.setText(value)
        self.detail.setText(detail)


class Divider(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Divider")
        self.setFrameShape(QFrame.NoFrame)


class Segmented(QWidget):
    """Controle segmentado (ex.: 1x/2x/4x/Instantâneo)."""
    changed = Signal(int)

    def __init__(self, options: list[str], current: int = 0, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.buttons = []
        for i, text in enumerate(options):
            b = QPushButton(text)
            b.setObjectName("Segment")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, i=i: self.set_current(i, emit=True))
            radius = "border-top-left-radius:8px;border-bottom-left-radius:8px;" if i == 0 else ""
            if i == len(options) - 1:
                radius += "border-top-right-radius:8px;border-bottom-right-radius:8px;"
            if radius:
                b.setStyleSheet(radius)
            lay.addWidget(b)
            self.buttons.append(b)
        self.set_current(current)

    def set_current(self, i: int, emit: bool = False) -> None:
        for j, b in enumerate(self.buttons):
            b.setChecked(j == i)
        self.current = i
        if emit:
            self.changed.emit(i)
