"""Base das páginas: scroll, margens no grid de 8px e hook on_enter."""
from __future__ import annotations

from PySide6.QtWidgets import QScrollArea, QVBoxLayout, QWidget

from ..theme.tokens import SP4, SP5


class Page(QWidget):
    title = ""

    def __init__(self, ctx, nav, scroll: bool = True, parent=None):
        super().__init__(parent)
        self.ctx, self.nav = ctx, nav
        self.setObjectName("Page")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        inner = QWidget()
        inner.setObjectName("Page")
        self.layout_ = QVBoxLayout(inner)
        self.layout_.setContentsMargins(SP5, SP4, SP5, SP4)
        self.layout_.setSpacing(SP4)
        if scroll:
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setWidget(inner)
            outer.addWidget(area)
        else:
            outer.addWidget(inner)

    def on_enter(self, **kwargs) -> None:  # chamado ao navegar para a página
        pass
