"""Ponto de entrada do app desktop (PySide6)."""
from __future__ import annotations

import logging
import sys
import traceback

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from . import APP_NAME, __version__

log = logging.getLogger("ui_desktop")


def _excepthook(exc_type, exc, tb):
    text = "".join(traceback.format_exception(exc_type, exc, tb))
    log.error("Erro não tratado:\n%s", text)
    app = QApplication.instance()
    if app is not None:
        QMessageBox.critical(None, "Erro inesperado",
                             f"Ocorreu um erro inesperado:\n\n{exc}\n\nDetalhes foram gravados no arquivo de log.")


def create_app(argv=None) -> QApplication:
    app = QApplication.instance() or QApplication(argv or sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName("BasketballSimPro")
    app.setApplicationVersion(__version__)
    from .theme.manager import ASSETS
    app.setWindowIcon(QIcon(str(ASSETS / "app_icon.svg")))
    return app


def build_window(ctx=None, splash=None):
    from .main_window import MainWindow
    from .theme.manager import ThemeManager
    from .viewmodels.context import AppContext

    tm = ThemeManager.instance()
    if splash:
        splash.set_progress(15, "Carregando fontes e tema...")
    tm.load_fonts()
    if splash:
        splash.set_progress(40, "Abrindo banco de dados...")
    ctx = ctx or AppContext()
    tm.apply(ctx.settings.get("ui/theme"))
    if splash:
        splash.set_progress(75, "Montando interface...")
    win = MainWindow(ctx)
    geo = ctx.settings.qs.value("ui/geometry")
    if geo is not None:
        win.restoreGeometry(geo)
    else:
        w, h = (int(x) for x in ctx.settings.get("ui/resolution").split("x"))
        screen = QApplication.primaryScreen().availableGeometry()
        win.resize(min(w, screen.width()), min(h, screen.height()))
    if splash:
        splash.set_progress(100, "Pronto!")
    return win, ctx


def main() -> int:
    app = create_app()
    sys.excepthook = _excepthook
    from .theme.manager import ThemeManager
    from .views.splash import Splash
    ThemeManager.load_fonts()
    splash = Splash()
    splash.show()
    app.processEvents()
    try:
        win, ctx = build_window(splash=splash)
    except Exception as exc:  # falha na inicialização: diálogo amigável
        log.exception("Falha ao iniciar")
        splash.close()
        QMessageBox.critical(None, APP_NAME, f"Não foi possível iniciar o aplicativo:\n\n{exc}")
        return 1

    def show():
        if ctx.settings.get("ui/fullscreen"):
            win.showFullScreen()
        else:
            win.show()
        splash.finish(win)

    QTimer.singleShot(350, show)
    code = app.exec()
    ctx.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
