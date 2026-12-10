"""Controller do jogo ao vivo: ritmo (play/pause/velocidade) e ponte com o GameWorker."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QObject, Signal

from .workers import GameWorker, WorkerThread

SPEED_MS = [1900, 950, 480, 0]  # 1x, 2x, 4x, instantâneo


class LiveGameController(QObject):
    # pedidos para o worker (atravessam threads)
    _req_init = Signal(int, int, object, object)
    _req_step = Signal()
    _req_quarter = Signal()
    _req_game = Signal()
    _req_timeout = Signal(bool)
    _req_sub = Signal(bool, str, str)

    # para a view
    ready = Signal(dict, dict)
    play = Signal(dict, dict, int)       # jogada, snapshot, duração da animação (ms)
    event = Signal(dict)
    finished = Signal(dict, int)
    failed = Signal(str)
    running_changed = Signal(bool)

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.worker = GameWorker(ctx)
        self.worker.best_of = ctx.settings.get("league/best_of")
        self.thread = WorkerThread(self.worker, self)
        self._req_init.connect(self.worker.init_game)
        self._req_step.connect(self.worker.step)
        self._req_quarter.connect(self.worker.sim_quarter)
        self._req_game.connect(self.worker.sim_game)
        self._req_timeout.connect(self.worker.timeout)
        self._req_sub.connect(self.worker.substitute)
        self.worker.ready.connect(self.ready)
        self.worker.play.connect(self._on_play)
        self.worker.event.connect(self._on_event)
        self.worker.finished.connect(self._on_finished)
        self.worker.failed.connect(self.failed)
        self.speed = ctx.settings.get("game/default_speed")
        self.running = False
        self.done = False
        self.waiting = False
        self.active = False

    # ------------------------------------------------------------ comandos
    def start(self, home_id: int, away_id: int, scheduled_id: Optional[int] = None) -> None:
        self.running = False
        self.done = False
        self.waiting = False
        self.active = True
        self._req_init.emit(home_id, away_id, self.ctx.settings.game_settings(), scheduled_id)

    def set_running(self, run: bool) -> None:
        if self.done:
            run = False
        self.running = run
        self.running_changed.emit(run)
        if run and SPEED_MS[self.speed] == 0:
            self.sim_game()
        elif run and not self.waiting:
            self.next_play()

    def set_speed(self, idx: int) -> None:
        self.speed = idx
        if self.running and SPEED_MS[idx] == 0:
            self.sim_game()

    def next_play(self) -> None:
        if self.done or self.waiting:
            return
        self.waiting = True
        self._req_step.emit()

    def animation_done(self) -> None:
        """A view avisa que terminou de animar; se estiver rodando, pede a próxima posse."""
        if self.running and not self.done and not self.waiting:
            self.next_play()

    def sim_quarter(self) -> None:
        if not self.done:
            self.waiting = True
            self._req_quarter.emit()

    def sim_game(self) -> None:
        if not self.done:
            self.waiting = True
            self._req_game.emit()

    def timeout(self, home: bool) -> None:
        self._req_timeout.emit(home)

    def substitute(self, home: bool, out_name: str, in_name: str) -> None:
        self._req_sub.emit(home, out_name, in_name)

    # ------------------------------------------------------------ retornos
    def _on_play(self, play: dict, snap: dict) -> None:
        self.waiting = False
        self.play.emit(play, snap, SPEED_MS[self.speed] if self.running or self.speed < 3 else 0)

    def _on_event(self, ev: dict) -> None:
        if ev.get("kind") == "bulk":
            self.waiting = False
        if ev.get("kind") == "period" and self.running:
            # pausa breve entre quartos (fica a critério da view retomar)
            pass
        self.event.emit(ev)

    def _on_finished(self, result: dict, game_id: int) -> None:
        self.done = True
        self.active = False
        self.running = False
        self.running_changed.emit(False)
        self.finished.emit(result, game_id)

    def shutdown(self) -> None:
        self.running = False
        self.thread.stop()
