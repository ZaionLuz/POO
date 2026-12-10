"""Tokens de design: cores, espaçamento (grid de 8px), raios e tipografia."""
from __future__ import annotations

from dataclasses import dataclass

# Grid de 8px
SP1, SP2, SP3, SP4, SP5, SP6 = 4, 8, 16, 24, 32, 48
RADIUS_SM, RADIUS_MD, RADIUS_LG = 6, 10, 16

FONT_BODY = "Inter"
FONT_DISPLAY = "Space Grotesk"

# Marca
ORANGE = "#E67E22"
ORANGE_HOVER = "#F0903A"
GOLD = "#F39C12"
NAVY = "#2C3E50"
SUCCESS = "#2ECC71"
DANGER = "#E74C3C"
INFO = "#3498DB"


@dataclass(frozen=True)
class Palette:
    name: str
    bg: str            # fundo da janela
    bg_alt: str        # sidebar / áreas secundárias
    surface: str       # cards
    surface_hi: str    # hover de cards / linhas
    border: str
    text: str
    text_muted: str
    text_faint: str
    accent: str = ORANGE
    accent_hover: str = ORANGE_HOVER
    gold: str = GOLD
    success: str = SUCCESS
    danger: str = DANGER
    info: str = INFO
    court_wood: str = "#C98B4E"
    court_wood_dark: str = "#B2763C"
    court_line: str = "#FFFFFF"
    court_paint: str = "#2C3E50"


DARK = Palette(
    name="dark", bg="#12131F", bg_alt="#0D0E18", surface="#1A1C2E", surface_hi="#23263D",
    border="#2A2E48", text="#EEF0F7", text_muted="#9AA0BC", text_faint="#626887",
)

LIGHT = Palette(
    name="light", bg="#F4F5F9", bg_alt="#FFFFFF", surface="#FFFFFF", surface_hi="#EEF0F6",
    border="#DFE2EC", text="#1A1A2E", text_muted="#5B6180", text_faint="#9AA0BC",
    court_paint="#2C3E50",
)

PALETTES = {"dark": DARK, "light": LIGHT}
