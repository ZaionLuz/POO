"""Gera o executável do app desktop com PyInstaller.

Uso:
    pip install -e .[package]
    python build_desktop.py            # pasta dist/BasketballSimPro (onedir, inicia mais rápido)
    python build_desktop.py --onefile  # arquivo único
    python build_desktop.py --appimage # Linux: empacota a pasta em AppImage (requer appimagetool)

Windows gera BasketballSimPro.exe, macOS gera BasketballSimPro.app e Linux um binário
(e opcionalmente um AppImage). O build precisa ser feito em cada sistema operacional.
"""
from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAME = "BasketballSimPro"
ASSETS = ROOT / "src" / "ui_desktop" / "assets"


def make_icons() -> dict:
    """Converte o ícone SVG para PNG/ICO/ICNS usando o próprio Qt (sem dependências extras)."""
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QGuiApplication, QIcon

    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])  # noqa: F841
    out = ROOT / "build" / "icons"
    out.mkdir(parents=True, exist_ok=True)
    icon = QIcon(str(ASSETS / "app_icon.svg"))
    png = out / "app_icon.png"
    icon.pixmap(QSize(512, 512)).save(str(png))
    result = {"png": png}
    ico = out / "app_icon.ico"
    if icon.pixmap(QSize(256, 256)).save(str(ico)):
        result["ico"] = ico
    try:  # Pillow gera .icns no macOS
        from PIL import Image
        icns = out / "app_icon.icns"
        Image.open(png).save(icns)
        result["icns"] = icns
    except Exception:
        pass
    return result


def build(onefile: bool) -> Path:
    icons = make_icons()
    sep = os.pathsep
    system = platform.system()
    icon = icons.get("ico") if system == "Windows" else icons.get("icns") if system == "Darwin" else icons["png"]
    args = [
        sys.executable, "-m", "PyInstaller", str(ROOT / "desktop_main.py"),
        "--name", NAME, "--noconfirm", "--clean", "--windowed",
        "--add-data", f"{ASSETS}{sep}src/ui_desktop/assets",
        "--collect-submodules", "src",
        "--hidden-import", "PySide6.QtSvg",
        "--hidden-import", "PySide6.QtMultimedia",
        "--exclude-module", "pygame", "--exclude-module", "textual",
        "--exclude-module", "tkinter", "--exclude-module", "PySide6.QtWebEngineCore",
        "--exclude-module", "PySide6.QtWebEngineWidgets", "--exclude-module", "PySide6.Qt3DCore",
    ]
    if icon:
        args += ["--icon", str(icon)]
    if onefile:
        args.append("--onefile")
    if system == "Darwin":
        args += ["--osx-bundle-identifier", "com.basketballsimpro.desktop"]
    print(" ".join(map(str, args)))
    subprocess.check_call(args, cwd=ROOT)
    dist = ROOT / "dist"
    print(f"\nPronto! Saída em {dist}")
    return dist


def appimage(dist: Path) -> None:
    tool = shutil.which("appimagetool")
    if not tool:
        sys.exit("appimagetool não encontrado: baixe em https://github.com/AppImage/appimagetool/releases")
    appdir = ROOT / "build" / f"{NAME}.AppDir"
    shutil.rmtree(appdir, ignore_errors=True)
    shutil.copytree(dist / NAME, appdir / "usr" / "bin")
    (appdir / "AppRun").write_text(f'#!/bin/sh\nexec "$(dirname "$0")/usr/bin/{NAME}" "$@"\n')
    (appdir / "AppRun").chmod(0o755)
    shutil.copy(ROOT / "build" / "icons" / "app_icon.png", appdir / f"{NAME}.png")
    (appdir / f"{NAME}.desktop").write_text(
        f"[Desktop Entry]\nType=Application\nName=Basketball Simulator Pro\nExec={NAME}\n"
        f"Icon={NAME}\nCategories=Game;SportsGame;\n")
    subprocess.check_call([tool, str(appdir), str(dist / f"{NAME}-x86_64.AppImage")])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--onefile", action="store_true")
    ap.add_argument("--appimage", action="store_true")
    a = ap.parse_args()
    out = build(a.onefile and not a.appimage)
    if a.appimage:
        appimage(out)
