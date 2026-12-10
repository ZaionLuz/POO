"""Gera screenshots reais do app desktop (e um GIF do jogo ao vivo) para o README.

Uso:  QT_QPA_PLATFORM=offscreen python tools/screenshots.py [--out docs/screenshots] [--gif]
Usa um banco temporário: não altera seus dados.
"""
from __future__ import annotations

import argparse
import os
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def wait(app, ms: int) -> None:
    from PySide6.QtCore import QEventLoop, QTimer
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def until(app, cond, timeout=15000) -> None:
    import time
    t = time.time()
    while not cond() and (time.time() - t) * 1000 < timeout:
        wait(app, 30)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "screenshots"))
    ap.add_argument("--gif", action="store_true")
    ap.add_argument("--theme", default="dark")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.mkdtemp()
    os.environ["BASKETBALL_DESKTOP_DATA"] = tmp
    random.seed(3)

    from PySide6.QtCore import QSettings
    from src.ui_desktop.app import build_window, create_app
    from src.ui_desktop.viewmodels.context import AppContext
    from src.ui_desktop.viewmodels.settings import SettingsStore
    from src.storage.seed import seed_database
    from src.services.league_service import LeagueService

    app = create_app(["shots"])
    settings = SettingsStore(QSettings(str(Path(tmp) / "settings.ini"), QSettings.IniFormat))
    settings.set("ui/theme", args.theme)
    settings.set("audio/muted", True)
    from src.ui_desktop.theme.manager import ThemeManager
    ThemeManager.load_fonts()
    ctx = AppContext(db_path=str(Path(tmp) / "db.sqlite"), settings=settings)
    seed_database(ctx.session, reset=True, seed=11)
    # temporada em andamento para telas com dados
    league = LeagueService(ctx.session, settings.game_settings())
    season = league.create_season(2026)
    league.simulate_days(season, 12)
    win, _ = build_window(ctx)
    win.resize(1440, 900)
    win.show()
    wait(app, 400)

    def shot(name):
        wait(app, 450)
        win.grab().save(str(out / f"{name}.png"))
        print("ok", name)

    win.show_menu(); shot("01_menu")
    win.show_page("dashboard"); shot("02_dashboard")
    win.show_page("teams"); shot("03_times")
    win.show_page("match"); shot("04_selecao")
    # jogo ao vivo
    win.show_page("live", home_id=1, away_id=3)
    live = win.pages["live"]
    until(app, lambda: bool(live.meta))
    live.speed.set_current(2, emit=True)
    live.ctl.set_running(True)
    frames = []
    if args.gif:
        for i in range(70):
            wait(app, 90)
            frames.append(win.grab().scaledToWidth(960))
    else:
        wait(app, 9000)
    live.ctl.set_running(False)
    until(app, lambda: not live.court.animating)
    live.ctl.next_play()
    wait(app, 360)  # captura no meio do arremesso
    shot("05_ao_vivo")
    if frames:
        import io
        from PIL import Image
        from PySide6.QtCore import QBuffer
        imgs = []
        for f in frames:
            buf = QBuffer(); buf.open(QBuffer.ReadWrite)
            f.save(buf, "PNG")
            imgs.append(Image.open(io.BytesIO(bytes(buf.data()))).convert("P", palette=Image.ADAPTIVE, colors=128))
        imgs[0].save(out / "jogo_ao_vivo.gif", save_all=True, append_images=imgs[1:], duration=90, loop=0, optimize=True)
        print("ok gif")
    live.ctl.sim_game()
    until(app, lambda: live.game_id is not None)
    wait(app, 300)
    win.show_page("boxscore", game_id=live.game_id); shot("06_box_score")
    bs = win.pages["boxscore"]
    bs.tabs.setCurrentIndex(1); bs.mode.set_current(1, emit=True); shot("07_shot_chart")
    bs.tabs.setCurrentIndex(2); wait(app, 800); shot("08_graficos")
    win.show_page("league"); shot("09_temporada")
    league.simulate_until_end(season)
    win.show_page("league"); win.pages["league"].tabs.setCurrentIndex(2); shot("10_playoffs")
    win.show_page("history"); shot("11_historico")
    win.show_page("settings"); shot("12_configuracoes")
    ThemeManager.instance().apply("light")
    win.show_page("dashboard"); shot("13_tema_claro")
    win.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
