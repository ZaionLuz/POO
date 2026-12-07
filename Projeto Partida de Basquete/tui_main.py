#!/usr/bin/env python
"""Entry point for the Basketball TUI application."""

from src.tui.app import BasketballTUI


def main():
    """Run the TUI application."""
    app = BasketballTUI()
    app.run()


if __name__ == "__main__":
    main()