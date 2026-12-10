#!/usr/bin/env python
"""Abre o app desktop (PySide6) do Basketball Simulator Pro.

O protótipo antigo em PyGame continua em src/desktop (python -m src.desktop.app).
"""
import sys

from src.ui_desktop.app import main

if __name__ == "__main__":
    sys.exit(main())
