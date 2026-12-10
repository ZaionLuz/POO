"""TUI: abre, inicia jogo pela camada de serviços, simula e salva."""
import asyncio

from src.storage.models import Game
from src.tui.app import BasketballTUI


def test_tui_game_flow(tmp_path):
    async def run():
        app = BasketballTUI(db_path=str(tmp_path / "tui.db"))
        async with app.run_test() as pilot:
            await pilot.pause()
            app.start_new_game(1, 2)
            for _ in range(5):
                app._simulate_single_play()
            assert app.current_game.plays
            app._simulate_full_game()
            assert app.live_game.finished
            app._save_game()
            app._save_game()  # não duplica
            assert app.repos.session.query(Game).count() == 1
    asyncio.run(run())
