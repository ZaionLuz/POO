"""Feed de play-by-play com ícones e destaque para enterradas, bolas de 3 e tocos."""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QStyledItemDelegate

from ..theme.manager import palette
from ..theme.tokens import FONT_DISPLAY
from .icons import pixmap


def classify(play: dict) -> tuple[str, str, bool]:
    """Retorna (ícone, rótulo, destaque)."""
    st = play.get("shot_type")
    if play.get("injury"):
        return "circle-alert", "LESÃO", True
    if play.get("blocked"):
        return "shield", "TOCO", True
    if play.get("made"):
        if st == "dunk":
            return "zap", "ENTERRADA", True
        if st == "three":
            return "flame", "3 PONTOS", True
        if st == "free_throw":
            return "target", "LANCE LIVRE", False
        return "circle-dot", f"+{play.get('points', 2)}", False
    if play.get("kind") == "timeout":
        return "hand", "TEMPO", False
    if play.get("kind") == "sub":
        return "repeat", "SUBST.", False
    if play.get("kind") == "period":
        return "clock", "PERÍODO", True
    if st is None:
        return "repeat", "POSSE", False
    return "x", "ERROU", False


class FeedDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index):  # noqa: N802
        return QSize(option.rect.width(), 58)

    def paint(self, qp: QPainter, option, index):
        play = index.data(Qt.UserRole) or {}
        p = palette()
        qp.save()
        qp.setRenderHint(QPainter.Antialiasing)
        r = QRectF(option.rect).adjusted(4, 3, -6, -3)
        icon_name, tag, big = classify(play)
        team_color = QColor(play.get("_color", p.accent))
        bg = QColor(p.surface_hi if big else p.surface)
        qp.setPen(Qt.NoPen)
        qp.setBrush(bg)
        qp.drawRoundedRect(r, 10, 10)
        qp.setBrush(team_color)
        qp.drawRoundedRect(QRectF(r.left(), r.top() + 8, 3, r.height() - 16), 1.5, 1.5)
        chip = QRectF(r.left() + 12, r.center().y() - 15, 30, 30)
        c = QColor(p.gold if big else (p.success if play.get("made") else p.text_faint))
        cc = QColor(c); cc.setAlpha(40)
        qp.setBrush(cc)
        qp.drawRoundedRect(chip, 9, 9)
        qp.drawPixmap(int(chip.x() + 7), int(chip.y() + 7), pixmap(icon_name, c.name(), 16))
        x = chip.right() + 12
        f = QFont(qp.font()); f.setPixelSize(10); f.setWeight(QFont.Bold)
        qp.setFont(f)
        qp.setPen(c)
        head = f"{tag}  ·  Q{play.get('quarter', '')} {play.get('clock', '')}"
        qp.drawText(QRectF(x, r.top() + 7, r.width() - x, 16), Qt.AlignLeft | Qt.AlignVCenter, head)
        f2 = QFont(qp.font()); f2.setPixelSize(12); f2.setWeight(QFont.Medium)
        qp.setFont(f2)
        qp.setPen(QColor(p.text))
        text = play.get("_text") or play.get("description", "")
        score_w = 64
        elided = qp.fontMetrics().elidedText(text, Qt.ElideRight, int(r.right() - x - score_w))
        qp.drawText(QRectF(x, r.top() + 25, r.right() - x - score_w, 22), Qt.AlignLeft | Qt.AlignVCenter, elided)
        f3 = QFont(FONT_DISPLAY); f3.setPixelSize(13); f3.setWeight(QFont.Bold)
        qp.setFont(f3)
        qp.setPen(QColor(p.text_muted))
        if "away_score" in play:
            qp.drawText(QRectF(r.right() - score_w - 8, r.top(), score_w, r.height()), Qt.AlignRight | Qt.AlignVCenter,
                        f"{play['away_score']}-{play['home_score']}")
        qp.restore()


class PlayFeed(QListWidget):
    def __init__(self, parent=None, max_items: int = 400):
        super().__init__(parent)
        self.max_items = max_items
        self.setItemDelegate(FeedDelegate(self))
        self.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.setSpacing(0)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QListWidget.NoSelection)
        self.setFocusPolicy(Qt.NoFocus)

    def add_play(self, play: dict) -> None:
        item = QListWidgetItem()
        item.setData(Qt.UserRole, play)
        self.insertItem(0, item)
        while self.count() > self.max_items:
            self.takeItem(self.count() - 1)

    def set_plays(self, plays: list[dict]) -> None:
        self.clear()
        for pl in plays[-self.max_items:]:
            self.add_play(pl)
