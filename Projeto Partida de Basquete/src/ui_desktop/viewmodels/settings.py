"""Configurações do usuário persistidas com QSettings."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import QObject, QSettings, Signal

DEFAULTS: dict[str, Any] = {
    "game/quarter_length": 12,
    "game/home_court": True,
    "game/momentum": True,
    "game/fatigue": True,
    "game/injuries": True,
    "game/default_speed": 0,      # 0=1x 1=2x 2=4x 3=instantâneo
    "ui/theme": "dark",
    "ui/fullscreen": False,
    "ui/resolution": "1440x900",
    "audio/volume": 70,
    "audio/muted": False,
    "league/best_of": 3,
}


class SettingsStore(QObject):
    changed = Signal(str, object)

    def __init__(self, settings: QSettings | None = None):
        super().__init__()
        self.qs = settings or QSettings("BasketballSimPro", "Desktop")

    def get(self, key: str) -> Any:
        default = DEFAULTS.get(key)
        value = self.qs.value(key, default)
        if isinstance(default, bool):
            return value in (True, "true", "1", 1)
        if isinstance(default, int) and not isinstance(default, bool):
            try:
                return int(value)
            except (TypeError, ValueError):
                return default
        return value

    def set(self, key: str, value: Any) -> None:
        if self.get(key) == value:
            return
        self.qs.setValue(key, value)
        self.qs.sync()
        self.changed.emit(key, value)

    def reset(self) -> None:
        for k, v in DEFAULTS.items():
            self.set(k, v)

    def game_settings(self):
        from src.services.game_service import GameSettings
        return GameSettings(
            quarter_length=self.get("game/quarter_length"),
            home_court_advantage=self.get("game/home_court"),
            enable_fatigue=self.get("game/fatigue"),
            enable_momentum=self.get("game/momentum"),
            enable_injuries=self.get("game/injuries"),
        )
