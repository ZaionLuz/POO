"""Gerenciador de tema: carrega fontes, aplica QSS e notifica widgets pintados à mão."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from .qss import build_qss
from .tokens import DARK, FONT_BODY, PALETTES, Palette

ASSETS = Path(__file__).resolve().parent.parent / "assets"


class ThemeManager(QObject):
    changed = Signal(object)  # Palette
    repaint = Signal()        # sem argumento: conecte métodos ligados (ex.: widget.update)

    _instance: "ThemeManager | None" = None

    def __init__(self) -> None:
        super().__init__()
        self.palette: Palette = DARK

    @classmethod
    def instance(cls) -> "ThemeManager":
        if cls._instance is None:
            cls._instance = ThemeManager()
        return cls._instance

    @staticmethod
    def load_fonts() -> list[str]:
        families = []
        for f in sorted((ASSETS / "fonts").glob("*.woff2")):
            fid = QFontDatabase.addApplicationFont(str(f))
            if fid >= 0:
                families += QFontDatabase.applicationFontFamilies(fid)
        # Fontsource registra pesos com nomes como "Space Grotesk Light": cria aliases
        for base in ("Inter", "Space Grotesk"):
            if base not in families:
                alt = next((f for f in families if f.startswith(base)), None)
                if alt:
                    QFont.insertSubstitution(base, alt)
        return sorted(set(families))

    def apply(self, name: str = "dark") -> None:
        self.palette = PALETTES.get(name, DARK)
        app = QApplication.instance()
        if app is not None:
            font = QFont(FONT_BODY, 10)
            font.setHintingPreference(QFont.PreferNoHinting)
            app.setFont(font)
            app.setStyleSheet(build_qss(self.palette))
        self.changed.emit(self.palette)
        self.repaint.emit()


def palette() -> Palette:
    return ThemeManager.instance().palette
