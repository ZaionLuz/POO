"""Placar estilo transmissão de TV e barra de momentum animada."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..theme.manager import ThemeManager, palette
from ..theme.tokens import FONT_DISPLAY
from .common import paint_badge, readable_on, team_accent


class AnimatedValue:
    """Interpola um valor numérico com QVariantAnimation (contagem do placar, barras)."""

    def __init__(self, owner: QWidget, duration: int = 450, curve=QEasingCurve.OutCubic):
        self.value = 0.0
        self.target = 0.0
        self._anim = QVariantAnimation(owner)
        self._anim.setDuration(duration)
        self._anim.setEasingCurve(curve)
        self._anim.valueChanged.connect(self._set)
        self._owner = owner

    def _set(self, v) -> None:
        self.value = float(v)
        self._owner.update()

    def animate_to(self, target: float, instant: bool = False) -> None:
        self.target = float(target)
        self._anim.stop()
        if instant:
            self._set(target)
            return
        self._anim.setStartValue(self.value)
        self._anim.setEndValue(float(target))
        self._anim.start()


class Scoreboard(QWidget):
    """Barra de placar: escudos, nomes, placar com contagem, quarto, relógio, posse e shot clock."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(92)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.home = {"abbr": "CASA", "name": "", "color": "#E67E22", "sec": "#FFFFFF", "timeouts": 6}
        self.away = {"abbr": "FORA", "name": "", "color": "#3498DB", "sec": "#FFFFFF", "timeouts": 6}
        self.home_score = AnimatedValue(self)
        self.away_score = AnimatedValue(self)
        self.quarter = 1
        self.clock = "12:00"
        self.shot_clock = 24
        self.home_possession = True
        self.status = ""
        ThemeManager.instance().changed.connect(lambda _: self.update())

    def sizeHint(self):  # noqa: N802
        from PySide6.QtCore import QSize
        return QSize(900, 92)

    def set_teams(self, home: dict, away: dict) -> None:
        self.home.update(home)
        self.away.update(away)
        self.update()

    def set_state(self, home_score: int, away_score: int, quarter: int, clock: str,
                  home_possession: bool, home_timeouts: int = 6, away_timeouts: int = 6,
                  status: str = "", instant: bool = False) -> None:
        if int(self.home_score.target) != home_score:
            self.home_score.animate_to(home_score, instant)
        if int(self.away_score.target) != away_score:
            self.away_score.animate_to(away_score, instant)
        self.quarter, self.clock, self.home_possession = quarter, clock, home_possession
        self.home["timeouts"], self.away["timeouts"] = home_timeouts, away_timeouts
        self.status = status
        self.update()

    def paintEvent(self, e):  # noqa: N802
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        p = palette()
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        bg = QPainterPath()
        bg.addRoundedRect(r, 16, 16)
        qp.fillPath(bg, QColor("#0B0C16"))
        qp.save()
        qp.setClipPath(bg)

        w = r.width()
        center_w = min(220.0, w * 0.24)
        side_w = (w - center_w) / 2
        for i, team in enumerate((self.away, self.home)):
            x = r.left() + (0 if i == 0 else side_w + center_w)
            band = QRectF(x, r.top(), side_w, r.height())
            grad = QLinearGradient(band.topLeft(), band.topRight())
            c = QColor(team["color"])
            if i == 0:
                grad.setColorAt(0, c.darker(140)); grad.setColorAt(1, c.lighter(105))
            else:
                grad.setColorAt(0, c.lighter(105)); grad.setColorAt(1, c.darker(140))
            qp.fillRect(band, grad)
            # faixa de cor secundária
            stripe = QRectF(band.left(), band.bottom() - 5, band.width(), 5)
            qp.fillRect(stripe, QColor(team["sec"]))
            fg = readable_on(team["color"])
            badge_size = min(56.0, r.height() - 26)
            score_w = 96
            if i == 0:
                badge = QRectF(band.left() + 18, band.center().y() - badge_size / 2 - 2, badge_size, badge_size)
                name_rect = QRectF(badge.right() + 14, band.top() + 14, band.width() - badge_size - score_w - 50, 40)
                score_rect = QRectF(band.right() - score_w - 12, band.top(), score_w, band.height() - 6)
            else:
                badge = QRectF(band.right() - 18 - badge_size, band.center().y() - badge_size / 2 - 2, badge_size, badge_size)
                name_rect = QRectF(band.left() + score_w + 24, band.top() + 14, band.width() - badge_size - score_w - 50, 40)
                score_rect = QRectF(band.left() + 12, band.top(), score_w, band.height() - 6)
            paint_badge(qp, badge, team["abbr"], team["color"], team["sec"], end=False)
            qp.setRenderHint(QPainter.Antialiasing)
            align = (Qt.AlignLeft if i == 0 else Qt.AlignRight) | Qt.AlignVCenter
            f = QFont(FONT_DISPLAY); f.setPixelSize(22); f.setWeight(QFont.Bold)
            qp.setFont(f); qp.setPen(fg)
            qp.drawText(name_rect.adjusted(0, -6, 0, -6), align, team["abbr"])
            f2 = QFont(self.font()); f2.setPixelSize(11); f2.setWeight(QFont.Medium)
            qp.setFont(f2)
            sub = QColor(fg); sub.setAlpha(190); qp.setPen(sub)
            qp.drawText(name_rect.adjusted(0, 22, 0, 22), align, team.get("name", ""))
            # timeouts (pontinhos)
            dots_y = name_rect.bottom() + 16
            for k in range(6):
                dx = (name_rect.left() + k * 10) if i == 0 else (name_rect.right() - 6 - k * 10)
                col = QColor(fg); col.setAlpha(230 if k < team["timeouts"] else 60)
                qp.setPen(Qt.NoPen); qp.setBrush(col)
                qp.drawRoundedRect(QRectF(dx, dots_y, 7, 3), 1.5, 1.5)
            # placar
            value = (self.away_score if i == 0 else self.home_score).value
            f3 = QFont(FONT_DISPLAY); f3.setPixelSize(44); f3.setWeight(QFont.Bold)
            qp.setFont(f3); qp.setPen(fg)
            qp.drawText(score_rect, Qt.AlignCenter, str(int(round(value))))
            # posse
            has_ball = (i == 1) == self.home_possession
            if has_ball and self.status != "FINAL":
                tri = QPainterPath()
                cx = score_rect.right() + 4 if i == 0 else score_rect.left() - 4
                cy = band.center().y()
                if i == 0:
                    tri.moveTo(cx, cy - 7); tri.lineTo(cx + 9, cy); tri.lineTo(cx, cy + 7)
                else:
                    tri.moveTo(cx, cy - 7); tri.lineTo(cx - 9, cy); tri.lineTo(cx, cy + 7)
                qp.fillPath(tri, QColor(p.gold))

        # bloco central
        cbox = QRectF(r.left() + side_w, r.top(), center_w, r.height())
        qp.fillRect(cbox, QColor("#11131F"))
        q_label = self.status or (f"{self.quarter}º QUARTO" if self.quarter <= 4 else f"PRORROG. {self.quarter - 4}")
        f = QFont(self.font()); f.setPixelSize(11); f.setWeight(QFont.Bold); f.setLetterSpacing(QFont.AbsoluteSpacing, 1.5)
        qp.setFont(f); qp.setPen(QColor(p.gold))
        qp.drawText(QRectF(cbox.left(), cbox.top() + 10, cbox.width(), 18), Qt.AlignCenter, q_label)
        f2 = QFont(FONT_DISPLAY); f2.setPixelSize(32); f2.setWeight(QFont.Bold)
        qp.setFont(f2); qp.setPen(QColor("#FFFFFF"))
        qp.drawText(QRectF(cbox.left(), cbox.top() + 26, cbox.width(), 38), Qt.AlignCenter, self.clock)
        # shot clock
        sc = QRectF(cbox.center().x() - 22, cbox.bottom() - 26, 44, 18)
        qp.setPen(Qt.NoPen); qp.setBrush(QColor("#2A1A0A"))
        qp.drawRoundedRect(sc, 5, 5)
        f3 = QFont(FONT_DISPLAY); f3.setPixelSize(13); f3.setWeight(QFont.Bold)
        qp.setFont(f3); qp.setPen(QColor("#FF8A3D"))
        qp.drawText(sc, Qt.AlignCenter, f"{int(self.shot_clock):02d}")
        qp.restore()
        qp.setPen(QPen(QColor(255, 255, 255, 25), 1))
        qp.setBrush(Qt.NoBrush)
        qp.drawPath(bg)
        qp.end()


class MomentumBar(QWidget):
    """Barra de momentum (-1 fora ... +1 casa) com animação suave."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(34)
        self.value = AnimatedValue(self, 600)
        self.home_color, self.away_color = "#E67E22", "#3498DB"
        self.home_abbr, self.away_abbr = "CASA", "FORA"
        ThemeManager.instance().changed.connect(lambda _: self.update())

    def set_teams(self, home_abbr, home_color, away_abbr, away_color):
        self.home_abbr, self.away_abbr = home_abbr, away_abbr
        self.home_color, self.away_color = home_color, away_color
        self.update()

    def set_value(self, v: float, instant: bool = False) -> None:
        self.value.animate_to(max(-1.0, min(1.0, v)), instant)

    def paintEvent(self, e):  # noqa: N802
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        p = palette()
        f = QFont(self.font()); f.setPixelSize(11); f.setWeight(QFont.Bold)
        qp.setFont(f)
        label_w = 46
        bar = QRectF(label_w, 12, self.width() - 2 * label_w, 10)
        qp.setPen(QColor(p.text_muted))
        qp.drawText(QRectF(0, 0, label_w - 6, 34), Qt.AlignRight | Qt.AlignVCenter, self.away_abbr)
        qp.drawText(QRectF(self.width() - label_w + 6, 0, label_w, 34), Qt.AlignLeft | Qt.AlignVCenter, self.home_abbr)
        qp.setPen(Qt.NoPen)
        qp.setBrush(QColor(p.border))
        qp.drawRoundedRect(bar, 5, 5)
        v = self.value.value
        mid = bar.center().x()
        width = bar.width() / 2 * abs(v)
        if v >= 0:
            fill = QRectF(mid, bar.top(), width, bar.height()); color = QColor(self.home_color)
        else:
            fill = QRectF(mid - width, bar.top(), width, bar.height()); color = QColor(self.away_color)
        grad = QLinearGradient(fill.topLeft(), fill.topRight())
        grad.setColorAt(0, color.lighter(120) if v < 0 else color)
        grad.setColorAt(1, color if v < 0 else color.lighter(120))
        qp.setBrush(grad)
        qp.drawRoundedRect(fill, 5, 5)
        qp.setBrush(QColor(p.text))
        qp.drawRoundedRect(QRectF(mid - 1.5, bar.top() - 4, 3, bar.height() + 8), 1.5, 1.5)
        # indicador
        knob_x = mid + bar.width() / 2 * v
        qp.setBrush(QColor("#FFFFFF"))
        qp.setPen(QPen(color, 2))
        qp.drawEllipse(QRectF(knob_x - 7, bar.center().y() - 7, 14, 14))
        qp.end()
