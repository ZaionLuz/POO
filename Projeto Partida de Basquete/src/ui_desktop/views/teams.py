"""Gerenciar times: lista com escudos/cores, elenco ordenável, perfil do jogador com radar."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QSplitter,
                               QVBoxLayout, QWidget)

from src.services.league_service import LeagueService
from src.storage.models import Player, Team

from ..theme.manager import palette
from ..theme.tokens import SP2, SP3, SP4
from ..viewmodels import queries
from ..widgets.charts import RadarChart
from ..widgets.common import Card, IconButton, PageHeader, StatTile, TeamBadge, hbox, label, vbox
from ..widgets.tables import Column, DataTable
from .base import Page
from .editors import PlayerEditor, TeamEditor


def ovr_color(row):
    v = row.get("ovr") or 0
    p = palette()
    return p.gold if v >= 75 else (p.success if v >= 68 else None)


class TeamListItem(QWidget):
    def __init__(self, team: Team, record: str, rating: int):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(SP2, 6, SP2, 6)
        lay.setSpacing(SP2)
        lay.addWidget(TeamBadge(team.abbreviation, team.primary_color, team.secondary_color, 36))
        name = label(f"{team.city} {team.name}")
        name.setStyleSheet("font-weight:600;")
        lay.addLayout(vbox(name, label(f"{team.abbreviation} · {record or 'sem jogos'}", "Faint"), spacing=0), 1)
        r = label(str(rating))
        r.setStyleSheet("font-family:'Space Grotesk'; font-weight:700;")
        lay.addWidget(r)


class TeamsView(Page):
    def __init__(self, ctx, nav, parent=None):
        super().__init__(ctx, nav, scroll=False, parent=parent)
        header = PageHeader("Times", "Elencos, atributos e edição")
        new = IconButton("Novo time", "plus")
        new.clicked.connect(self._new_team)
        header.actions.addWidget(new)
        self.layout_.addWidget(header)

        split = QSplitter(Qt.Horizontal)
        split.setHandleWidth(SP3)
        left = Card(padding=SP2)
        self.search = QLineEdit(); self.search.setPlaceholderText("Buscar time...")
        self.search.textChanged.connect(self._filter)
        self.list = QListWidget()
        self.list.currentRowChanged.connect(self._select_team)
        left.add(self.search); left.add(self.list)
        left.setMinimumWidth(260); left.setMaximumWidth(340)
        split.addWidget(left)

        right = QWidget()
        rv = QVBoxLayout(right); rv.setContentsMargins(0, 0, 0, 0); rv.setSpacing(SP3)
        self.team_head = Card(padding=SP3)
        self.team_head.setObjectName("TeamHead")
        self.badge = TeamBadge("", "#333", "#fff", 72)
        self.team_name = label("", "H1")
        self.team_info = label("", "Muted")
        self.edit_team = IconButton("Editar time", "pencil")
        self.edit_team.clicked.connect(self._edit_team)
        self.team_head.add(hbox(self.badge, vbox(self.team_name, self.team_info, spacing=2), None, self.edit_team))
        tiles = QHBoxLayout(); tiles.setSpacing(SP2)
        self.t_ovr = StatTile("Força", "-"); self.t_rec = StatTile("Campanha", "-")
        self.t_age = StatTile("Idade média", "-"); self.t_star = StatTile("Destaque", "-")
        for t in (self.t_ovr, self.t_rec, self.t_age, self.t_star):
            tiles.addWidget(t, 1)
        self.team_head.add(tiles)
        rv.addWidget(self.team_head)

        lower = QSplitter(Qt.Horizontal)
        roster_card = Card("Elenco", "Clique no cabeçalho para ordenar · duplo clique para editar")
        self.roster = DataTable([
            Column("num", "#", 44), Column("name", "Jogador", 190, align=Qt.AlignLeft, bold=True),
            Column("pos", "POS", 52), Column("ovr", "OVR", 54, bold=True, color=ovr_color), Column("pot", "POT", 54),
            Column("age", "IDA", 50), Column("height", "ALT", 76), Column("sh3", "3PT", 50), Column("sh2", "2PT", 50),
            Column("pas", "PAS", 50), Column("defp", "DEF", 50), Column("reb", "REB", 50), Column("ppg", "PPJ", 56),
        ])
        self.roster.row_selected.connect(self._select_player)
        self.roster.row_activated.connect(lambda r: self._edit_player(r["id"]))
        roster_card.add(self.roster)
        lower.addWidget(roster_card)
        prof = Card("Perfil do jogador")
        self.p_name = label("Selecione um jogador", "H2")
        self.p_meta = label("", "Muted")
        self.radar = RadarChart()
        self.edit_player = IconButton("Editar atributos", "pencil", "Primary")
        self.edit_player.setEnabled(False)
        self.edit_player.clicked.connect(lambda: self._edit_player(self._player_id))
        prof.add(self.p_name); prof.add(self.p_meta); prof.add(self.radar); prof.add(self.edit_player)
        prof.setMinimumWidth(320); prof.setMaximumWidth(420)
        lower.addWidget(prof)
        lower.setStretchFactor(0, 3)
        rv.addWidget(lower, 1)
        split.addWidget(right)
        split.setStretchFactor(1, 1)
        self.layout_.addWidget(split, 1)
        self._teams, self._team, self._player_id = [], None, None

    def on_enter(self, team_id=None, **kw):
        s = self.ctx.session
        s.expire_all()
        season = LeagueService(s).current_season()
        records = queries.team_records(s, season)
        self._teams = queries.teams(s)
        cur = team_id or (self._team.id if self._team else None)
        self.list.blockSignals(True)
        self.list.clear()
        for t in self._teams:
            item = QListWidgetItem()
            item.setData(Qt.UserRole, t.id)
            item.setSizeHint(QSize(240, 56))
            self.list.addItem(item)
            self.list.setItemWidget(item, TeamListItem(t, records.get(t.id, ""), queries.team_rating(s, t.id)))
        self.list.blockSignals(False)
        idx = next((i for i, t in enumerate(self._teams) if t.id == cur), 0)
        self.list.setCurrentRow(idx)
        self._select_team(idx)
        self._records = records

    def _filter(self, text: str):
        for i in range(self.list.count()):
            t = self._teams[i]
            self.list.item(i).setHidden(text.lower() not in f"{t.city} {t.name} {t.abbreviation}".lower())

    def _select_team(self, row: int):
        if row < 0 or row >= len(self._teams):
            return
        t = self._teams[row]
        self._team = t
        s = self.ctx.session
        self.badge.set_team(t.abbreviation, t.primary_color, t.secondary_color)
        self.team_name.setText(f"{t.city} {t.name}")
        conf = {"East": "Leste", "West": "Oeste"}.get(t.conference, t.conference or "")
        self.team_info.setText(f"Conferência {conf} · {t.division or ''} · {t.arena or ''} · {t.championships or 0} títulos")
        self.team_head.setStyleSheet(f"QFrame#TeamHead {{ border-left: 4px solid {t.primary_color}; }}")
        rows = queries.roster_rows(s, t.id)
        self.roster.set_rows(rows)
        self.t_ovr.set(str(queries.team_rating(s, t.id)), "média dos 8 melhores")
        self.t_rec.set(getattr(self, "_records", {}).get(t.id, "—"), "temporada atual")
        ages = [r["age"] for r in rows if r["age"]]
        self.t_age.set(f"{sum(ages) / len(ages):.1f}" if ages else "-", f"{len(rows)} jogadores")
        if rows:
            star = max(rows, key=lambda r: r["ovr"])
            self.t_star.set(str(star["ovr"]), star["name"])
            self._select_player(star)

    def _select_player(self, row: dict):
        p = self.ctx.session.get(Player, row["id"])
        if not p:
            return
        self._player_id = p.id
        self.p_name.setText(p.full_name)
        self.p_meta.setText(f"#{p.jersey_number} · {queries.POSITION_NAMES.get(queries.pos(p), '')} · {p.age} anos · "
                            f"{(p.height_cm or 0) / 100:.2f} m · OVR {p.overall}")
        color = self._team.primary_color if self._team else "#E67E22"
        from ..widgets.common import team_accent
        self.radar.set_data(list(queries.ATTR_GROUPS.keys()), queries.radar_values(p),
                            team_accent(color, self._team.secondary_color if self._team else "#fff"))
        self.edit_player.setEnabled(True)

    def _edit_player(self, pid):
        p = self.ctx.session.get(Player, pid) if pid else None
        if p and PlayerEditor(self.ctx.session, p, self).exec():
            self.ctx.refresh("teams")
            self.on_enter(team_id=p.team_id)

    def _edit_team(self):
        if self._team and TeamEditor(self.ctx.session, self._team, self).exec():
            self.ctx.refresh("teams")
            self.on_enter(team_id=self._team.id)

    def _new_team(self):
        dlg = TeamEditor(self.ctx.session, None, self)
        if dlg.exec():
            self.ctx.refresh("teams")
            self.on_enter(team_id=dlg.team.id)
