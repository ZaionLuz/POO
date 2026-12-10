"""Jogo ao vivo: placar broadcast, quadra animada, feed, momentum e controles do técnico."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                               QMessageBox, QSizePolicy, QTabWidget, QVBoxLayout, QWidget)

from ..theme.manager import palette
from ..theme.tokens import SP2, SP3, SP4
from ..viewmodels.live_game import LiveGameController
from ..widgets.broadcast import MomentumBar, Scoreboard
from ..widgets.common import Card, Divider, IconButton, Segmented, hbox, label, team_accent, vbox
from ..widgets.court import CourtWidget
from ..widgets.feed import PlayFeed
from ..widgets.tables import Column, DataTable
from .base import Page

PLAY_NAMES = {
    "transition": "Contra-ataque", "half_court": "Ataque posicional", "pick_and_roll": "Pick and roll",
    "iso": "Isolação", "post_up": "Jogo de costas", "spot_up": "Catch & shoot", "cut": "Corte",
    "off_screen": "Saída de bloqueio", "handoff": "Handoff", "putback": "Rebote e cesta", "free_throw": "Lance livre",
}
SHOT_NAMES = {"layup": "bandeja", "dunk": "enterrada", "mid_range": "meia distância", "three": "bola de 3",
              "free_throw": "lance livre"}


def describe(play: dict, home_abbr: str, away_abbr: str) -> str:
    team = home_abbr if play.get("offense_home") else away_abbr
    who = play.get("shooter") or "—"
    kind = PLAY_NAMES.get(play.get("play_type"), "Jogada")
    shot = SHOT_NAMES.get(play.get("shot_type"), "arremesso")
    if play.get("blocked"):
        return f"{team} · {who} tenta {shot} — toco de {play.get('defender')}!"
    if play.get("made"):
        assist = f" (assist. {play['assist']})" if play.get("assist") else ""
        return f"{team} · {kind}: {who} converte {shot}{assist}"
    if play.get("shot_type"):
        reb = ""
        if play.get("rebound"):
            reb = f" · rebote {'ofensivo' if play.get('rebound_type') == 'offensive' else 'defensivo'} de {play['rebound']}"
        return f"{team} · {who} erra {shot}{reb}"
    return f"{team} · posse sem arremesso"


class LiveGameView(Page):
    def __init__(self, ctx, nav, parent=None):
        super().__init__(ctx, nav, scroll=False, parent=parent)
        self.layout_.setSpacing(SP3)
        self.ctl = LiveGameController(ctx, self)
        self.meta = {}
        self.snapshot = {}
        self.game_id = None
        self.score_series = []
        self.momentum_series = []

        self.scoreboard = Scoreboard()
        self.layout_.addWidget(self.scoreboard)

        body = QHBoxLayout()
        body.setSpacing(SP3)
        left = QVBoxLayout()
        left.setSpacing(SP2)
        court_card = Card(padding=SP2)
        self.court = CourtWidget("live")
        court_card.add(self.court)
        self.momentum = MomentumBar()
        court_card.add(self.momentum)
        left.addWidget(court_card, 1)
        body.addLayout(left, 1)

        self.side = QTabWidget()
        self.side.setMinimumWidth(340)
        self.side.setMaximumWidth(420)
        self.feed = PlayFeed()
        self.side.addTab(self.feed, "Lances")
        self.side.addTab(self._build_lineups(), "Quadra")
        self.mini_box = DataTable([
            Column("name", "Jogador", stretch=True, align=Qt.AlignLeft), Column("pts", "PTS", 44, bold=True),
            Column("reb", "REB", 44), Column("ast", "AST", 44), Column("min", "MIN", 50),
        ])
        box_w = QWidget()
        bl = QVBoxLayout(box_w); bl.setContentsMargins(0, SP2, 0, 0)
        self.box_team = QComboBox()
        self.box_team.currentIndexChanged.connect(lambda _: self._render_box())
        bl.addWidget(self.box_team)
        bl.addWidget(self.mini_box)
        self.side.addTab(box_w, "Estatísticas")
        side_card = Card(padding=SP2)
        side_card.add(self.side)
        side_card.setMaximumWidth(440)
        body.addWidget(side_card)
        self.layout_.addLayout(body, 1)

        # controles
        bar = QFrame(); bar.setObjectName("Card")
        h = QHBoxLayout(bar)
        h.setContentsMargins(SP3, SP2, SP3, SP2)
        h.setSpacing(SP2)
        self.play_btn = IconButton("Jogar", "play", "Primary")
        self.play_btn.setMinimumWidth(116)
        self.play_btn.clicked.connect(lambda: self.ctl.set_running(not self.ctl.running))
        self.step_btn = IconButton("Próxima", "skip-forward")
        self.step_btn.clicked.connect(self.ctl.next_play)
        self.speed = Segmented(["1x", "2x", "4x", "Máx"], ctx.settings.get("game/default_speed"))
        self.speed.changed.connect(self.ctl.set_speed)
        self.q_btn = IconButton("Quarto", "chevrons-right")
        self.q_btn.clicked.connect(self.ctl.sim_quarter)
        self.g_btn = IconButton("Jogo", "fast-forward")
        self.g_btn.clicked.connect(self.ctl.sim_game)
        self.to_home = IconButton("Tempo", "hand")
        self.to_away = IconButton("Tempo", "hand")
        self.to_home.clicked.connect(lambda: self.ctl.timeout(True))
        self.to_away.clicked.connect(lambda: self.ctl.timeout(False))
        self.box_btn = IconButton("Box score", "chart-bar", "Primary")
        self.box_btn.clicked.connect(lambda: self.nav.go("boxscore", game_id=self.game_id))
        self.box_btn.hide()
        self.exit_btn = IconButton("Sair", "x", "Ghost")
        self.exit_btn.clicked.connect(self._exit)
        self.step_btn.setToolTip("Simular só a próxima posse")
        self.q_btn.setToolTip("Simular até o fim do quarto")
        self.g_btn.setToolTip("Simular até o fim do jogo")
        for b in self.speed.buttons:
            b.setMinimumWidth(46)
        for w in (self.play_btn, self.step_btn, self.speed, self.q_btn, self.g_btn):
            h.addWidget(w)
        h.addStretch(1)
        for w in (self.to_away, self.to_home, self.box_btn, self.exit_btn):
            h.addWidget(w)
        self.layout_.addWidget(bar)

        self.ctl.ready.connect(self._on_ready)
        self.ctl.play.connect(self._on_play)
        self.ctl.event.connect(self._on_event)
        self.ctl.finished.connect(self._on_finished)
        self.ctl.failed.connect(lambda m: self.nav.error(m, "Jogo ao vivo"))
        self.ctl.running_changed.connect(self._on_running)
        self.court.play_animation_finished.connect(self.ctl.animation_done)

    # ------------------------------------------------------------- layout
    def _build_lineups(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, SP2, 0, 0)
        v.setSpacing(SP2)
        self.sub_team = QComboBox()
        self.on_court = QListWidget()
        self.bench = QListWidget()
        for lst in (self.on_court, self.bench):
            lst.setMinimumHeight(150)
        self.sub_btn = IconButton("Substituir", "repeat", "Primary")
        self.sub_btn.clicked.connect(self._substitute)
        self.sub_team.currentIndexChanged.connect(lambda _: self._render_lineups())
        v.addWidget(self.sub_team)
        v.addWidget(label("EM QUADRA (sai)", "Overline"))
        v.addWidget(self.on_court, 1)
        v.addWidget(label("BANCO (entra)", "Overline"))
        v.addWidget(self.bench, 1)
        v.addWidget(self.sub_btn)
        return w

    # --------------------------------------------------------- ciclo de vida
    def on_enter(self, home_id=None, away_id=None, scheduled_id=None, **kw):
        if home_id is None:
            if not self.ctl.active and not self.meta:
                self.nav.go("match")
            return
        if self.ctl.active and not self.ctl.done:
            r = QMessageBox.question(self, "Partida em andamento", "Abandonar a partida atual e começar outra?")
            if r != QMessageBox.Yes:
                return
        self.feed.clear()
        self.court.clear_marks()
        self.game_id = None
        self.box_btn.hide()
        self.score_series, self.momentum_series = [], []
        self.speed.set_current(self.ctx.settings.get("game/default_speed"))
        self.ctl.speed = self.speed.current
        self._set_controls(True)
        self.ctl.start(home_id, away_id, scheduled_id)

    def can_leave(self) -> bool:
        if self.ctl.active and not self.ctl.done:
            r = QMessageBox.question(self, "Sair da partida",
                                     "A partida ainda não terminou e não será salva. Sair mesmo assim?")
            if r != QMessageBox.Yes:
                return False
            self.ctl.set_running(False)
            self.ctl.active = False
        return True

    def _exit(self):
        if self.can_leave():
            self.nav.back()

    def shutdown(self):
        self.ctl.shutdown()

    # ------------------------------------------------------------ eventos
    def _on_ready(self, meta: dict, snap: dict):
        self.meta = meta
        h, a = meta["home"], meta["away"]
        ha, aa = team_accent(h["color"], h["sec"]), team_accent(a["color"], a["sec"])
        self.scoreboard.set_teams({"abbr": h["abbr"], "name": h["name"], "color": h["color"], "sec": h["sec"]},
                                  {"abbr": a["abbr"], "name": a["name"], "color": a["color"], "sec": a["sec"]})
        self.scoreboard.set_state(0, 0, 1, snap["clock"], snap["home_possession"], instant=True)
        self.court.set_teams(h["abbr"], ha, h["sec"], a["abbr"], aa, a["sec"])
        self.court.set_lineups(meta["home_lineup"], meta["away_lineup"], snap["home_possession"])
        self.momentum.set_teams(h["abbr"], ha, a["abbr"], aa)
        self.momentum.set_value(0, instant=True)
        for combo in (self.sub_team, self.box_team):
            combo.blockSignals(True)
            combo.clear()
            combo.addItem(h["name"], True)
            combo.addItem(a["name"], False)
            combo.blockSignals(False)
        self.snapshot = snap
        self._render_lineups()
        self.to_home.setText(f"Tempo {h['abbr']}")
        self.to_away.setText(f"Tempo {a['abbr']}")
        self.ctx.sound.play("whistle")
        self.feed.add_play({"kind": "period", "quarter": 1, "clock": snap["clock"],
                            "_text": f"Bola ao alto! {h['abbr'] if snap['home_possession'] else a['abbr']} ganha a posse.",
                            "_color": palette().gold})

    def _decorate(self, play: dict) -> dict:
        h, a = self.meta["home"], self.meta["away"]
        play = dict(play)
        play["_text"] = describe(play, h["abbr"], a["abbr"])
        play["_color"] = team_accent(h["color"], h["sec"]) if play.get("offense_home") else team_accent(a["color"], a["sec"])
        return play

    def _on_play(self, play: dict, snap: dict, duration: int):
        self.snapshot = snap
        self.court.set_lineups(snap["home_lineup"], snap["away_lineup"], play.get("offense_home", True))
        self.court.animate_play(play, duration)
        delay = int(duration * 0.82)
        QTimer.singleShot(delay, lambda: self._apply_play(play, snap))

    def _apply_play(self, play: dict, snap: dict):
        self.scoreboard.shot_clock = 24
        self.scoreboard.set_state(play["home_score"], play["away_score"], play["quarter"], play["clock"],
                                  snap["home_possession"], snap["home_timeouts"], snap["away_timeouts"])
        self.momentum.set_value(play.get("momentum", 0))
        self.feed.add_play(self._decorate(play))
        self.score_series.append(play["home_score"] - play["away_score"])
        if play.get("made"):
            big = play.get("shot_type") in ("dunk", "three") or play.get("blocked")
            self.ctx.sound.play("swish")
            if big:
                self.ctx.sound.play("crowd")
        elif play.get("blocked"):
            self.ctx.sound.play("crowd")
        if play.get("injury"):
            self.ctx.sound.play("whistle")
            self._render_lineups()
        self._render_box()
        if self.side.currentIndex() == 1:
            self._render_lineups()

    def _on_event(self, ev: dict):
        kind = ev.get("kind")
        snap = ev.get("snapshot") or self.snapshot
        self.snapshot = snap
        if kind == "bulk":
            plays = [self._decorate(p) for p in ev.get("plays", [])]
            self.feed.set_plays(plays)
            from ..widgets.court import ShotMark
            self.court.set_marks([ShotMark(p["x"], p["y"], p["made"], p["offense_home"], p.get("points", 2), age=max(0, 13 - i))
                                  for i, p in enumerate(reversed([p for p in plays if p.get("x") is not None and p.get("shot_type") != "free_throw"][-14:]))])
            self.court.set_lineups(snap["home_lineup"], snap["away_lineup"], snap["home_possession"])
            last = plays[-1] if plays else None
            self.scoreboard.set_state(snap["home_score"], snap["away_score"], snap["quarter"], snap["clock"],
                                      snap["home_possession"], snap["home_timeouts"], snap["away_timeouts"])
            if last:
                self.momentum.set_value(last.get("momentum", 0))
            self._render_box()
            self._render_lineups()
        elif kind == "period":
            q = ev["quarter"]
            name = f"Fim do {q}º quarto" if q <= 4 else f"Fim da prorrogação {q - 4}"
            self.ctx.sound.play("buzzer")
            self.feed.add_play({"kind": "period", "quarter": q, "clock": "00:00", "_text": name,
                                "home_score": snap["home_score"], "away_score": snap["away_score"],
                                "_color": palette().gold})
            self.scoreboard.set_state(snap["home_score"], snap["away_score"], snap["quarter"], snap["clock"],
                                      snap["home_possession"], snap["home_timeouts"], snap["away_timeouts"])
        elif kind == "timeout":
            team = self.meta["home" if ev["home"] else "away"]
            self.ctx.sound.play("whistle")
            self.feed.add_play({"kind": "timeout", "quarter": snap["quarter"], "clock": snap["clock"],
                                "_text": f"Pedido de tempo: {team['name']}", "_color": team["color"]})
            self.scoreboard.set_state(snap["home_score"], snap["away_score"], snap["quarter"], snap["clock"],
                                      snap["home_possession"], snap["home_timeouts"], snap["away_timeouts"])
        elif kind == "sub":
            team = self.meta["home" if ev["home"] else "away"]
            self.feed.add_play({"kind": "sub", "quarter": snap["quarter"], "clock": snap["clock"],
                                "_text": f"{team['abbr']}: entra {ev['in']}, sai {ev['out']}", "_color": team["color"]})
            self.court.set_lineups(snap["home_lineup"], snap["away_lineup"], snap["home_possession"])
            self._render_lineups()

    def _on_finished(self, result: dict, game_id: int):
        self.game_id = game_id
        snap = self.snapshot
        self.scoreboard.set_state(result["home_score"], result["away_score"], snap.get("quarter", 4), "00:00",
                                  snap.get("home_possession", True), status="FINAL")
        self.ctx.sound.play("buzzer")
        winner = result["winner"]
        self.feed.add_play({"kind": "period", "quarter": snap.get("quarter", 4), "clock": "FINAL",
                            "_text": f"Fim de jogo! {winner} vence. MVP: {result['mvp']} ({result['mvp_points']} pts)",
                            "home_score": result["home_score"], "away_score": result["away_score"],
                            "_color": palette().gold})
        self._set_controls(False)
        self.box_btn.show()
        self.ctx.refresh("games")

    def _on_running(self, run: bool):
        self.play_btn.setText("Pausar" if run else "Jogar")
        self.play_btn.set_icon_name("pause" if run else "play")
        self.step_btn.setEnabled(not run and not self.ctl.done)

    def _set_controls(self, enabled: bool):
        for w in (self.play_btn, self.step_btn, self.q_btn, self.g_btn, self.to_home, self.to_away, self.sub_btn, self.speed):
            w.setEnabled(enabled)

    # -------------------------------------------------------------- painéis
    def _render_lineups(self):
        if not self.meta or not self.snapshot:
            return
        home = self.sub_team.currentData()
        side = "home" if home else "away"
        on = set(self.snapshot.get(f"{side}_on_court", []))
        box = {p["name"]: p for p in (self.snapshot.get("box") or {}).get(side, {}).get("players", [])}
        self.on_court.clear()
        self.bench.clear()
        for pl in self.meta[side]["roster"]:
            b = box.get(pl["name"], {})
            text = f"#{pl['number']:>2}  {pl['name']}  ·  {pl['pos']}  ·  {b.get('pts', 0)} pts  {b.get('pf', 0)} F"
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, pl["name"])
            (self.on_court if pl["name"] in on else self.bench).addItem(item)

    def _substitute(self):
        out_i, in_i = self.on_court.currentItem(), self.bench.currentItem()
        if not out_i or not in_i:
            self.nav.error("Selecione quem sai (em quadra) e quem entra (banco).", "Substituição")
            return
        self.ctl.substitute(bool(self.sub_team.currentData()), out_i.data(Qt.UserRole), in_i.data(Qt.UserRole))

    def _render_box(self):
        if not self.snapshot.get("box"):
            return
        side = "home" if self.box_team.currentData() in (True, None) else "away"
        rows = [dict(p) for p in self.snapshot["box"][side]["players"]]
        on = set(self.snapshot.get(f"{side}_on_court", []))
        for r in rows:
            r["_highlight"] = r["name"] in on
        rows.sort(key=lambda r: (-r["pts"], -r["min"]))
        self.mini_box.set_rows(rows)
