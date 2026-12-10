"""Janela principal: menu inicial + shell com sidebar e páginas com transição."""
from __future__ import annotations

import logging

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (QButtonGroup, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel,
                               QMainWindow, QMessageBox, QPushButton, QStackedWidget, QVBoxLayout,
                               QWidget)

from . import APP_NAME, __version__
from .theme.manager import ASSETS, ThemeManager, palette
from .theme.tokens import SP2, SP3
from .widgets.common import label
from .widgets.icons import icon, pixmap, qsize

log = logging.getLogger(__name__)

NAV_ITEMS = [
    ("dashboard", "Dashboard", "layout-dashboard"),
    ("match", "Jogo rápido", "play"),
    ("league", "Temporada", "trophy"),
    ("teams", "Times", "users"),
    ("history", "Histórico", "history"),
    ("settings", "Configurações", "settings"),
]


class Navigator:
    """Navegação desacoplada: as páginas só conhecem nav.go(chave, **kwargs)."""

    def __init__(self, window: "MainWindow"):
        self.window = window

    def go(self, key: str, **kwargs) -> None:
        self.window.show_page(key, **kwargs)

    def back(self) -> None:
        self.window.go_back()

    def error(self, message: str, title: str = "Algo deu errado") -> None:
        log.error("%s: %s", title, message)
        QMessageBox.warning(self.window, title, message)


class MainWindow(QMainWindow):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.nav = Navigator(self)
        self.setWindowTitle(f"{APP_NAME} {__version__}")
        self.setWindowIcon(QIcon(str(ASSETS / "app_icon.svg")))
        self.setMinimumSize(1100, 650)
        self.history: list[tuple[str, dict]] = []
        self.current = None

        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        self.top = QStackedWidget()
        lay = QVBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.top)

        from .views.menu import MenuView
        self.menu = MenuView(ctx, self.nav)
        self.top.addWidget(self.menu)

        shell = QWidget()
        h = QHBoxLayout(shell)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        self.sidebar = self._build_sidebar()
        h.addWidget(self.sidebar)
        self.stack = QStackedWidget()
        h.addWidget(self.stack, 1)
        self.top.addWidget(shell)

        self.pages = {}
        self._factories = self._page_factories()
        ThemeManager.instance().changed.connect(lambda _: self._refresh_nav_icons())
        QShortcut(QKeySequence("F11"), self, activated=self.toggle_fullscreen)
        QShortcut(QKeySequence("Esc"), self, activated=self._escape)

    # ---------------------------------------------------------------- shell
    def _build_sidebar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("Sidebar")
        bar.setFixedWidth(232)
        v = QVBoxLayout(bar)
        v.setContentsMargins(SP3, SP3 + 4, SP3, SP3)
        v.setSpacing(4)
        brand = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(QIcon(str(ASSETS / "app_icon.svg")).pixmap(qsize(36)))
        brand.addWidget(logo)
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(label("Basketball Sim", "BrandTitle"))
        col.addWidget(label("PRO EDITION", "BrandSub"))
        brand.addLayout(col)
        brand.addStretch(1)
        logo.setCursor(Qt.PointingHandCursor)
        logo.mousePressEvent = lambda e: self.show_menu()
        v.addLayout(brand)
        v.addSpacing(SP3)
        self.nav_group = QButtonGroup(self)
        self.nav_buttons = {}
        for key, text, ic in NAV_ITEMS:
            b = QPushButton("  " + text)
            b.setObjectName("NavButton")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setIconSize(qsize(18))
            b.clicked.connect(lambda _=False, k=key: self.show_page(k))
            self.nav_group.addButton(b)
            self.nav_buttons[key] = (b, ic)
            v.addWidget(b)
        v.addStretch(1)
        menu_btn = QPushButton("  Menu principal")
        menu_btn.setObjectName("NavButton")
        menu_btn.setCursor(Qt.PointingHandCursor)
        menu_btn.clicked.connect(self.show_menu)
        self.menu_btn = menu_btn
        v.addWidget(menu_btn)
        v.addWidget(label(f"v{__version__}", "Faint"))
        self._refresh_nav_icons()
        return bar

    def _refresh_nav_icons(self) -> None:
        p = palette()
        for key, (b, ic) in self.nav_buttons.items():
            b.setIcon(icon(ic, p.text_muted, 18, active_color=p.accent))
        self.menu_btn.setIcon(icon("log-out", p.text_muted, 18))

    def _page_factories(self):
        from .views.boxscore import BoxScoreView
        from .views.dashboard import DashboardView
        from .views.history import HistoryView
        from .views.league import LeagueView
        from .views.live_game import LiveGameView
        from .views.match_setup import MatchSetupView
        from .views.settings_view import SettingsView
        from .views.teams import TeamsView
        return {
            "dashboard": DashboardView, "match": MatchSetupView, "live": LiveGameView,
            "boxscore": BoxScoreView, "teams": TeamsView, "league": LeagueView,
            "history": HistoryView, "settings": SettingsView,
        }

    def page(self, key: str):
        if key not in self.pages:
            w = self._factories[key](self.ctx, self.nav)
            self.pages[key] = w
            self.stack.addWidget(w)
        return self.pages[key]

    # ----------------------------------------------------------- navegação
    def show_menu(self) -> None:
        if self.current == "live" and not self.pages["live"].can_leave():
            return
        self._fade(self.top, 0)
        self.current = None

    def show_page(self, key: str, _push: bool = True, **kwargs) -> None:
        if self.current == "live" and key != "live" and not self.pages["live"].can_leave():
            self.nav_buttons.get(self.current, (None,))[0] and None
            return
        try:
            w = self.page(key)
        except Exception as exc:  # pragma: no cover - erro de construção de tela
            log.exception("Falha ao abrir %s", key)
            self.nav.error(str(exc))
            return
        if _push and self.current and self.current != key:
            self.history.append((self.current, {}))
        self.current = key
        if self.top.currentIndex() != 1:
            self._fade(self.top, 1)
        btn = self.nav_buttons.get(key)
        if btn:
            btn[0].setChecked(True)
        else:
            checked = self.nav_group.checkedButton()
            if checked:
                self.nav_group.setExclusive(False)
                checked.setChecked(False)
                self.nav_group.setExclusive(True)
        try:
            w.on_enter(**kwargs)
        except Exception as exc:
            log.exception("Erro em on_enter(%s)", key)
            self.nav.error(str(exc))
        self._fade(self.stack, self.stack.indexOf(w))

    def go_back(self) -> None:
        if self.history:
            key, kw = self.history.pop()
            self.show_page(key, _push=False, **kw)
        else:
            self.show_page("dashboard", _push=False)

    def _fade(self, stack: QStackedWidget, index: int) -> None:
        """Transição: troca de página com fade-in suave."""
        stack.setCurrentIndex(index)
        w = stack.currentWidget()
        eff = QGraphicsOpacityEffect(w)
        w.setGraphicsEffect(eff)
        anim = QPropertyAnimation(eff, b"opacity", w)
        anim.setDuration(220)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.finished.connect(lambda: w.setGraphicsEffect(None))
        anim.start()
        self._last_anim = anim

    # --------------------------------------------------------------- janela
    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()
        self.ctx.settings.set("ui/fullscreen", self.isFullScreen())

    def _escape(self) -> None:
        if self.isFullScreen():
            self.toggle_fullscreen()

    def closeEvent(self, e):  # noqa: N802
        live = self.pages.get("live")
        if live is not None:
            live.shutdown()
        league = self.pages.get("league")
        if league is not None:
            league.shutdown()
        self.ctx.settings.qs.setValue("ui/geometry", self.saveGeometry())
        super().closeEvent(e)
