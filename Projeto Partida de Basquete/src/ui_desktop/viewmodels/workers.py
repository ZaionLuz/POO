"""Workers em QThread: a simulação nunca roda na thread de UI.

Comunicação exclusivamente por signals (conexões enfileiradas entre threads).
"""
from __future__ import annotations

import logging
import traceback
from typing import Optional

from PySide6.QtCore import QObject, QThread, Signal, Slot

from src.services.game_service import GameService, GameSettings, LiveGame
from src.services.league_service import LeagueService
from src.storage.models import ScheduledGame

log = logging.getLogger(__name__)


def _lineup(built, names):
    return [(n, next((j.numero for j in built.players if j.nome == n), 0), built.positions.get(n, "SF")) for n in names]


class GameWorker(QObject):
    """Mantém a LiveGame e executa posses sob demanda."""

    ready = Signal(dict, dict)          # meta (times/elencos), snapshot
    play = Signal(dict, dict)           # jogada, snapshot
    event = Signal(dict)                # timeout/substituição/fim de período
    finished = Signal(dict, int)        # resultado, id do Game salvo
    failed = Signal(str)

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.session = None
        self.live: Optional[LiveGame] = None
        self.scheduled_id: Optional[int] = None
        self.best_of = 3

    def _guard(fn):  # noqa: N805
        def wrapper(self, *a, **kw):
            try:
                return fn(self, *a, **kw)
            except Exception as exc:  # erro amigável na UI + log completo
                log.error("Erro no worker de jogo: %s\n%s", exc, traceback.format_exc())
                self.failed.emit(str(exc))
        wrapper.__name__ = fn.__name__
        return wrapper

    @Slot(int, int, object, object)
    @_guard
    def init_game(self, home_id: int, away_id: int, settings: GameSettings, scheduled_id) -> None:
        if self.session is None:
            self.session = self.ctx.new_session()
        self.scheduled_id = scheduled_id
        self.live = GameService(self.session).new_game(home_id, away_id, settings)
        self.live.start()
        self.ready.emit(self._meta(), self.live.snapshot())

    def _meta(self) -> dict:
        def team(b):
            return {
                "id": b.team_id, "name": b.name, "abbr": b.abbreviation,
                "color": b.primary_color, "sec": b.secondary_color,
                "roster": [{"name": j.nome, "number": j.numero, "pos": b.positions.get(j.nome, ""),
                            "ovr": j.overall} for j in b.players],
            }
        return {"home": team(self.live.home), "away": team(self.live.away),
                "home_lineup": _lineup(self.live.home, [j.nome for j in self.live.home.coach.titulares]),
                "away_lineup": _lineup(self.live.away, [j.nome for j in self.live.away.coach.titulares])}

    def _snapshot(self) -> dict:
        snap = self.live.snapshot()
        snap["home_lineup"] = _lineup(self.live.home, snap["home_on_court"])
        snap["away_lineup"] = _lineup(self.live.away, snap["away_on_court"])
        snap["box"] = self.live.engine._get_final_stats()
        return snap

    @Slot()
    @_guard
    def step(self) -> None:
        if not self.live or self.live.finished:
            return
        q = self.live.engine.state.quarter
        p = self.live.step()
        if p is None:
            return
        self.play.emit(p, self._snapshot())
        if self.live.finished:
            self._finish()
        elif self.live.engine.state.quarter != q:
            self.event.emit({"kind": "period", "quarter": q, "snapshot": self._snapshot()})

    @Slot()
    @_guard
    def sim_quarter(self) -> None:
        if not self.live or self.live.finished:
            return
        q = self.live.engine.state.quarter
        last = None
        while not self.live.finished and self.live.engine.state.quarter == q:
            last = self.live.step()
        self.event.emit({"kind": "bulk", "plays": self.live.engine.plays, "snapshot": self._snapshot(), "last": last})
        if self.live.finished:
            self._finish()
        else:
            self.event.emit({"kind": "period", "quarter": q, "snapshot": self._snapshot()})

    @Slot()
    @_guard
    def sim_game(self) -> None:
        if not self.live or self.live.finished:
            return
        self.live.simulate_rest()
        self.event.emit({"kind": "bulk", "plays": self.live.engine.plays, "snapshot": self._snapshot(), "last": None})
        self._finish()

    @Slot(bool)
    @_guard
    def timeout(self, home: bool) -> None:
        if self.live and self.live.engine.call_timeout(home):
            self.event.emit({"kind": "timeout", "home": home, "snapshot": self._snapshot()})

    @Slot(bool, str, str)
    @_guard
    def substitute(self, home: bool, out_name: str, in_name: str) -> None:
        if self.live and self.live.engine.substitute(home, out_name, in_name):
            self.event.emit({"kind": "sub", "home": home, "out": out_name, "in": in_name,
                             "snapshot": self._snapshot()})
        else:
            self.failed.emit("Substituição não permitida (jogador cansado, lesionado ou fora do elenco).")

    def _finish(self) -> None:
        if self.scheduled_id:
            league = LeagueService(self.session, self.live.settings, best_of=self.best_of)
            sg = self.session.get(ScheduledGame, self.scheduled_id)
            game = league.play_scheduled(sg, live=self.live)
        else:
            game = GameService(self.session).save(self.live)
        self.finished.emit(self.live.result, game.id)

    @Slot()
    def close(self) -> None:
        if self.session is not None:
            self.session.close()
            self.session = None


class LeagueWorker(QObject):
    progress = Signal(int, int, str)
    done = Signal(int)
    failed = Signal(str)

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx

    @Slot(int, int, object, int)
    def simulate(self, season_id: int, days: int, settings: GameSettings, best_of: int) -> None:
        session = self.ctx.new_session()
        try:
            from src.storage.models import Season
            league = LeagueService(session, settings, best_of=best_of)
            season = session.get(Season, season_id)
            total = 0
            for d in range(days):
                if season.is_completed:
                    break
                total += league.simulate_days(season, 1)
                self.progress.emit(d + 1, days, f"Dia {season.current_week} · {season.current_phase}")
            self.done.emit(total)
        except Exception as exc:
            log.error("Erro ao simular temporada: %s\n%s", exc, traceback.format_exc())
            self.failed.emit(str(exc))
        finally:
            session.close()


class WorkerThread(QObject):
    """Cria uma QThread e move o worker para ela."""

    def __init__(self, worker: QObject, parent=None):
        super().__init__(parent)
        self.thread = QThread()
        self.worker = worker
        worker.moveToThread(self.thread)
        self.thread.start()

    def stop(self) -> None:
        self.thread.quit()
        self.thread.wait(3000)
