"""Fluxo principal do app desktop com pytest-qt:
abrir app -> escolher times -> simular jogo -> ver box score (+ telas principais)."""
import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")

from PySide6.QtCore import QSettings  # noqa: E402


@pytest.fixture
def window(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("BASKETBALL_DESKTOP_DATA", str(tmp_path))
    from src.ui_desktop.app import build_window
    from src.ui_desktop.theme.manager import ThemeManager
    from src.ui_desktop.viewmodels.context import AppContext
    from src.ui_desktop.viewmodels.settings import SettingsStore

    settings = SettingsStore(QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat))
    settings.set("audio/muted", True)
    settings.set("game/quarter_length", 3)
    ThemeManager.load_fonts()
    ctx = AppContext(db_path=str(tmp_path / "db.sqlite"), settings=settings)
    win, _ = build_window(ctx)
    qtbot.addWidget(win)
    win.resize(1280, 800)
    win.show()
    yield win
    for key in ("live", "league"):
        if key in win.pages:
            win.pages[key].shutdown()
    ctx.close()


def test_menu_navigates_to_pages(window, qtbot):
    window.show_menu()
    assert window.top.currentIndex() == 0
    window.menu.buttons["Times"].click()
    assert window.current == "teams"
    for key in ("dashboard", "match", "league", "history", "settings"):
        window.show_page(key)
        assert window.stack.currentWidget() is window.pages[key]


def test_quick_simulation_opens_box_score(window, qtbot):
    window.show_page("match")
    page = window.pages["match"]
    page.home.combo.setCurrentIndex(0)
    page.away.combo.setCurrentIndex(1)
    assert page.quick_btn.isEnabled()
    page.quick_btn.click()
    assert window.current == "boxscore"
    box = window.pages["boxscore"]
    assert box.home_table.model_.rowCount() > 0
    assert "–" in box.score.text()


def test_live_game_flow_until_box_score(window, qtbot):
    window.show_page("match")
    page = window.pages["match"]
    page.home.combo.setCurrentIndex(2)
    page.away.combo.setCurrentIndex(3)
    page.live_btn.click()
    live = window.pages["live"]
    qtbot.waitUntil(lambda: bool(live.meta), timeout=10000)
    # algumas jogadas passo a passo (com animação)
    live.ctl.speed = 2
    for _ in range(3):
        n = live.feed.count()
        live.step_btn.click()
        qtbot.waitUntil(lambda: live.feed.count() > n, timeout=10000)
    live.ctl.timeout(True)
    qtbot.waitUntil(lambda: live.scoreboard.home["timeouts"] == 5, timeout=5000)
    live.g_btn.click()
    qtbot.waitUntil(lambda: live.game_id is not None, timeout=20000)
    assert live.box_btn.isVisible()
    live.box_btn.click()
    assert window.current == "boxscore"
    window.pages["boxscore"].tabs.setCurrentIndex(1)
    assert window.pages["boxscore"].chart.marks


def test_history_lists_saved_games(window, qtbot):
    from src.services.game_service import GameService
    GameService(window.ctx.session).quick_sim(1, 2)
    window.show_page("history")
    assert window.pages["history"].table.model_.rowCount() == 1


def test_theme_switch(window):
    from src.ui_desktop.theme.manager import ThemeManager
    ThemeManager.instance().apply("light")
    assert ThemeManager.instance().palette.name == "light"
    ThemeManager.instance().apply("dark")
