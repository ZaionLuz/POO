"""Liga/Temporada: classificação por conferência, calendário, playoffs em chave e simulação em lote."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QHBoxLayout, QMessageBox, QProgressBar, QTabWidget, QVBoxLayout, QWidget)

from src.services.league_service import LeagueService
from src.storage.models import Season, Team

from ..theme.manager import palette
from ..theme.tokens import SP2, SP3
from ..viewmodels.workers import LeagueWorker, WorkerThread
from ..widgets.bracket import BracketWidget
from ..widgets.common import Card, IconButton, PageHeader, StatTile, label
from ..widgets.tables import Column, DataTable
from .base import Page


def standings_cols():
    return [
        Column("rank", "#", 40), Column("name", "Time", stretch=True, align=Qt.AlignLeft, bold=True),
        Column("w", "V", 50), Column("l", "D", 50), Column("pct", "%", 64, fmt=lambda v: f"{v:.3f}".lstrip("0") if v < 1 else "1.000"),
        Column("gb", "JA", 54, fmt=lambda v: "-" if not v else f"{v:.1f}"), Column("ppg", "PPJ", 64),
        Column("oppg", "PSJ", 64), Column("net", "SALDO", 70, fmt=lambda v: f"{v:+.1f}",
                                         color=lambda r: palette().success if r["net"] > 0 else palette().danger),
    ]


class LeagueView(Page):
    _req_sim = Signal(int, int, object, int)

    def __init__(self, ctx, nav, parent=None):
        super().__init__(ctx, nav, scroll=False, parent=parent)
        self.header = PageHeader("Temporada", "")
        self.new_btn = IconButton("Nova temporada", "plus")
        self.day_btn = IconButton("Simular dia", "skip-forward")
        self.week_btn = IconButton("Simular semana", "chevrons-right")
        self.all_btn = IconButton("Simular tudo", "fast-forward")
        self.live_btn = IconButton("Próximo jogo ao vivo", "play", "Primary")
        for b in (self.new_btn, self.day_btn, self.week_btn, self.all_btn, self.live_btn):
            self.header.actions.addWidget(b)
        self.new_btn.clicked.connect(self._new_season)
        self.day_btn.clicked.connect(lambda: self._simulate(1))
        self.week_btn.clicked.connect(lambda: self._simulate(7))
        self.all_btn.clicked.connect(lambda: self._simulate(400))
        self.live_btn.clicked.connect(self._live_next)
        self.layout_.addWidget(self.header)
        self.progress = QProgressBar(); self.progress.setTextVisible(False); self.progress.hide()
        self.progress_label = label("", "Faint"); self.progress_label.hide()
        self.layout_.addWidget(self.progress)
        self.layout_.addWidget(self.progress_label)

        tiles = QHBoxLayout(); tiles.setSpacing(SP3)
        self.t_phase = StatTile("Fase", "-", "", "calendar")
        self.t_day = StatTile("Dia", "-", "", "clock")
        self.t_games = StatTile("Jogos", "-", "", "chart-bar")
        self.t_champ = StatTile("Campeão", "-", "", "crown")
        for t in (self.t_phase, self.t_day, self.t_games, self.t_champ):
            tiles.addWidget(t, 1)
        self.layout_.addLayout(tiles)

        self.tabs = QTabWidget()
        st = QWidget(); sl = QHBoxLayout(st); sl.setContentsMargins(0, SP3, 0, 0); sl.setSpacing(SP3)
        self.east = DataTable(standings_cols()); self.west = DataTable(standings_cols())
        for title, table in (("Conferência Leste", self.east), ("Conferência Oeste", self.west)):
            c = Card(title, "Top 4 vão aos playoffs")
            c.add(table)
            table.row_activated.connect(lambda r: nav.go("teams", team_id=r["team_id"]))
            sl.addWidget(c, 1)
        self.tabs.addTab(st, "Classificação")
        self.calendar = DataTable([
            Column("day", "Dia", 56), Column("stage", "Fase", 120), Column("away", "Visitante", stretch=True, align=Qt.AlignRight),
            Column("score", "Placar", 110, bold=True), Column("home", "Mandante", stretch=True, align=Qt.AlignLeft),
            Column("status", "", 100, color=lambda r: palette().text_faint if r["status"] == "Agendado" else palette().success),
        ])
        self.calendar.row_activated.connect(self._open_calendar)
        cal = Card("Calendário", "Duplo clique: box score (jogos finalizados) ou jogar ao vivo (agendados)")
        cal.add(self.calendar)
        cw = QWidget(); cl = QVBoxLayout(cw); cl.setContentsMargins(0, SP3, 0, 0); cl.addWidget(cal)
        self.tabs.addTab(cw, "Calendário")
        self.bracket = BracketWidget()
        bc = Card("Playoffs", "Séries melhor de N (configurável) · 4 por conferência")
        bc.add(self.bracket)
        bw = QWidget(); bl = QVBoxLayout(bw); bl.setContentsMargins(0, SP3, 0, 0); bl.addWidget(bc)
        self.tabs.addTab(bw, "Playoffs")
        self.layout_.addWidget(self.tabs, 1)

        self.worker = LeagueWorker(ctx)
        self.thread = WorkerThread(self.worker, self)
        self._req_sim.connect(self.worker.simulate)
        self.worker.progress.connect(self._on_progress)
        self.worker.done.connect(self._on_done)
        self.worker.failed.connect(lambda m: (self._busy(False), nav.error(m, "Simulação da temporada")))
        self.season = None

    def shutdown(self):
        self.thread.stop()

    def league(self) -> LeagueService:
        return LeagueService(self.ctx.session, self.ctx.settings.game_settings(), self.ctx.settings.get("league/best_of"))

    def on_enter(self, create: bool = False, **kw):
        self.ctx.session.expire_all()
        self.season = self.league().current_season()
        if create and not self.season:
            self._new_season(confirm=False)
            return
        self._render()

    def _render(self):
        lg = self.league()
        season = self.season
        has = season is not None
        for b in (self.day_btn, self.week_btn, self.all_btn, self.live_btn):
            b.setEnabled(has and not season.is_completed)
        if not has:
            self.header.title.setText("Temporada")
            self.header.subtitle.setText("Nenhuma temporada ativa — crie uma para começar")
            for t in (self.t_phase, self.t_day, self.t_games, self.t_champ):
                t.set("-", "")
            self.east.set_rows([]); self.west.set_rows([]); self.calendar.set_rows([])
            self.bracket.set_data({}, {}, None)
            return
        phase = {"regular": "Temporada regular", "playoffs": "Playoffs", "offseason": "Encerrada"}.get(season.current_phase, season.current_phase)
        self.header.title.setText(season.name)
        self.header.subtitle.setText(f"{season.num_teams} times · {season.games_per_team} jogos por time · {phase}")
        sched = lg.schedule(season)
        played = sum(1 for g in sched if g.game_db_id)
        self.t_phase.set(phase.split()[0], phase)
        self.t_day.set(str(season.current_week or 0), f"próximo: {lg.next_day(season) or '-'}")
        self.t_games.set(f"{played}/{len(sched)}", "disputados")
        champ = season.champion
        self.t_champ.set(champ.abbreviation if champ else "-", f"{champ.city} {champ.name}" if champ else "a definir")
        for conf, table in (("East", self.east), ("West", self.west)):
            rows = lg.standings(season, conf)
            for i, r in enumerate(rows, 1):
                r["rank"] = i
                r["_highlight"] = i <= 4
            table.set_rows(rows)
        rows = []
        for g in sched:
            stage = "Regular" if g.stage == "regular" else {"SF": "Semifinal", "CF": "Final conf.", "F": "Final"}.get(g.stage, g.stage)
            rows.append({
                "id": g.id, "day": g.day, "stage": stage, "away": f"{g.away_team.city} {g.away_team.name}",
                "home": f"{g.home_team.city} {g.home_team.name}",
                "score": f"{g.game.away_score} - {g.game.home_score}" if g.game else "@",
                "status": "Final" if g.game else "Agendado", "game_id": g.game_db_id,
                "home_id": g.home_team_id, "away_id": g.away_team_id,
            })
        self.calendar.set_rows(rows)
        teams = {t.id: t for t in self.ctx.session.query(Team).all()}
        self.bracket.set_data(lg.series(season), teams, season.champion_team_id)

    def _new_season(self, confirm: bool = True):
        if confirm and self.season and not self.season.is_completed:
            r = QMessageBox.question(self, "Nova temporada", "Encerrar a temporada atual e criar uma nova?")
            if r != QMessageBox.Yes:
                return
        year = (self.season.year_start + 1) if self.season else 2026
        self.season = self.league().create_season(year)
        self.ctx.refresh("season")
        self._render()

    def _simulate(self, days: int):
        if not self.season:
            return
        self._busy(True)
        self.progress.setRange(0, days)
        self.progress.setValue(0)
        self._req_sim.emit(self.season.id, days, self.ctx.settings.game_settings(), self.ctx.settings.get("league/best_of"))

    def _busy(self, busy: bool):
        self.progress.setVisible(busy)
        self.progress_label.setVisible(busy)
        for b in (self.new_btn, self.day_btn, self.week_btn, self.all_btn, self.live_btn):
            b.setEnabled(not busy)

    def _on_progress(self, i: int, n: int, text: str):
        self.progress.setValue(i)
        self.progress_label.setText(text)

    def _on_done(self, games: int):
        self._busy(False)
        self.ctx.session.expire_all()
        self.season = self.ctx.session.get(Season, self.season.id)
        self.ctx.refresh("season")
        self._render()
        if self.season.is_completed:
            self.ctx.sound.play("crowd")
            self.tabs.setCurrentIndex(2)

    def _live_next(self):
        sg = self.league().next_game(self.season)
        if sg:
            self.nav.go("live", home_id=sg.home_team_id, away_id=sg.away_team_id, scheduled_id=sg.id)
        elif self.season.current_phase == "regular":
            self._simulate(1)

    def _open_calendar(self, row: dict):
        if row.get("game_id"):
            self.nav.go("boxscore", game_id=row["game_id"])
            return
        nxt = self.league().next_game(self.season)
        if nxt and nxt.id == row["id"]:
            self.nav.go("live", home_id=row["home_id"], away_id=row["away_id"], scheduled_id=row["id"])
        else:
            self.nav.error("Jogue os jogos na ordem do calendário: este ainda não é o próximo.", "Calendário")
