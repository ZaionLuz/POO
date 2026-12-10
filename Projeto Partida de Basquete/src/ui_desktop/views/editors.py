"""Diálogos de edição: jogador (sliders + radar ao vivo) e time (nome, sigla, cores)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QColorDialog, QComboBox, QDialog, QFormLayout, QGridLayout, QHBoxLayout,
                               QLineEdit, QMessageBox, QPushButton, QScrollArea, QSlider, QSpinBox,
                               QVBoxLayout, QWidget)

from src.storage.models import Coach, Player, PositionEnum, Team

from ..theme.tokens import SP2, SP3, SP4
from ..viewmodels import queries
from ..widgets.charts import RadarChart
from ..widgets.common import IconButton, TeamBadge, hbox, label, vbox


class PlayerEditor(QDialog):
    def __init__(self, session, player: Player, parent=None):
        super().__init__(parent)
        self.session, self.player = session, player
        self.setWindowTitle(f"Editar jogador · {player.full_name}")
        self.resize(980, 680)
        root = QHBoxLayout(self)
        root.setContentsMargins(SP4, SP4, SP4, SP4)
        root.setSpacing(SP4)

        left = QVBoxLayout()
        left.setSpacing(SP3)
        team = player.team
        badge = TeamBadge(team.abbreviation if team else "FA", team.primary_color if team else "#555",
                          team.secondary_color if team else "#fff", 56)
        self.title = label(player.full_name, "H2")
        self.ovr = label("")
        self.ovr.setStyleSheet("font-family:'Space Grotesk'; font-size:36px; font-weight:700; color:#E67E22;")
        left.addLayout(hbox(badge, vbox(self.title, label(f"{queries.POSITION_NAMES.get(queries.pos(player), '')} · {player.age} anos", "Muted"), spacing=0), None, vbox(label("OVR", "Overline"), self.ovr, spacing=0)))
        form = QFormLayout()
        form.setSpacing(SP2)
        self.first = QLineEdit(player.first_name)
        self.last = QLineEdit(player.last_name)
        self.number = QSpinBox(); self.number.setRange(0, 99); self.number.setValue(player.jersey_number or 0)
        self.position = QComboBox()
        for code, name in queries.POSITION_NAMES.items():
            self.position.addItem(f"{code} · {name}", code)
        self.position.setCurrentIndex(self.position.findData(queries.pos(player)))
        self.age = QSpinBox(); self.age.setRange(18, 45); self.age.setValue(player.age or 25)
        self.height = QSpinBox(); self.height.setRange(165, 235); self.height.setSuffix(" cm"); self.height.setValue(player.height_cm or 200)
        form.addRow("Nome", self.first)
        form.addRow("Sobrenome", self.last)
        form.addRow("Número", self.number)
        form.addRow("Posição", self.position)
        form.addRow("Idade", self.age)
        form.addRow("Altura", self.height)
        left.addLayout(form)
        self.radar = RadarChart()
        self.radar.setMinimumSize(320, 300)
        left.addWidget(self.radar, 1)
        root.addLayout(left, 2)

        right = QVBoxLayout()
        area = QScrollArea(); area.setWidgetResizable(True)
        inner = QWidget(); grid = QGridLayout(inner)
        grid.setVerticalSpacing(6); grid.setHorizontalSpacing(SP2)
        self.sliders = {}
        row = 0
        for group, keys in queries.ATTR_GROUPS.items():
            grid.addWidget(label(group.upper(), "Overline"), row, 0, 1, 3)
            row += 1
            for k in keys:
                s = QSlider(Qt.Horizontal); s.setRange(25, 99); s.setValue(int(getattr(player, k) or 50))
                val = label(str(s.value())); val.setFixedWidth(28); val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                s.valueChanged.connect(lambda v, lb=val: (lb.setText(str(v)), self._refresh()))
                grid.addWidget(label(queries.ATTR_LABELS.get(k, k)), row, 0)
                grid.addWidget(s, row, 1)
                grid.addWidget(val, row, 2)
                self.sliders[k] = s
                row += 1
        grid.setColumnStretch(1, 1)
        area.setWidget(inner)
        right.addWidget(area, 1)
        cancel = QPushButton("Cancelar"); cancel.clicked.connect(self.reject)
        save = IconButton("Salvar", "save", "Primary"); save.clicked.connect(self._save)
        right.addLayout(hbox(None, cancel, save))
        root.addLayout(right, 3)
        self._original = queries.radar_values(player)
        self._refresh(animate=False)

    def _values(self) -> dict:
        return {k: s.value() for k, s in self.sliders.items()}

    def _refresh(self, animate: bool = True):
        vals = self._values()
        groups = [sum(vals[k] for k in keys) / len(keys) for keys in queries.ATTR_GROUPS.values()]
        self.radar.set_data(list(queries.ATTR_GROUPS.keys()), groups, "#E67E22", compare=self._original, animate=animate)
        self.ovr.setText(str(int(round(sum(vals.values()) / len(vals)))))

    def _save(self):
        p = self.player
        if not self.first.text().strip() or not self.last.text().strip():
            QMessageBox.warning(self, "Dados inválidos", "Nome e sobrenome são obrigatórios.")
            return
        clash = self.session.query(Player).filter(Player.team_id == p.team_id, Player.jersey_number == self.number.value(),
                                                  Player.id != p.id).first()
        if clash:
            QMessageBox.warning(self, "Número em uso", f"O número {self.number.value()} já é de {clash.full_name}.")
            return
        p.first_name, p.last_name = self.first.text().strip(), self.last.text().strip()
        p.jersey_number, p.age, p.height_cm = self.number.value(), self.age.value(), self.height.value()
        p.position = PositionEnum(self.position.currentData())
        for k, v in self._values().items():
            setattr(p, k, v)
        p.overall = queries.compute_overall(p)
        self.session.commit()
        self.accept()


class TeamEditor(QDialog):
    def __init__(self, session, team: Team | None = None, parent=None):
        super().__init__(parent)
        self.session, self.team = session, team
        self.setWindowTitle("Editar time" if team else "Novo time")
        self.resize(520, 520)
        v = QVBoxLayout(self)
        v.setContentsMargins(SP4, SP4, SP4, SP4)
        v.setSpacing(SP3)
        self.primary = team.primary_color if team else "#E67E22"
        self.secondary = team.secondary_color if team else "#FFFFFF"
        self.badge = TeamBadge(team.abbreviation if team else "NEW", self.primary, self.secondary, 96)
        v.addLayout(hbox(None, self.badge, None))
        form = QFormLayout(); form.setSpacing(SP2)
        self.city = QLineEdit(team.city if team else "")
        self.name = QLineEdit(team.name if team else "")
        self.abbr = QLineEdit(team.abbreviation if team else ""); self.abbr.setMaxLength(3)
        self.abbr.textChanged.connect(lambda t: self._preview())
        self.conf = QComboBox(); self.conf.addItem("Leste", "East"); self.conf.addItem("Oeste", "West")
        if team and team.conference == "West":
            self.conf.setCurrentIndex(1)
        self.arena = QLineEdit(team.arena if team and team.arena else "")
        self.c1 = QPushButton(); self.c2 = QPushButton()
        self.c1.clicked.connect(lambda: self._pick(True)); self.c2.clicked.connect(lambda: self._pick(False))
        form.addRow("Cidade", self.city)
        form.addRow("Nome", self.name)
        form.addRow("Sigla (3 letras)", self.abbr)
        form.addRow("Conferência", self.conf)
        form.addRow("Ginásio", self.arena)
        form.addRow("Cor primária", self.c1)
        form.addRow("Cor secundária", self.c2)
        v.addLayout(form)
        v.addStretch(1)
        cancel = QPushButton("Cancelar"); cancel.clicked.connect(self.reject)
        save = IconButton("Salvar", "save", "Primary"); save.clicked.connect(self._save)
        v.addLayout(hbox(None, cancel, save))
        self._preview()

    def _pick(self, primary: bool):
        cur = QColor(self.primary if primary else self.secondary)
        c = QColorDialog.getColor(cur, self, "Escolha a cor")
        if c.isValid():
            if primary:
                self.primary = c.name().upper()
            else:
                self.secondary = c.name().upper()
            self._preview()

    def _preview(self):
        self.badge.set_team(self.abbr.text().upper() or "NEW", self.primary, self.secondary)
        for b, c in ((self.c1, self.primary), (self.c2, self.secondary)):
            b.setText(c)
            b.setStyleSheet(f"background:{c}; color:{'#000' if QColor(c).lightness() > 150 else '#fff'};")

    def _save(self):
        city, name, abbr = self.city.text().strip(), self.name.text().strip(), self.abbr.text().strip().upper()
        if not city or not name or len(abbr) != 3:
            QMessageBox.warning(self, "Dados inválidos", "Informe cidade, nome e uma sigla de 3 letras.")
            return
        q = self.session.query(Team).filter((Team.abbreviation == abbr) | (Team.name == name))
        if self.team:
            q = q.filter(Team.id != self.team.id)
        if q.first():
            QMessageBox.warning(self, "Duplicado", "Já existe um time com esse nome ou sigla.")
            return
        t = self.team or Team()
        t.city, t.name, t.abbreviation = city, name, abbr
        t.conference = self.conf.currentData()
        t.arena = self.arena.text().strip()
        t.primary_color, t.secondary_color = self.primary, self.secondary
        if not self.team:
            self.session.add(t)
            self.session.flush()
            self._create_roster(t)
            self.session.add(Coach(team_id=t.id, name=f"Coach {name}"))
        self.session.commit()
        self.team = t
        self.accept()

    def _create_roster(self, team: Team):
        """Novo time nasce com 12 jogadores genéricos (editáveis depois)."""
        import random
        from src.storage.seed import FIRST_NAMES, LAST_NAMES
        rng = random.Random(team.id)
        for i in range(12):
            pos = ["PG", "SG", "SF", "PF", "C"][i % 5]
            attrs = {k: rng.randint(45, 75) for keys in queries.ATTR_GROUPS.values() for k in keys}
            p = Player(team_id=team.id, first_name=rng.choice(FIRST_NAMES), last_name=rng.choice(LAST_NAMES),
                       jersey_number=i * 7 % 100, position=PositionEnum(pos), age=rng.randint(20, 33),
                       height_cm=rng.randint(185, 215), weight_kg=rng.randint(85, 120), **attrs)
            p.overall = queries.compute_overall(p)
            p.potential = min(99, p.overall + rng.randint(0, 12))
            self.session.add(p)
