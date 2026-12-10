"""Replays/Histórico: jogos salvos no banco, com filtro e acesso ao box score/shot chart/play-by-play."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QLineEdit, QMessageBox

from src.storage.models import Game

from ..theme.tokens import SP2
from ..viewmodels import queries
from ..widgets.common import Card, IconButton, PageHeader, hbox, label
from ..widgets.tables import Column, DataTable
from .base import Page


class HistoryView(Page):
    def __init__(self, ctx, nav, parent=None):
        super().__init__(ctx, nav, scroll=False, parent=parent)
        header = PageHeader("Histórico", "Todas as partidas salvas · reabra o play-by-play e o shot chart")
        self.layout_.addWidget(header)
        card = Card()
        self.search = QLineEdit(); self.search.setPlaceholderText("Filtrar por sigla (ex.: LAL)")
        self.mode = QComboBox()
        for m in ("Todos", "Amistoso", "Temporada", "Playoffs"):
            self.mode.addItem(m)
        self.search.textChanged.connect(lambda _: self._apply())
        self.mode.currentIndexChanged.connect(lambda _: self._apply())
        self.open_btn = IconButton("Box score", "chart-bar", "Primary")
        self.chart_btn = IconButton("Shot chart", "target")
        self.pbp_btn = IconButton("Play-by-play", "list-ordered")
        self.del_btn = IconButton("Excluir", "trash-2", "Danger")
        self.open_btn.clicked.connect(lambda: self._open(0))
        self.chart_btn.clicked.connect(lambda: self._open(1))
        self.pbp_btn.clicked.connect(lambda: self._open(3))
        self.del_btn.clicked.connect(self._delete)
        card.add(hbox(self.search, self.mode, None, self.del_btn, self.pbp_btn, self.chart_btn, self.open_btn))
        self.table = DataTable([
            Column("date", "Data", 150), Column("mode", "Tipo", 110),
            Column("away", "Visitante", 100), Column("score", "Placar", 110, bold=True), Column("home", "Mandante", 100),
            Column("winner", "Vencedor", 100), Column("ot", "", 50), Column("mvp", "MVP", stretch=True, align=Qt.AlignLeft),
        ])
        self.table.row_activated.connect(lambda r: nav.go("boxscore", game_id=r["id"]))
        card.add(self.table)
        self.empty = label("Nenhuma partida salva ainda.", "Muted")
        card.add(self.empty)
        self.layout_.addWidget(card, 1)
        self._rows = []

    def on_enter(self, **kw):
        self.ctx.session.expire_all()
        self._rows = queries.game_rows(self.ctx.session)
        self._apply()

    def _apply(self):
        text = self.search.text().strip().upper()
        mode = self.mode.currentText()
        rows = [r for r in self._rows if (not text or text in (r["home"] + r["away"]))
                and (mode == "Todos" or r["mode"] == mode)]
        self.table.set_rows(rows)
        self.empty.setVisible(not rows)

    def _open(self, tab: int):
        r = self.table.selected_row()
        if not r:
            self.nav.error("Selecione uma partida na lista.", "Histórico")
            return
        self.nav.go("boxscore", game_id=r["id"], tab=tab)

    def _delete(self):
        r = self.table.selected_row()
        if not r:
            return
        if QMessageBox.question(self, "Excluir partida", f"Excluir {r['away']} @ {r['home']} ({r['score']})?") != QMessageBox.Yes:
            return
        g = self.ctx.session.get(Game, r["id"])
        from src.storage.models import ScheduledGame
        if self.ctx.session.query(ScheduledGame).filter(ScheduledGame.game_db_id == g.id).count():
            self.nav.error("Jogos de temporada não podem ser excluídos (afetam a classificação).", "Histórico")
            return
        self.ctx.session.delete(g)
        self.ctx.session.commit()
        self.ctx.refresh("games")
        self.on_enter()
