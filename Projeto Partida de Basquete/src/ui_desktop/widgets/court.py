"""Quadra 2D: meia-quadra em escala oficial (pés), jogadores animados, bola e shot chart.

Coordenadas do mundo (pés): x de -25 a 25 (lateral), y de 0 (linha de fundo) a 47 (meio).
O aro fica em (0, 5.25). A tabela fica em y = 4.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation, Signal
from PySide6.QtGui import (QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen,
                           QRadialGradient)
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..theme.manager import ThemeManager, palette
from ..theme.tokens import FONT_DISPLAY

COURT_W, COURT_H = 50.0, 47.0
RIM = QPointF(0, 5.25)
LANE_W, FT_Y, FT_R = 16.0, 19.0, 6.0
THREE_R, CORNER_X = 23.75, 22.0
CORNER_Y = RIM.y() + math.sqrt(THREE_R ** 2 - CORNER_X ** 2)

# Posições de ataque (5 vagas) e para onde cada uma "abre" quando não está com a bola
OFFENSE_SPOTS = [(0.0, 29.0), (-17.0, 21.0), (17.0, 21.0), (-6.5, 9.0), (6.5, 11.5)]
POS_SLOT = {"PG": 0, "SG": 1, "SF": 2, "PF": 4, "C": 3}


def lerp(a: QPointF, b: QPointF, t: float) -> QPointF:
    return QPointF(a.x() + (b.x() - a.x()) * t, a.y() + (b.y() - a.y()) * t)


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def phase(t: float, start: float, end: float) -> float:
    return ease((t - start) / (end - start)) if end > start else 1.0


@dataclass
class Token:
    name: str
    number: int
    home: bool
    position: str = "SF"
    pos: QPointF = field(default_factory=lambda: QPointF(0, 30))
    start: QPointF = field(default_factory=lambda: QPointF(0, 30))
    target: QPointF = field(default_factory=lambda: QPointF(0, 30))


@dataclass
class ShotMark:
    x: float
    y: float
    made: bool
    home: bool
    points: int = 2
    age: int = 0


class CourtWidget(QWidget):
    """Modo 'live' (partida animada) e modo 'chart' (shot chart / mapa de calor)."""

    play_animation_finished = Signal()

    def __init__(self, mode: str = "live", parent=None):
        super().__init__(parent)
        self.mode = mode
        self.heatmap = False
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(360, 320)
        self.home_color, self.home_sec = "#E67E22", "#FFFFFF"
        self.away_color, self.away_sec = "#3498DB", "#FFFFFF"
        self.home_abbr, self.away_abbr = "", ""
        self.tokens: Dict[str, Token] = {}
        self.marks: List[ShotMark] = []
        self.chart_filter: Optional[bool] = None  # None=ambos, True=casa, False=fora

        # estado da animação
        self._t = 1.0
        self._play: Optional[dict] = None
        self._ball = QPointF(0, 30)
        self._ball_h = 0.0  # "altura" da bola (arremesso)
        self._ball_owner: Optional[str] = None
        self._trail: List[Tuple[QPointF, float]] = []
        self._flash: Optional[Tuple[QPointF, bool, float]] = None
        self._banner: str = ""
        self._anim = QVariantAnimation(self)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Linear)
        self._anim.valueChanged.connect(self._tick)
        self._anim.finished.connect(self._on_finished)
        ThemeManager.instance().changed.connect(lambda _: self.update())

    # ------------------------------------------------------------------ API
    def set_teams(self, home_abbr, home_color, home_sec, away_abbr, away_color, away_sec) -> None:
        self.home_abbr, self.home_color, self.home_sec = home_abbr, home_color, home_sec
        self.away_abbr, self.away_color, self.away_sec = away_abbr, away_color, away_sec
        self.update()

    def set_lineups(self, home: List[Tuple[str, int, str]], away: List[Tuple[str, int, str]],
                    offense_home: bool = True) -> None:
        """Define os 10 em quadra. Mantém posição de quem já estava."""
        new: Dict[str, Token] = {}
        for players, is_home in ((home, True), (away, False)):
            for name, number, pos in players:
                key = f"{'H' if is_home else 'A'}:{name}"
                tok = self.tokens.get(key) or Token(name, number, is_home, pos)
                tok.number, tok.position = number, pos
                new[key] = tok
        fresh = [k for k in new if k not in self.tokens]
        self.tokens = new
        self._layout_formation(offense_home)
        for k in fresh:
            self.tokens[k].pos = QPointF(self.tokens[k].target)
        for t in self.tokens.values():
            t.start = QPointF(t.pos)
        self.update()

    def clear_marks(self) -> None:
        self.marks.clear()
        self.update()

    def set_marks(self, marks: List[ShotMark]) -> None:
        self.marks = list(marks)
        self.update()

    def animate_play(self, play: dict, duration_ms: int) -> None:
        """Anima uma posse: movimentação, passe, arremesso com trajetória e resultado."""
        self._anim.stop()
        self._play = play
        self._trail = []
        self._flash = None
        offense_home = play.get("offense_home", True)
        self._layout_formation(offense_home)
        for t in self.tokens.values():
            t.start = QPointF(t.pos)
        shooter = self._token_for(play.get("shooter"), offense_home)
        if shooter and play.get("x") is not None:
            shooter.target = QPointF(play["x"], play["y"])
            self._place_defender(play, offense_home, shooter.target)
        passer = self._token_for(play.get("assist"), offense_home) or self._handler(offense_home)
        self._ball_owner = passer.name if passer else (shooter.name if shooter else None)
        self._banner = self._banner_for(play)
        if duration_ms <= 0:
            self._tick(1.0)
            self._on_finished()
            return
        self._anim.setDuration(duration_ms)
        self._anim.start()

    def finish_now(self) -> None:
        if self._anim.state() == QVariantAnimation.Running:
            self._anim.stop()
            self._tick(1.0)
            self._on_finished()

    @property
    def animating(self) -> bool:
        return self._anim.state() == QVariantAnimation.Running

    # ------------------------------------------------------------ internals
    def _token_for(self, name: Optional[str], home: bool) -> Optional[Token]:
        if not name:
            return None
        return self.tokens.get(f"{'H' if home else 'A'}:{name}")

    def _handler(self, home: bool) -> Optional[Token]:
        team = [t for t in self.tokens.values() if t.home == home]
        team.sort(key=lambda t: POS_SLOT.get(t.position, 2))
        return team[0] if team else None

    def _layout_formation(self, offense_home: bool) -> None:
        off = [t for t in self.tokens.values() if t.home == offense_home]
        de = [t for t in self.tokens.values() if t.home != offense_home]
        off.sort(key=lambda t: POS_SLOT.get(t.position, 2))
        used = set()
        rnd = random.Random(len(self.marks) * 7 + int(self._t * 100))
        for t in off:
            slot = POS_SLOT.get(t.position, 2)
            while slot in used:
                slot = (slot + 1) % 5
            used.add(slot)
            x, y = OFFENSE_SPOTS[slot]
            t.target = QPointF(x + rnd.uniform(-2.5, 2.5), y + rnd.uniform(-2, 2))
        # cada defensor marca o atacante do mesmo índice, entre ele e o aro
        de.sort(key=lambda t: POS_SLOT.get(t.position, 2))
        for d, o in zip(de, off):
            d.target = self._guard_spot(o.target)

    @staticmethod
    def _guard_spot(man: QPointF) -> QPointF:
        dx, dy = RIM.x() - man.x(), RIM.y() - man.y()
        dist = math.hypot(dx, dy) or 1
        k = min(3.2, dist * 0.35)
        return QPointF(man.x() + dx / dist * k, man.y() + dy / dist * k)

    def _place_defender(self, play: dict, offense_home: bool, spot: QPointF) -> None:
        d = self._token_for(play.get("defender"), not offense_home)
        if d:
            g = self._guard_spot(spot)
            # contestação mais próxima
            d.target = lerp(g, spot, 0.35)

    def _banner_for(self, play: dict) -> str:
        if play.get("blocked"):
            return "TOCO!"
        if play.get("made"):
            if play.get("shot_type") == "dunk":
                return "ENTERRADA!"
            if play.get("points") == 3 or play.get("shot_type") == "three":
                return "BOLA DE 3!"
        return ""

    def _tick(self, v) -> None:
        t = float(v)
        self._t = t
        play = self._play or {}
        offense_home = play.get("offense_home", True)
        move = phase(t, 0.0, 0.45)
        for tok in self.tokens.values():
            tok.pos = lerp(tok.start, tok.target, move)
        shooter = self._token_for(play.get("shooter"), offense_home)
        owner = self._token_for(self._ball_owner, offense_home)
        has_shot = shooter is not None and play.get("x") is not None
        self._ball_h = 0.0
        if not has_shot:
            if owner:
                self._ball = owner.pos + QPointF(0.9, -0.6)
        elif t < 0.40:
            src = owner or shooter
            self._ball = src.pos + QPointF(0.9, -0.6)
        elif t < 0.55:  # passe
            src = owner or shooter
            k = phase(t, 0.40, 0.55)
            self._ball = lerp(src.pos, shooter.pos, k) + QPointF(0.9, -0.6)
        elif t < 0.85:  # arremesso
            k = (t - 0.55) / 0.30
            start = shooter.pos
            if play.get("blocked"):
                end = lerp(start, RIM, 0.25)
                k = min(1.0, k * 1.6)
            else:
                end = RIM
            self._ball = lerp(start, end, k)
            dist = math.hypot(start.x() - end.x(), start.y() - end.y())
            self._ball_h = math.sin(math.pi * k) * (2.5 + dist * 0.28)
            if not self._trail or k - self._trail[-1][1] > 0.04:
                self._trail.append((QPointF(self._ball), k, self._ball_h))
        else:  # resultado
            k = phase(t, 0.85, 1.0)
            if play.get("made"):
                self._ball = RIM + QPointF(0, 0.4 * k)
                self._flash = (QPointF(RIM), True, k)
            else:
                end = QPointF(play.get("x") or 0, play.get("y") or 10)
                bounce = lerp(RIM, QPointF(end.x() * 0.4, 9 + abs(end.x()) * 0.2), k)
                self._ball = bounce
                self._ball_h = math.sin(math.pi * k) * 2.0
                self._flash = (QPointF(end), False, k)
        self.update()

    def _on_finished(self) -> None:
        play = self._play or {}
        if play.get("x") is not None and play.get("shot_type") not in (None, "free_throw"):
            for m in self.marks:
                m.age += 1
            self.marks.append(ShotMark(play["x"], play["y"], bool(play.get("made")),
                                       bool(play.get("offense_home")), play.get("points", 2)))
            self.marks = [m for m in self.marks if m.age < 14] if self.mode == "live" else self.marks
        for t in self.tokens.values():
            t.start = QPointF(t.pos)
        self.play_animation_finished.emit()
        self.update()

    # -------------------------------------------------------------- pintura
    def _transform(self) -> Tuple[float, QPointF]:
        margin = 12
        w, h = self.width() - 2 * margin, self.height() - 2 * margin
        scale = min(w / COURT_W, h / COURT_H)
        ox = margin + (w - COURT_W * scale) / 2 + COURT_W * scale / 2
        oy = margin + (h - COURT_H * scale) / 2
        return scale, QPointF(ox, oy)

    def to_screen(self, p: QPointF) -> QPointF:
        s, o = self._transform()
        return QPointF(o.x() + p.x() * s, o.y() + p.y() * s)

    def paintEvent(self, e):  # noqa: N802
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        s, o = self._transform()
        pal = palette()
        court = QRectF(o.x() - COURT_W / 2 * s, o.y(), COURT_W * s, COURT_H * s)

        # sombra externa + piso de madeira
        qp.setPen(Qt.NoPen)
        qp.setBrush(QColor(0, 0, 0, 60))
        qp.drawRoundedRect(court.adjusted(-6, -6, 6, 10), 14, 14)
        grad = QLinearGradient(court.topLeft(), court.bottomRight())
        grad.setColorAt(0, QColor(pal.court_wood).lighter(108))
        grad.setColorAt(1, QColor(pal.court_wood_dark))
        clip = QPainterPath()
        clip.addRoundedRect(court.adjusted(-4, -4, 4, 4), 10, 10)
        qp.fillPath(clip, grad)
        qp.save()
        qp.setClipPath(clip)
        plank = QPen(QColor(0, 0, 0, 22), 1)
        qp.setPen(plank)
        step = max(6.0, s * 2.2)
        x = court.left()
        i = 0
        while x < court.right():
            qp.drawLine(QPointF(x, court.top() - 4), QPointF(x, court.bottom() + 4))
            # emendas das tábuas
            offs = (i * 37 % 100) / 100 * court.height()
            qp.drawLine(QPointF(x, court.top() + offs), QPointF(x + step, court.top() + offs))
            x += step
            i += 1
        qp.restore()

        def P(x, y):  # noqa: N802
            return QPointF(o.x() + x * s, o.y() + y * s)

        line = QPen(QColor(pal.court_line), max(1.6, s * 0.17))
        line.setCapStyle(Qt.FlatCap)

        # garrafão pintado com a cor do time da casa
        paint_color = QColor(self.home_color if self.home_abbr else pal.court_paint)
        paint_color.setAlpha(215)
        lane = QRectF(P(-LANE_W / 2, 0), P(LANE_W / 2, FT_Y))
        qp.setPen(Qt.NoPen)
        qp.setBrush(paint_color)
        qp.drawRect(lane)

        qp.setPen(line)
        qp.setBrush(Qt.NoBrush)
        qp.drawRect(court)
        qp.drawRect(lane)
        # marcações do garrafão
        for y in (7, 8, 11, 14):
            qp.drawLine(P(-LANE_W / 2 - 0.8, y), P(-LANE_W / 2, y))
            qp.drawLine(P(LANE_W / 2, y), P(LANE_W / 2 + 0.8, y))
        # círculo do lance livre (metade cheia fora do garrafão, metade tracejada dentro)
        ft = QRectF(P(-FT_R, FT_Y - FT_R), P(FT_R, FT_Y + FT_R))
        qp.drawArc(ft, 180 * 16, 180 * 16)
        dash = QPen(line)
        dash.setStyle(Qt.DashLine)
        qp.setPen(dash)
        qp.drawArc(ft, 0, 180 * 16)
        qp.setPen(line)
        # área restrita
        ra = QRectF(P(-4, RIM.y() - 4), P(4, RIM.y() + 4))
        qp.drawArc(ra, 180 * 16, 180 * 16)
        # linha de 3
        qp.drawLine(P(-CORNER_X, 0), P(-CORNER_X, CORNER_Y))
        qp.drawLine(P(CORNER_X, 0), P(CORNER_X, CORNER_Y))
        tr = QRectF(P(-THREE_R, RIM.y() - THREE_R), P(THREE_R, RIM.y() + THREE_R))
        a = math.degrees(math.asin(CORNER_X / THREE_R))
        qp.drawArc(tr, int((270 - a) * 16), int(2 * a * 16))
        # meio-campo e círculo central
        qp.drawLine(P(-25, 47), P(25, 47))
        qp.drawArc(QRectF(P(-6, 41), P(6, 53)), 0, 180 * 16)
        qp.drawArc(QRectF(P(-2, 45), P(2, 49)), 0, 180 * 16)

        # logo do time da casa no centro (marca d'água)
        if self.home_abbr:
            f = QFont(FONT_DISPLAY)
            f.setPixelSize(max(10, int(s * 3.2)))
            f.setWeight(QFont.Bold)
            qp.setFont(f)
            c = QColor(self.home_color)
            c.setAlpha(110)
            qp.setPen(c)
            qp.drawText(QRectF(P(-8, 41.5), P(8, 46.5)), Qt.AlignCenter, self.home_abbr)

        # tabela, aro e rede
        qp.setPen(QPen(QColor("#F4F4F4"), max(2.5, s * 0.35)))
        qp.drawLine(P(-3, 4), P(3, 4))
        qp.setPen(QPen(QColor("#E8E8E8"), max(1.0, s * 0.08)))
        qp.drawLine(P(0, 4), P(0, RIM.y() - 0.75))
        qp.setPen(QPen(QColor("#FF5A1F"), max(1.8, s * 0.2)))
        qp.setBrush(Qt.NoBrush)
        qp.drawEllipse(P(0, RIM.y()), 0.75 * s, 0.75 * s)
        net = QPen(QColor(255, 255, 255, 160), 1)
        qp.setPen(net)
        for k in (-0.5, 0, 0.5):
            qp.drawLine(P(k, RIM.y() + 0.6), P(k * 0.6, RIM.y() + 1.6))

        if self.mode == "chart":
            self._paint_chart(qp, s, P)
        else:
            self._paint_marks(qp, s, P, faded=True)
            self._paint_tokens(qp, s, P)
            self._paint_ball(qp, s, P)
            self._paint_banner(qp, court)
        qp.end()

    def _paint_marks(self, qp, s, P, faded=False):  # noqa: N802
        for m in self.marks:
            if self.chart_filter is not None and m.home != self.chart_filter:
                continue
            alpha = 255 if not faded else max(40, 210 - m.age * 13)
            c = QColor("#2ECC71" if m.made else "#E74C3C")
            c.setAlpha(alpha)
            pt = P(m.x, m.y)
            r = max(3.0, s * 0.55)
            if m.made:
                qp.setPen(QPen(QColor(255, 255, 255, alpha), 1.2))
                qp.setBrush(c)
                qp.drawEllipse(pt, r, r)
            else:
                qp.setPen(QPen(c, max(2.0, s * 0.18), Qt.SolidLine, Qt.RoundCap))
                qp.drawLine(pt + QPointF(-r, -r), pt + QPointF(r, r))
                qp.drawLine(pt + QPointF(-r, r), pt + QPointF(r, -r))

    def _paint_chart(self, qp, s, P):  # noqa: N802
        if not self.heatmap:
            self._paint_marks(qp, s, P)
            return
        cell = 4.0
        bins: Dict[Tuple[int, int], List[int]] = {}
        for m in self.marks:
            if self.chart_filter is not None and m.home != self.chart_filter:
                continue
            key = (int((m.x + 25) // cell), int(m.y // cell))
            b = bins.setdefault(key, [0, 0])
            b[0] += 1
            b[1] += int(m.made)
        if not bins:
            return
        most = max(v[0] for v in bins.values())
        qp.setPen(Qt.NoPen)
        for (bx, by), (att, made) in bins.items():
            pct = made / att
            # frio (azul) -> quente (laranja/vermelho) pelo aproveitamento
            c = QColor.fromHsvF(max(0.0, 0.6 - pct * 0.6), 0.85, 0.95)
            c.setAlphaF(0.25 + 0.6 * att / most)
            x0 = bx * cell - 25
            center = P(x0 + cell / 2, by * cell + cell / 2)
            r = cell * s * 0.62
            grad = QRadialGradient(center, r)
            grad.setColorAt(0, c)
            edge = QColor(c)
            edge.setAlpha(0)
            grad.setColorAt(1, edge)
            qp.setBrush(QBrush(grad))
            qp.drawEllipse(center, r, r)

    def _paint_tokens(self, qp, s, P):  # noqa: N802
        r = max(9.0, s * 1.35)
        f = QFont(FONT_DISPLAY)
        f.setPixelSize(int(r * 0.95))
        f.setWeight(QFont.Bold)
        qp.setFont(f)
        play = self._play or {}
        for tok in sorted(self.tokens.values(), key=lambda t: t.pos.y()):
            pt = P(tok.pos.x(), tok.pos.y())
            color = QColor(self.home_color if tok.home else self.away_color)
            sec = QColor(self.home_sec if tok.home else self.away_sec)
            if tok.home is False and QColor(self.away_color) == QColor(self.home_color):
                color = QColor("#FFFFFF")
            qp.setPen(Qt.NoPen)
            qp.setBrush(QColor(0, 0, 0, 70))
            qp.drawEllipse(pt + QPointF(1.5, 3), r, r * 0.9)
            grad = QRadialGradient(pt - QPointF(r * 0.3, r * 0.3), r * 1.4)
            grad.setColorAt(0, color.lighter(130))
            grad.setColorAt(1, color.darker(115))
            is_shooter = play.get("shooter") == tok.name and play.get("offense_home") == tok.home
            qp.setPen(QPen(QColor("#FFD54A") if is_shooter and self._t < 1 else sec, 2.4 if is_shooter else 1.6))
            qp.setBrush(QBrush(grad))
            qp.drawEllipse(pt, r, r)
            qp.setPen(sec if sec != color else QColor("#FFFFFF"))
            qp.drawText(QRectF(pt.x() - r, pt.y() - r, 2 * r, 2 * r), Qt.AlignCenter, str(tok.number))

    def _paint_ball(self, qp, s, P):  # noqa: N802
        if not self.tokens:
            return
        # trajetória pontilhada
        if self._trail:
            pen = QPen(QColor(255, 255, 255, 170), max(1.2, s * 0.12), Qt.DotLine, Qt.RoundCap)
            qp.setPen(pen)
            path = QPainterPath()
            for i, (pt, _k, h) in enumerate(self._trail):
                sp = P(pt.x(), pt.y() - h)
                path.moveTo(sp) if i == 0 else path.lineTo(sp)
            qp.setBrush(Qt.NoBrush)
            qp.drawPath(path)
        if self._flash:
            pt, made, k = self._flash
            c = QColor("#2ECC71" if made else "#E74C3C")
            c.setAlphaF(max(0.0, 1 - k))
            qp.setPen(QPen(c, 3))
            qp.setBrush(Qt.NoBrush)
            rr = (1.2 + 3.5 * k) * s
            qp.drawEllipse(P(pt.x(), pt.y()), rr, rr)
        br = max(4.5, s * (0.55 + self._ball_h * 0.035))
        ground = P(self._ball.x(), self._ball.y())
        qp.setPen(Qt.NoPen)
        qp.setBrush(QColor(0, 0, 0, 80))
        qp.drawEllipse(ground + QPointF(0, 2), br * 0.9, br * 0.45)
        bp = P(self._ball.x(), self._ball.y() - self._ball_h)
        grad = QRadialGradient(bp - QPointF(br * 0.35, br * 0.35), br * 1.5)
        grad.setColorAt(0, QColor("#FFB066"))
        grad.setColorAt(1, QColor("#C0560F"))
        qp.setBrush(QBrush(grad))
        qp.setPen(QPen(QColor("#3A1A05"), 1))
        qp.drawEllipse(bp, br, br)
        qp.drawLine(bp - QPointF(br, 0), bp + QPointF(br, 0))
        qp.drawLine(bp - QPointF(0, br), bp + QPointF(0, br))

    def _paint_banner(self, qp, court: QRectF) -> None:
        if not self._banner or self._t < 0.82:
            return
        k = phase(self._t, 0.82, 0.92)
        f = QFont(FONT_DISPLAY)
        f.setPixelSize(int(max(18, court.width() * 0.07)))
        f.setWeight(QFont.Black)
        f.setItalic(True)
        qp.setFont(f)
        rect = QRectF(court.left(), court.top() + court.height() * 0.52, court.width(), court.height() * 0.18)
        c = QColor(0, 0, 0, int(150 * k))
        qp.setPen(c)
        qp.drawText(rect.translated(3, 3), Qt.AlignCenter, self._banner)
        gold = QColor("#F39C12")
        gold.setAlphaF(k)
        qp.setPen(gold)
        qp.drawText(rect, Qt.AlignCenter, self._banner)
