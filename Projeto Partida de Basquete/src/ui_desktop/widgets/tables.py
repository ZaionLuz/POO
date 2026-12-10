"""Tabela ordenável genérica (QTableView + modelo) com formatação por coluna."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableView

from ..theme.manager import palette


@dataclass
class Column:
    key: str
    title: str
    width: Optional[int] = None
    align: Qt.AlignmentFlag = Qt.AlignCenter
    fmt: Optional[Callable[[Any], str]] = None
    color: Optional[Callable[[Dict], Optional[str]]] = None
    bold: bool = False
    stretch: bool = False


class DictTableModel(QAbstractTableModel):
    def __init__(self, columns: List[Column]):
        super().__init__()
        self.columns = columns
        self.rows: List[Dict] = []

    def set_rows(self, rows: List[Dict]) -> None:
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):  # noqa: N802
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):  # noqa: N802
        return len(self.columns)

    def headerData(self, section, orientation, role=Qt.DisplayRole):  # noqa: N802
        if orientation == Qt.Horizontal:
            if role == Qt.DisplayRole:
                return self.columns[section].title.upper()
            if role == Qt.TextAlignmentRole:
                return int(self.columns[section].align)
        return None

    def data(self, index, role=Qt.DisplayRole):
        row = self.rows[index.row()]
        col = self.columns[index.column()]
        value = row.get(col.key)
        if role == Qt.DisplayRole:
            if col.fmt:
                return col.fmt(value)
            if isinstance(value, float):
                return f"{value:.1f}"
            return "" if value is None else str(value)
        if role == Qt.UserRole:  # valor bruto para ordenação
            return value if value is not None else -1e9
        if role == Qt.TextAlignmentRole:
            return int(col.align | Qt.AlignVCenter)
        if role == Qt.ForegroundRole and col.color:
            c = col.color(row)
            return QColor(c) if c else None
        if role == Qt.FontRole and (col.bold or row.get("_bold")):
            f = QFont()
            f.setWeight(QFont.DemiBold)
            return f
        if role == Qt.BackgroundRole and row.get("_highlight"):
            c = QColor(palette().accent)
            c.setAlpha(28)
            return c
        return None

    def row_at(self, i: int) -> Dict:
        return self.rows[i]


class SortProxy(QSortFilterProxyModel):
    def lessThan(self, a, b):  # noqa: N802
        va, vb = a.data(Qt.UserRole), b.data(Qt.UserRole)
        try:
            return va < vb
        except TypeError:
            return str(va) < str(vb)


class DataTable(QTableView):
    row_activated = Signal(dict)
    row_selected = Signal(dict)

    def __init__(self, columns: List[Column], parent=None, sortable: bool = True):
        super().__init__(parent)
        self.model_ = DictTableModel(columns)
        self.proxy = SortProxy()
        self.proxy.setSourceModel(self.model_)
        self.setModel(self.proxy)
        self.setSortingEnabled(sortable)
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(36)
        hh = self.horizontalHeader()
        hh.setHighlightSections(False)
        hh.setSortIndicatorShown(sortable)
        hh.setSortIndicator(-1, Qt.AscendingOrder)  # mantém a ordem original até o usuário clicar
        for i, c in enumerate(columns):
            if c.stretch:
                hh.setSectionResizeMode(i, QHeaderView.Stretch)
            elif c.width:
                hh.setSectionResizeMode(i, QHeaderView.Fixed)
                self.setColumnWidth(i, c.width)
            else:
                hh.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        self.doubleClicked.connect(lambda idx: self.row_activated.emit(self._row(idx)))
        self.clicked.connect(lambda idx: self.row_selected.emit(self._row(idx)))

    def _row(self, proxy_index) -> Dict:
        return self.model_.row_at(self.proxy.mapToSource(proxy_index).row())

    def set_rows(self, rows: List[Dict]) -> None:
        self.model_.set_rows(rows)

    def selected_row(self) -> Optional[Dict]:
        idx = self.selectionModel().selectedRows()
        return self._row(idx[0]) if idx else None
