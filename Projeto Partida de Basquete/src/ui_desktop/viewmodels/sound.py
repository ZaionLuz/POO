"""Efeitos sonoros opcionais (apito, torcida, swish) com volume e mute."""
from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QObject, QUrl

log = logging.getLogger(__name__)
SOUND_DIR = Path(__file__).resolve().parent.parent / "assets" / "sounds"


class SoundPlayer(QObject):
    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.effects = {}
        try:
            from PySide6.QtMultimedia import QSoundEffect
            for f in SOUND_DIR.glob("*.wav"):
                eff = QSoundEffect(self)
                eff.setSource(QUrl.fromLocalFile(str(f)))
                self.effects[f.stem] = eff
        except Exception as exc:  # backend de áudio indisponível
            log.warning("Áudio desativado: %s", exc)

    def play(self, name: str) -> None:
        if self.settings.get("audio/muted"):
            return
        eff = self.effects.get(name)
        if eff is None:
            return
        try:
            eff.setVolume(self.settings.get("audio/volume") / 100)
            eff.play()
        except Exception as exc:  # pragma: no cover
            log.debug("Falha ao tocar %s: %s", name, exc)
