"""Contexto da aplicação: banco de dados, configurações, sons e logging."""
from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QStandardPaths, Signal

from src.storage.database import DatabaseManager
from src.storage.seed import seed_database

from .settings import SettingsStore
from .sound import SoundPlayer

log = logging.getLogger("ui_desktop")


def data_dir() -> Path:
    override = os.environ.get("BASKETBALL_DESKTOP_DATA")
    base = Path(override) if override else Path(
        QStandardPaths.writableLocation(QStandardPaths.AppDataLocation) or Path.home() / ".basketball_sim")
    base.mkdir(parents=True, exist_ok=True)
    return base


def setup_logging(directory: Path) -> Path:
    path = directory / "desktop.log"
    root = logging.getLogger()
    if not any(isinstance(h, RotatingFileHandler) for h in root.handlers):
        handler = RotatingFileHandler(path, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        root.addHandler(handler)
        root.setLevel(logging.INFO)
    return path


class AppContext(QObject):
    """Objeto compartilhado entre views. Mantém a sessão do banco da thread de UI."""

    data_changed = Signal(str)  # "teams", "games", "season"...

    def __init__(self, db_path: Optional[str] = None, settings: Optional[SettingsStore] = None):
        super().__init__()
        self.dir = data_dir()
        self.log_path = setup_logging(self.dir)
        self.db_path = db_path or str(self.dir / "basketball_desktop.db")
        self.db = DatabaseManager(self.db_path)
        self.session = self.db.get_session_sync()
        if seed_database(self.session):
            log.info("Banco inicial populado em %s", self.db_path)
        self.settings = settings or SettingsStore()
        self.sound = SoundPlayer(self.settings)

    def new_session(self):
        return self.db.get_session_sync()

    def refresh(self, what: str = "all") -> None:
        self.session.expire_all()
        self.data_changed.emit(what)

    def close(self) -> None:
        try:
            self.session.close()
            self.db.close()
        except Exception:  # pragma: no cover
            pass
