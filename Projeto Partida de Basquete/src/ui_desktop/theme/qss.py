"""Stylesheet central (QSS) gerada a partir dos tokens."""
from __future__ import annotations

from PySide6.QtGui import QColor

from pathlib import Path

from .tokens import FONT_BODY, FONT_DISPLAY, RADIUS_LG, RADIUS_MD, RADIUS_SM, Palette


def rgba(hex_color: str, alpha: float) -> str:
    c = QColor(hex_color)
    return f"rgba({c.red()},{c.green()},{c.blue()},{alpha})"


CHECK = (Path(__file__).resolve().parent.parent / "assets" / "check_white.svg").as_posix()


def build_qss(p: Palette) -> str:
    return f"""
* {{ font-family: "{FONT_BODY}"; color: {p.text}; outline: 0; }}
QMainWindow, QWidget#Root {{ background: {p.bg}; }}
QWidget#Page {{ background: transparent; }}
QToolTip {{ background: {p.surface_hi}; color: {p.text}; border: 1px solid {p.border};
            padding: 6px 8px; border-radius: {RADIUS_SM}px; }}

/* ---------- Sidebar ---------- */
QFrame#Sidebar {{ background: {p.bg_alt}; border-right: 1px solid {p.border}; }}
QLabel#BrandTitle {{ font-family: "{FONT_DISPLAY}"; font-size: 17px; font-weight: 700; }}
QLabel#BrandSub {{ color: {p.text_faint}; font-size: 11px; letter-spacing: 1px; }}
QPushButton#NavButton {{ text-align: left; padding: 10px 16px; border: none; border-radius: {RADIUS_MD}px;
    color: {p.text_muted}; font-size: 14px; font-weight: 500; background: transparent; }}
QPushButton#NavButton:hover {{ background: {p.surface_hi}; color: {p.text}; }}
QPushButton#NavButton:checked {{ background: {rgba(p.accent, 0.14)}; color: {p.accent}; font-weight: 600; }}

/* ---------- Tipografia ---------- */
QLabel#H1 {{ font-family: "{FONT_DISPLAY}"; font-size: 28px; font-weight: 700; }}
QLabel#H2 {{ font-family: "{FONT_DISPLAY}"; font-size: 20px; font-weight: 700; }}
QLabel#H3 {{ font-family: "{FONT_DISPLAY}"; font-size: 15px; font-weight: 600; }}
QLabel#Muted {{ color: {p.text_muted}; }}
QLabel#Faint {{ color: {p.text_faint}; font-size: 12px; }}
QLabel#Overline {{ color: {p.text_faint}; font-size: 11px; font-weight: 600; letter-spacing: 1.2px; }}
QLabel#StatValue {{ font-family: "{FONT_DISPLAY}"; font-size: 30px; font-weight: 700; }}
QLabel#Pill {{ background: {rgba(p.accent, 0.16)}; color: {p.accent}; border-radius: 10px; padding: 2px 10px;
    font-size: 11px; font-weight: 600; }}

/* ---------- Cards ---------- */
QFrame#Card, QFrame#TeamHead {{ background: {p.surface}; border: 1px solid {p.border}; border-radius: {RADIUS_LG}px; }}
QFrame#Card[hover="true"]:hover {{ border-color: {p.accent}; }}
QFrame#Divider {{ background: {p.border}; max-height: 1px; min-height: 1px; border: none; }}

/* ---------- Botões ---------- */
QPushButton {{ background: {p.surface_hi}; border: 1px solid {p.border}; border-radius: {RADIUS_MD}px;
    padding: 8px 16px; font-size: 13px; font-weight: 600; }}
QPushButton:hover {{ border-color: {p.accent}; }}
QPushButton:pressed {{ background: {p.border}; }}
QPushButton:disabled {{ color: {p.text_faint}; border-color: {p.border}; }}
QPushButton#Primary {{ background: {p.accent}; border: none; color: #FFFFFF; }}
QPushButton#Primary:hover {{ background: {p.accent_hover}; }}
QPushButton#Primary:disabled {{ background: {p.border}; color: {p.text_faint}; }}
QPushButton#Ghost {{ background: transparent; border: none; color: {p.text_muted}; }}
QPushButton#Ghost:hover {{ color: {p.text}; background: {p.surface_hi}; }}
QPushButton#Danger {{ background: transparent; border: 1px solid {p.danger}; color: {p.danger}; }}
QPushButton#Segment {{ background: transparent; border: 1px solid {p.border}; border-radius: 0; padding: 6px 12px; }}
QPushButton#Segment:checked {{ background: {p.accent}; color: #FFFFFF; border-color: {p.accent}; }}
QPushButton#SegmentFirst {{ border-top-right-radius: 0; border-bottom-right-radius: 0; }}
QPushButton#MenuButton {{ background: {p.surface}; border: 1px solid {p.border}; border-radius: {RADIUS_LG}px;
    padding: 18px 24px; font-family: "{FONT_DISPLAY}"; font-size: 17px; font-weight: 600; text-align: left; }}
QPushButton#MenuButton:hover {{ border-color: {p.accent}; background: {p.surface_hi}; }}

/* ---------- Inputs ---------- */
QLineEdit, QSpinBox, QComboBox {{ background: {p.bg}; border: 1px solid {p.border}; border-radius: {RADIUS_SM}px;
    padding: 7px 10px; selection-background-color: {p.accent}; min-height: 20px; }}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border-color: {p.accent}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{ background: {p.surface}; border: 1px solid {p.border};
    selection-background-color: {p.accent}; padding: 4px; }}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 5px; border: 1px solid {p.border}; background: {p.bg}; }}
QCheckBox::indicator:checked {{ background: {p.accent}; border-color: {p.accent}; image: url({CHECK}); }}
QSlider::groove:horizontal {{ height: 6px; background: {p.border}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {p.accent}; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: #FFFFFF; border: 2px solid {p.accent}; width: 14px; height: 14px;
    margin: -6px 0; border-radius: 9px; }}

/* ---------- Tabelas ---------- */
QTableView, QTreeView, QListWidget {{ background: {p.surface}; border: none; gridline-color: transparent;
    alternate-background-color: {p.surface_hi}; selection-background-color: {rgba(p.accent, 0.22)};
    selection-color: {p.text}; font-size: 13px; }}
QTableView::item, QListWidget::item {{ padding: 6px 8px; border: none; }}
QHeaderView::section {{ background: {p.surface}; color: {p.text_faint}; border: none;
    border-bottom: 1px solid {p.border}; padding: 8px; font-size: 11px; font-weight: 700; }}
QHeaderView::section:hover {{ color: {p.accent}; }}
QTableCornerButton::section {{ background: {p.surface}; border: none; }}

/* ---------- Scroll ---------- */
QScrollArea {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {p.border}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {p.accent}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {p.border}; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

/* ---------- Abas ---------- */
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ background: transparent; color: {p.text_muted}; padding: 10px 16px; border: none;
    border-bottom: 2px solid transparent; font-weight: 600; }}
QTabBar::tab:selected {{ color: {p.accent}; border-bottom-color: {p.accent}; }}
QTabBar::tab:hover {{ color: {p.text}; }}

QProgressBar {{ background: {p.border}; border: none; border-radius: 4px; height: 8px; text-align: center; }}
QProgressBar::chunk {{ background: {p.accent}; border-radius: 4px; }}
QDialog {{ background: {p.bg}; }}
QMessageBox {{ background: {p.surface}; }}
"""
