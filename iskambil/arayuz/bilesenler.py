"""Ortak arayüz parçaları: düğme, kutu, tablo, kart."""
import weakref
from PySide6.QtCore import (
    QMimeData,
    QAbstractTableModel, QModelIndex, QObject, QSize, QSortFilterProxyModel, Qt, Signal)
from PySide6.QtGui import QBrush, QColor, QDrag, QFont
from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView, QButtonGroup, QComboBox, QFrame, QGraphicsDropShadowEffect,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QStyle, QStyleOptionViewItem,
    QStyledItemDelegate, QTableView, QVBoxLayout, QWidget)

from iskambil.arayuz.tema import QC, _ICON_USERS, icon, set_icon


# ── Ortak bileşenler ─────────────────────────────────────────────────────────
def hbox(*items, spacing=8, margins=(0, 0, 0, 0)):
    lay = QHBoxLayout()
    lay.setSpacing(spacing)
    lay.setContentsMargins(*margins)
    for it in items:
        if it is None:
            lay.addStretch(1)
        elif isinstance(it, int):
            lay.addSpacing(it)
        elif isinstance(it, QWidget):
            lay.addWidget(it)
        else:
            lay.addLayout(it)
    return lay


def label(text="", name=None, wrap=False):
    lb = QLabel(text)
    if name:
        lb.setObjectName(name)
    if wrap:
        lb.setWordWrap(True)
    return lb


def panel(name="panel"):
    fr = QFrame()
    fr.setObjectName(name)
    return fr


def combo(values, width=None, editable=False):
    cb = QComboBox()
    cb.addItems(list(values))
    cb.setEditable(editable)
    if width:
        cb.setFixedWidth(width)
    if editable:
        cb.setInsertPolicy(QComboBox.NoInsert)
        comp = cb.completer()
        if comp:
            comp.setCaseSensitivity(Qt.CaseInsensitive)
            comp.setFilterMode(Qt.MatchContains)
    return cb


def line(width=None, placeholder="", text="", align=None, name=None):
    le = QLineEdit(text)
    le.setPlaceholderText(placeholder)
    if width:
        le.setFixedWidth(width)
    if align == "c":
        le.setAlignment(Qt.AlignCenter)
    if name:
        le.setObjectName(name)
    return le


def button(text, kind=None, ic=None, ic_color=None, width=None):
    b = QPushButton(text)
    if kind:
        b.setObjectName(kind)
    if ic:
        set_icon(b, ic, ic_color or ("#FFFFFF" if kind == "primary" else None), 16)
        b.setIconSize(QSize(16, 16))
    if width:
        b.setFixedWidth(width)
    b.setCursor(Qt.PointingHandCursor)
    return b


def search_box(width, placeholder):
    le = line(width, placeholder)
    act = le.addAction(icon("search", "lo", 16), QLineEdit.LeadingPosition)
    _ICON_USERS.append((weakref.ref(act), "search", "lo", 16))
    le.setClearButtonEnabled(True)
    return le


class Segmented(QWidget):
    """Bitişik seçenek düğmeleri (tek seçim)."""
    changed = Signal(str)

    def __init__(self, values, value=None):
        super().__init__()
        lay = hbox(spacing=0)
        self.setLayout(lay)
        self._grp = QButtonGroup(self)
        self._grp.setExclusive(True)
        self._btn = {}
        n = len(values)
        for i, v in enumerate(values):
            b = QPushButton(v)
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setProperty("pos", "only" if n == 1 else "first" if i == 0 else
                          "last" if i == n - 1 else "mid")
            self._grp.addButton(b)
            self._btn[v] = b
            lay.addWidget(b)
        self.set(value if value is not None else values[0])
        self._grp.buttonClicked.connect(lambda b: self.changed.emit(b.text()))

    def value(self):
        b = self._grp.checkedButton()
        return b.text() if b else ""

    def set(self, v):
        if v in self._btn:
            self._btn[v].setChecked(True)


class ClickFrame(QFrame):
    """Tıklanabilir kart. drag_key verilirse sürüklenip başka kartın üstüne bırakılabilir."""
    clicked = Signal()
    moved = Signal(str, str)          # sürüklenen, üstüne bırakılan
    MIME = "application/x-iskambil-kart"

    def __init__(self, name="card"):
        super().__init__()
        self.setObjectName(name)
        self.setProperty("click", True)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)
        self.drag_key, self._press = None, None

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._press = e.position().toPoint()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if (self.drag_key and self._press is not None and e.buttons() & Qt.LeftButton
                and (e.position().toPoint() - self._press).manhattanLength()
                >= QApplication.startDragDistance()):
            start, self._press = self._press, None      # bırakınca tıklama sayılmasın
            data = QMimeData()
            data.setData(self.MIME, self.drag_key.encode())
            drag = QDrag(self)
            drag.setMimeData(data)
            drag.setPixmap(self.grab())
            drag.setHotSpot(start)
            drag.exec(Qt.MoveAction)
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if (e.button() == Qt.LeftButton and self._press is not None
                and self.rect().contains(e.position().toPoint())):
            self.clicked.emit()
        self._press = None
        super().mouseReleaseEvent(e)

    def dragEnterEvent(self, e):
        if e.mimeData().hasFormat(self.MIME):
            e.acceptProposedAction()

    def dropEvent(self, e):
        src = bytes(e.mimeData().data(self.MIME)).decode()
        if src and src != self.drag_key:
            self.moved.emit(src, self.drag_key)
        e.acceptProposedAction()


def shadow(w, blur=18, alpha=22):
    eff = QGraphicsDropShadowEffect(w)
    eff.setBlurRadius(blur)
    eff.setOffset(0, 2)
    eff.setColor(QColor(16, 38, 70, alpha))
    w.setGraphicsEffect(eff)


class RowModel(QAbstractTableModel):
    """Satırlar: {"id", "cells": [...], "sort": [...], "fg": {sütun: renk}, "fg_all",
    "bg", "bold"}. Sıralama için UserRole'de 'sort' değerleri döner."""
    ID = Qt.UserRole + 1

    def __init__(self, cols):
        super().__init__()
        self.cols = cols
        self.rows = []
        self._bold = QFont()
        self._bold.setBold(True)

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return len(self.cols)

    def data(self, idx, role=Qt.DisplayRole):
        r = self.rows[idx.row()]
        c = idx.column()
        if role == Qt.DisplayRole:
            return r["cells"][c]
        if role == Qt.TextAlignmentRole:
            a = self.cols[c][2]
            return int((Qt.AlignRight if a == "r" else Qt.AlignHCenter if a == "c"
                        else Qt.AlignLeft) | Qt.AlignVCenter)
        if role == Qt.ForegroundRole:
            fg = r.get("fg")
            col = fg.get(c) if fg else None
            col = col or r.get("fg_all")
            return QC(col) if col else None
        if role == Qt.BackgroundRole:
            return QC(r["bg"]) if r.get("bg") else None
        if role == Qt.FontRole:
            return self._bold if r.get("bold") or c in r.get("bold_cols", ()) else None
        if role == Qt.UserRole:
            s = r.get("sort")
            return s[c] if s else r["cells"][c]
        if role == self.ID:
            return r["id"]
        if role == Qt.ToolTipRole:
            t = r["cells"][c]
            return t if isinstance(t, str) and len(t) > 28 else None
        return None

    def headerData(self, sec, orient, role=Qt.DisplayRole):
        if orient == Qt.Horizontal:
            if role == Qt.DisplayRole:
                return self.cols[sec][0]
            if role == Qt.TextAlignmentRole:
                a = self.cols[sec][2]
                return int((Qt.AlignRight if a == "r" else Qt.AlignHCenter if a == "c"
                            else Qt.AlignLeft) | Qt.AlignVCenter)
        return None

    def set_rows(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()


class SortProxy(QSortFilterProxyModel):
    def lessThan(self, a, b):
        x, y = a.data(Qt.UserRole), b.data(Qt.UserRole)
        if x is None:
            return y is not None
        if y is None:
            return False
        try:
            return x < y
        except TypeError:
            return str(x) < str(y)


class CellDelegate(QStyledItemDelegate):
    """Hücre: tam genişlikte arka plan (satır rengi / seçim), ince alt çizgi, 10 px iç boşluk."""

    def initStyleOption(self, opt, idx):
        super().initStyleOption(opt, idx)
        opt.backgroundBrush = QBrush(Qt.NoBrush)

    def paint(self, p, opt, idx):
        r = opt.rect
        if opt.state & QStyle.State_Selected:
            p.fillRect(r, QC("sel"))
        else:
            bg = idx.data(Qt.BackgroundRole)
            if bg is not None:
                p.fillRect(r, bg)
            elif opt.features & QStyleOptionViewItem.Alternate:
                p.fillRect(r, QC("row_alt"))
            else:
                p.fillRect(r, QC("surf"))
        p.setPen(QC("line"))
        p.drawLine(r.bottomLeft(), r.bottomRight())
        o = QStyleOptionViewItem(opt)
        o.rect = r.adjusted(12, 0, -12, 0)
        o.state &= ~(QStyle.State_Selected | QStyle.State_HasFocus)
        super().paint(p, o, idx)


class Table(QTableView):
    """cols: [(başlık, genişlik, hizalama 'l'|'r'|'c', esnek)]"""

    def __init__(self, cols, sortable=True):
        super().__init__()
        self.model_ = RowModel(cols)
        self.proxy = SortProxy()
        self.proxy.setSourceModel(self.model_)
        self.proxy.setSortRole(Qt.UserRole)
        self.setModel(self.proxy)
        self.setItemDelegate(CellDelegate(self))
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(34)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        hh = self.horizontalHeader()
        hh.setHighlightSections(False)
        hh.setMinimumSectionSize(50)
        hh.setFixedHeight(36)
        for i, (_h, w, _a, st) in enumerate(cols):
            hh.setSectionResizeMode(i, QHeaderView.Stretch if st else QHeaderView.Interactive)
            self.setColumnWidth(i, w)
        if not any(c[3] for c in cols):
            hh.setStretchLastSection(True)
        if sortable:
            self.setSortingEnabled(True)
            self.proxy.sort(-1)
            hh.setSortIndicator(-1, Qt.AscendingOrder)
        self.on_activate = None        # çift tık: fn(id)
        self.on_menu = None            # sağ tık: fn(id, global_pos)
        self.on_select = None
        self.doubleClicked.connect(self._dbl)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._menu)
        self.selectionModel().selectionChanged.connect(
            lambda *_: self.on_select and self.on_select(self.current_id()))

    def _dbl(self, idx):
        if self.on_activate and idx.isValid():
            self.on_activate(idx.data(RowModel.ID))

    def _menu(self, pos):
        idx = self.indexAt(pos)
        if not idx.isValid() or not self.on_menu:
            return
        self.selectRow(idx.row())
        self.on_menu(idx.data(RowModel.ID), self.viewport().mapToGlobal(pos))

    def current_id(self):
        idx = self.currentIndex()
        if not idx.isValid() or not self.selectionModel().isSelected(idx):
            rows = self.selectionModel().selectedRows()
            if not rows:
                return None
            idx = rows[0]
        return idx.data(RowModel.ID)

    def select_id(self, rid):
        for r in range(self.proxy.rowCount()):
            idx = self.proxy.index(r, 0)
            if idx.data(RowModel.ID) == rid:
                self.selectRow(r)
                return True
        return False

    def set_rows(self, rows):
        keep = self.current_id()
        self.model_.set_rows(rows)
        if keep is not None:
            self.blockSignals(True)
            self.select_id(keep)
            self.blockSignals(False)

    def set_header(self, i, text):
        h, w, a, st = self.model_.cols[i]
        self.model_.cols[i] = (text, w, a, st)
        self.model_.headerDataChanged.emit(Qt.Horizontal, i, i)

    def first_id(self):
        idx = self.proxy.index(0, 0)
        return idx.data(RowModel.ID) if idx.isValid() else None


def table_panel(tbl):
    """Tabloyu kenarlıklı beyaz panele koy."""
    fr = panel()
    lay = QVBoxLayout(fr)
    lay.setContentsMargins(1, 1, 1, 1)
    lay.addWidget(tbl)
    return fr


def toolbar():
    """Sayfanın üstündeki form/süzgeç şeridi. Dönüş: (panel, yatay yerleşim)."""
    fr = panel()
    lay = hbox(spacing=8, margins=(14, 10, 14, 10))
    fr.setLayout(lay)
    return fr, lay


class Bridge(QObject):
    """İş parçacıklarından gelen işleri ana (arayüz) iş parçacığında çalıştırır."""
    call = Signal(object)
