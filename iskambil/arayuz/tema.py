"""Renkler (koyu / açık), stil sayfası, simgeler ve logo."""
import os
import weakref
from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

from iskambil.sabitler import DATA_DIR


# ═════════════════════════════════════════════════════════════════════════════
# Görünüm (Qt · kurumsal tema)
# ═════════════════════════════════════════════════════════════════════════════
FONT = "Segoe UI"

THEMES = {                              # renk belirteçleri
    "light": {
        "navy": "#0B2E59", "navy2": "#123D73", "primary": "#0B5CAD", "primary_dk": "#084A8C",
        "primary_lt": "#E8F1FB", "bg": "#F2F4F7", "surf": "#FFFFFF", "border": "#DCE1E8",
        "border2": "#C9D1DC", "head": "#F6F8FA", "txt": "#1B2533", "mid": "#465162",
        "lo": "#66707F", "up": "#0E7C47", "down": "#C62828", "warn": "#B45309",
        "warn_lt": "#FFF7E6", "gold_lt": "#FFF8E6", "row_alt": "#FAFBFC", "sel": "#DCEBFA",
        "ok_lt": "#E9F7EF", "fail_lt": "#FDECEC", "gold": "#B7791F",
        "line": "#EEF1F4", "brandsub": "#A9BCD6", "topborder": "#3A5A86",
        "topborder_h": "#5D7DAA", "vbadge": "#C9D7EA", "scroll": "#C3CAD4",
        "scroll_h": "#9AA5B4", "primary_dis": "#9DB9D8", "grid": "#E8ECF1",
    },
    "dark": {
        "navy": "#05080D", "navy2": "#151C28", "primary": "#3B8BEB", "primary_dk": "#2F74C8",
        "primary_lt": "#132640", "bg": "#0B0E13", "surf": "#12161D", "border": "#232A35",
        "border2": "#323B49", "head": "#171C24", "txt": "#E6EAF0", "mid": "#B6C0CE",
        "lo": "#929DAD", "up": "#2BC48A", "down": "#F05D5D", "warn": "#F0A23B",
        "warn_lt": "#2A2010", "gold_lt": "#1F1A0E", "row_alt": "#151A22", "sel": "#1C3352",
        "ok_lt": "#10241A", "fail_lt": "#2A1517", "gold": "#E5AE45",
        "line": "#1C222C", "brandsub": "#7F8A9A", "topborder": "#2A3240",
        "topborder_h": "#46556B", "vbadge": "#AEB8C6", "scroll": "#2E3745",
        "scroll_h": "#475365", "primary_dis": "#27405F", "grid": "#1E2530",
    },
    "navy": {                             # Gece mavisi: yuvarlak kartlar, renkli simgeler
        "navy": "#0A0F1D", "navy2": "#1B2542", "primary": "#5B8CFF", "primary_dk": "#4674E8",
        "primary_lt": "#1E2E58", "bg": "#0E1424", "surf": "#171F36", "border": "#26314F",
        "border2": "#34416A", "head": "#1D2743", "txt": "#EEF2FF", "mid": "#AEBBE0",
        "lo": "#929FC9", "up": "#4FD68A", "down": "#FF7A7A", "warn": "#F5B45A",
        "warn_lt": "#3A2C16", "gold_lt": "#2A2716", "row_alt": "#1A233C", "sel": "#2A3C70",
        "ok_lt": "#15332B", "fail_lt": "#3A1F2C", "gold": "#F5C451",
        "line": "#222C49", "brandsub": "#8C9AC4", "topborder": "#34416A",
        "topborder_h": "#5B8CFF", "vbadge": "#B7C3E6", "scroll": "#34416A",
        "scroll_h": "#4A5A8C", "primary_dis": "#2D4580", "grid": "#222C49",
        "r": 16, "rc": 9, "accent": "transparent", "nav_on": "#FFFFFF",
    },
}
THEME_NAMES = {"dark": "Koyu", "light": "Açık", "navy": "Gece mavisi"}
for _name in ("light", "dark"):         # köşe, vurgu ve menü simgesi rengi
    THEMES[_name].update(r=11, rc=8, accent=THEMES[_name]["primary"], nav_on="#FFFFFF")
T = dict(THEMES["dark"])                # o anki tema (set_theme ile değişir)

QSS = """
* { font-family: "%(font)s"; font-size: 13px; color: %(txt)s; }
QMainWindow, #root { background: %(bg)s; }
QToolTip { background: %(txt)s; color: %(bg)s; border: none; padding: 5px 8px; }

/* Üst şerit */
#topbar { background: %(navy)s; }
#topbar QLabel { color: white; }
#brand { font-size: 16px; font-weight: 600; }
#brandSub { color: %(brandsub)s; font-size: 12px; }
#topbar #logo { background: white; color: %(navy)s; border-radius: 5px; font-size: 17px;
        font-weight: 700; }
#topBtn { background: %(navy2)s; color: white; border: 1px solid %(topborder_h)s;
          border-radius: %(rc)spx; padding: 6px 14px; font-size: 14px; font-weight: 600; }
#topBtn:hover { background: %(primary)s; border-color: %(primary)s; color: white; }
#updBtn { background: %(up)s; color: white; border: none; border-radius: 4px;
          padding: 5px 12px; font-weight: 600; }
#updBtn:hover { background: %(primary)s; }
#offline { color: %(warn)s; font-weight: 600; }
#setTitle { font-size: 15px; font-weight: 600; color: %(txt)s; }
#setRowTitle { font-weight: 600; color: %(txt)s; }
#obTitle { font-size: 22px; font-weight: 600; color: %(txt)s; }
#obText { font-size: 13px; color: %(mid)s; }
#obDots { color: %(primary)s; font-size: 14px; letter-spacing: 4px; }
#themeCard { background: %(surf)s; border: 2px solid %(border)s; border-radius: 8px;
             padding: 0; min-height: 0; }
#themeCard:checked { border-color: %(primary)s; }
#topBtn:checked { background: %(primary)s; color: white; border-color: %(primary)s; }
#topbar #vbadge { background: transparent; border: none; color: %(vbadge)s; font-size: 12px;
                  padding: 4px 8px; border-radius: 4px; min-height: 26px; }
#topbar #vbadge:hover { background: %(navy2)s; color: white; }
#clock { color: white; font-size: 15px; font-weight: 600; }

/* Ana menü */
#menubar { background: %(surf)s; border-bottom: 1px solid %(border)s; }
#nav { background: transparent; border: none; border-radius: 16px; color: %(txt)s;
       font-size: 14px; font-weight: 600; padding: 7px 15px; margin: 8px 2px; }
#nav:hover { background: %(primary_lt)s; color: %(txt)s; }
#nav:checked { background: %(primary)s; color: white; }

/* Sayfa başlığı */
#pageHead { border: 1px solid %(border2)s; border-radius: %(r)spx;
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                        stop:0 %(primary_lt)s, stop:0.7 %(surf)s); }
#pageHead QLabel { background: transparent; }
#pageHead #pageIcon { background: %(primary)s; border-radius: 12px; }
#pageHead #srcBadge { background: %(primary_lt)s; padding: 4px 12px; }
#pageHead #srcBadge[warn="true"] { background: %(warn_lt)s; }
/* Alt sekmeler: üst menüden ayrı görünsün diye çerçeveli bir şerit */
#subbar { background: %(surf)s; border: 1px solid %(border2)s; border-radius: 12px; }
#subtab { background: transparent; border: 1px solid transparent; border-radius: 8px;
          color: %(mid)s; font-size: 14px; font-weight: 600; min-height: 30px;
          padding: 0 18px; }
#subtab:hover { background: %(head)s; color: %(txt)s; }
#subtab:checked { background: %(primary_lt)s; border-color: %(primary)s; color: %(txt)s; }
#pageTitle { font-size: 24px; font-weight: 600; color: %(txt)s; }
#pageSub { color: %(mid)s; font-size: 13px; }
#srcBadge { background: %(primary_lt)s; color: %(primary)s; border-radius: 4px;
            padding: 3px 10px; font-size: 12px; font-weight: 600; }
#srcBadge[warn="true"] { background: %(warn_lt)s; color: %(warn)s; }
#countdown { color: %(lo)s; font-size: 12px; }

/* Paneller ve kartlar */
#panel { background: %(surf)s; border: 1px solid %(border)s; border-radius: %(r)spx; }
#card { background: %(surf)s; border: 1px solid %(border)s; border-radius: %(r)spx; }
#card[click="true"]:hover { border-color: %(primary)s; }
#cardTitle { font-weight: 600; font-size: 14px; color: %(txt)s; }
#cardSub { color: %(lo)s; font-size: 12px; }
#cardValue { font-size: 25px; font-weight: 600; color: %(txt)s; }
#cardChg { font-size: 13px; font-weight: 600; }
#cardSrc { color: %(lo)s; font-size: 12px; }
#accent { background: %(accent)s; border: none; border-radius: 0; }
#note { color: %(mid)s; font-size: 12px; }
#hint { color: %(mid)s; font-size: 13px; }
#fieldLbl { color: %(mid)s; font-size: 13px; font-weight: 600; }
#formLbl { color: %(txt)s; font-size: 12px; font-weight: 600; }
#empty { color: %(mid)s; font-size: 14px; }
#emptyTitle { color: %(txt)s; font-size: 18px; font-weight: 600; }
#chartTitle { font-size: 18px; font-weight: 600; }
#chartPrice { font-size: 18px; font-weight: 600; }

/* Giriş alanları */
QLineEdit, QComboBox { background: %(surf)s; border: 1px solid %(border2)s; border-radius: %(rc)spx;
                       padding: 0 9px; min-height: 30px; selection-background-color: %(primary)s; }
QLineEdit:focus, QComboBox:focus { border-color: %(primary)s; }
QLineEdit:disabled, QComboBox:disabled { background: %(head)s; color: %(lo)s; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox::down-arrow { image: url("%(arrow)s"); width: 10px; height: 10px; }
QComboBox QAbstractItemView { background: %(surf)s; border: 1px solid %(border2)s;
                              selection-background-color: %(sel)s; selection-color: %(txt)s;
                              outline: none; padding: 2px; }
#bigInput { min-height: 36px; font-size: 14px; }

/* Düğmeler */
QPushButton { background: %(head)s; border: 1px solid %(border2)s; border-radius: %(rc)spx;
              padding: 0 16px; min-height: 32px; color: %(txt)s; font-weight: 600; }
QPushButton:hover { background: %(primary_lt)s; border-color: %(primary)s; }
QPushButton:disabled { color: %(lo)s; background: %(head)s; }
#primary { background: %(primary)s; border-color: %(primary)s; color: white; font-weight: 600; }
#primary:hover { background: %(primary_dk)s; color: white; }
#primary:disabled { background: %(primary_dis)s; border-color: %(primary_dis)s; color: white; }
#danger { color: %(down)s; }
#danger:hover { border-color: %(down)s; color: %(down)s; }
#chip { background: %(head)s; border: 1px solid %(border)s; border-radius: 13px;
        min-height: 24px; padding: 0 12px; font-size: 12px; }
#chip:hover { border-color: %(primary)s; color: %(primary)s; }
#iconBtn { border: none; background: transparent; padding: 0; min-height: 0; }
#iconBtn:hover { background: %(head)s; border-radius: 4px; }

/* Bölümlü seçici */
#seg { border-radius: 0; margin: 0; padding: 0 16px; font-weight: 600; color: %(txt)s; }
#seg[pos="first"] { border-top-left-radius: %(rc)spx; border-bottom-left-radius: %(rc)spx; }
#seg[pos="last"] { border-top-right-radius: %(rc)spx; border-bottom-right-radius: %(rc)spx; }
#seg[pos="mid"], #seg[pos="last"] { border-left: none; }
#seg:checked, #seg:checked:hover { background: %(primary)s; border-color: %(primary)s; color: white; }

/* Tablolar */
QTableView, QTreeWidget { background: %(surf)s; border: none; gridline-color: %(border)s;
                          alternate-background-color: %(row_alt)s;
                          selection-background-color: %(sel)s; selection-color: %(txt)s;
                          outline: none; }
QTreeWidget::item { padding: 0 8px; border-bottom: 1px solid %(line)s; }
QTreeWidget::item:selected { background: %(sel)s; color: %(txt)s; }
QHeaderView { background: %(head)s; border: none; }
QHeaderView::section { background: %(head)s; color: %(txt)s; font-weight: 600; font-size: 13px;
                       border: none; border-bottom: 1px solid %(border)s;
                       padding: 8px 12px; }
QHeaderView::section:hover { color: %(primary)s; }

QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: %(scroll)s; border-radius: 3px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: %(scroll_h)s; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: %(scroll)s; border-radius: 3px; min-width: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QScrollArea { background: transparent; border: none; }

QStatusBar { background: %(surf)s; border-top: 1px solid %(border)s; color: %(mid)s; }
QStatusBar QLabel { color: %(mid)s; font-size: 12px; padding: 0 6px; }
QMenu { background: %(surf)s; border: 1px solid %(border2)s; padding: 4px; }
QMenu::item { padding: 6px 22px 6px 10px; border-radius: 3px; }
QMenu::item:selected { background: %(sel)s; color: %(txt)s; }
QMenu::separator { height: 1px; background: %(border)s; margin: 4px 6px; }
QMessageBox QLabel { font-size: 13px; }
QDialog, QMessageBox { background: %(bg)s; }
"""

# Simgeler 24×24: ince çizgi ve altında aynı rengin yumuşak dolgusu (iki tonlu).
# Emoji yerine her Windows'ta aynı görünür.
ICONS = {
    "home": "M3 11 12 3.5 21 11M5.5 9.5V19a2 2 0 0 0 2 2H10v-5a2 2 0 0 1 4 0v5h2.5a2 2 0 0 0 2-2V9.5",
    "fx": "M4.5 9h11a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2h-11a2 2 0 0 1-2-2v-6a2 2 0 0 1 2-2zM6.5 5.5h13a2 2 0 0 1 2 2V15M10 11.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5z",
    "gold": "M9 5h6l2 6H7zM4 13.5h6l2 6H2zM14 13.5h6l2 6H12zM19.5 2.5q.4 2.1 2.5 2.5-2.1.4-2.5 2.5-.4-2.1-2.5-2.5 2.1-.4 2.5-2.5z",
    "borsa": "M4 7h4v8H4zM10 10h4v8h-4zM16 5h4v8h-4zM6 4v3M6 15v3M12 7v3M12 18v3M18 2.5V5M18 13v3",
    "crypto": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0 -18zM9.5 7.5h4a2.25 2.25 0 0 1 0 4.5h-4M9.5 12h4.5a2.25 2.25 0 0 1 0 4.5H9.5M9.5 7.5v9M11 6v1.5M13 6v1.5M11 16.5V18M13 16.5V18",
    "chart": "M3.5 3.5V18a2.5 2.5 0 0 0 2.5 2.5h14.5M7 15l4-5 3 3 6-7M16 6h4v4",
    "port": "M3 6v12a2.5 2.5 0 0 0 2.5 2.5h13A2.5 2.5 0 0 0 21 18v-7.5A2.5 2.5 0 0 0 18.5 8H5a2 2 0 0 1 0-4h11.5v4M21 12h-4.5a2.25 2.25 0 0 0 0 4.5H21",
    "faiz": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0 -18zM15.5 8.5l-7 7M9 7.8a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0 -2.4zM15 13.8a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0 -2.4z",
    "src": "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6zM8.5 12l2.5 2.5 4.5-5",
    "star": "M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z",
    "goal": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0 -18zM12 7a5 5 0 1 0 0 10 5 5 0 0 0 0 -10zM12 10.8a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0 -2.4z",
    "refresh": "M4 12a8 8 0 0 1 14-5.3M20 12a8 8 0 0 1-14 5.3M18.5 2.5v4.5H14M5.5 21.5V17H10",
    "search": "M10.5 4.0a6.5 6.5 0 1 0 0 13.0 6.5 6.5 0 0 0 0 -13.0zM15.5 15.5 21 21",
    "x": "M6 6l12 12M18 6 6 18",
    "plus": "M12 5v14M5 12h14",
    "trash": "M4 7h16M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12M10 11v6M14 11v6",
    "edit": "M4 20l1-4.5L15.5 5a2.1 2.1 0 0 1 3 0l.5.5a2.1 2.1 0 0 1 0 3L8.5 19zM13.5 7l3.5 3.5",
    "down": "M6 9l6 6 6-6",
    "set": "M19.08 10.23L21.51 10.66L21.51 13.34L19.08 13.77L18.26 15.76L19.67 17.78L17.78 19.67L15.76 18.26L13.77 19.08L13.34 21.51L10.66 21.51L10.23 19.08L8.24 18.26L6.22 19.67L4.33 17.78L5.74 15.76L4.92 13.77L2.49 13.34L2.49 10.66L4.92 10.23L5.74 8.24L4.33 6.22L6.22 4.33L8.24 5.74L10.23 4.92L10.66 2.49L13.34 2.49L13.77 4.92L15.76 5.74L17.78 4.33L19.67 6.22L18.26 8.24zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0 -6z",
    "bell": "M6 10a6 6 0 0 1 12 0c0 4.5 1.2 6 2 7H4c.8-1 2-2.5 2-7zM10 20.5a2 2 0 0 0 4 0M12 2.5V4",
    "alert": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0 -18zM12 7.5v6M12 16.5v.3",
    "doc": "M7 3h7l5 5v11a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zM14 3v5h5M9 13h6M9 17h6",
    "alarm": "M6 10a6 6 0 0 1 12 0c0 4.5 1.2 6 2 7H4c.8-1 2-2.5 2-7zM10 20.5a2 2 0 0 0 4 0M12 2.5V4",
    "upd": "M12 3.5V15M7.5 10.5 12 15l4.5-4.5M4 16v2a2.5 2.5 0 0 0 2.5 2.5h11A2.5 2.5 0 0 0 20 18v-2",
    "moon": "M20.5 13.5A8.5 8.5 0 1 1 10.5 3.5a7 7 0 0 0 10 10z",
    "sun": "M12 7.8a4.2 4.2 0 1 0 0 8.4 4.2 4.2 0 0 0 0 -8.4zM12 2.5v2.3M12 19.2v2.3M2.5 12h2.3M19.2 12h2.3M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6",
}

FILLS = {
    "home": "M12 4 18.5 9.5V19a2 2 0 0 1-2 2H14v-5a2 2 0 0 0-4 0v5H7.5a2 2 0 0 1-2-2V9.5z",
    "fx": "M4.5 9h11a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2h-11a2 2 0 0 1-2-2v-6a2 2 0 0 1 2-2z",
    "gold": "M9 5h6l2 6H7zM4 13.5h6l2 6H2zM14 13.5h6l2 6H12z",
    "borsa": "M4 7h4v8H4zM10 10h4v8h-4zM16 5h4v8h-4z",
    "crypto": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0 -18z",
    "chart": "M7 15l4-5 3 3 6-7v11.5H7z",
    "port": "M3 6v12a2.5 2.5 0 0 0 2.5 2.5h13A2.5 2.5 0 0 0 21 18v-7.5A2.5 2.5 0 0 0 18.5 8H5a2 2 0 0 1 0-4h11.5v4z",
    "faiz": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0 -18z",
    "src": "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z",
    "star": "M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z",
    "goal": "M12 7a5 5 0 1 0 0 10 5 5 0 0 0 0 -10z",
    "search": "M10.5 4.0a6.5 6.5 0 1 0 0 13.0 6.5 6.5 0 0 0 0 -13.0z",
    "trash": "M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12z",
    "edit": "M4 20l1-4.5L15.5 5a2.1 2.1 0 0 1 3 0l.5.5a2.1 2.1 0 0 1 0 3L8.5 19z",
    "set": "M19.08 10.23L21.51 10.66L21.51 13.34L19.08 13.77L18.26 15.76L19.67 17.78L17.78 19.67L15.76 18.26L13.77 19.08L13.34 21.51L10.66 21.51L10.23 19.08L8.24 18.26L6.22 19.67L4.33 17.78L5.74 15.76L4.92 13.77L2.49 13.34L2.49 10.66L4.92 10.23L5.74 8.24L4.33 6.22L6.22 4.33L8.24 5.74L10.23 4.92L10.66 2.49L13.34 2.49L13.77 4.92L15.76 5.74L17.78 4.33L19.67 6.22L18.26 8.24zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0 -6z",
    "bell": "M6 10a6 6 0 0 1 12 0c0 4.5 1.2 6 2 7H4c.8-1 2-2.5 2-7z",
    "alert": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0 -18z",
    "doc": "M7 3h7l5 5v11a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z",
    "alarm": "M6 10a6 6 0 0 1 12 0c0 4.5 1.2 6 2 7H4c.8-1 2-2.5 2-7z",
    "moon": "M20.5 13.5A8.5 8.5 0 1 1 10.5 3.5a7 7 0 0 0 10 10z",
    "sun": "M12 7.8a4.2 4.2 0 1 0 0 8.4 4.2 4.2 0 0 0 0 -8.4z",
}




_QC = {}


def QC(key_or_hex):
    """Önbellekli QColor (tablolarda binlerce kez çağrılıyor)."""
    c = _QC.get(key_or_hex)
    if c is None:
        c = _QC[key_or_hex] = QColor(T.get(key_or_hex, key_or_hex))
    return c


_ICON_CACHE = {}


def icon(name, color=None, size=18):
    key = (name, color, size)
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    col = T.get(color, color) if color else T["mid"]
    fill = FILLS.get(name)
    under = (f'<path d="{fill}" fill="{col}" fill-opacity="0.28" stroke="none"/>'
             if fill else "")
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
           f'stroke="{col}" stroke-width="1.8" stroke-linecap="round" '
           f'stroke-linejoin="round">{under}<path d="{ICONS[name]}"/></svg>')
    ic = QIcon()
    for scale in (1, 2):
        pm = QPixmap(size * scale, size * scale)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        QSvgRenderer(QByteArray(svg.encode())).render(p)
        p.end()
        pm.setDevicePixelRatio(scale)
        ic.addPixmap(pm)
    _ICON_CACHE[key] = ic
    return ic


# Uygulama logosu: "Lira Ası" — iskambil kartı, köşelerde ₺, ortada altın maça (♠)
LOGO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><defs>
<linearGradient id="nv" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#1D5FB8"/><stop offset="1" stop-color="#081D3D"/></linearGradient>
<linearGradient id="au" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFE7A3"/><stop offset="0.5" stop-color="#F2BA42"/><stop offset="1" stop-color="#B9790F"/></linearGradient>
</defs>
<rect x="3" y="3" width="94" height="94" rx="22" fill="url(#nv)"/>
<g transform="rotate(-8 50 50)">
<rect x="22" y="11" width="56" height="78" rx="8" fill="#FFFFFF" stroke="#C9D3E2" stroke-width="1.5"/>
<path d="M30.0 18.0 V27.875 C33.5 27.875 35.375 26.0 35.375 22.875" fill="none" stroke="#1D5FB8" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/><path d="M27.625 22.625 L33.125 20.25 M27.625 25.375 L33.125 23.0" fill="none" stroke="#1D5FB8" stroke-width="2.16" stroke-linecap="round"/>
<g transform="rotate(180 68.5 77)"><path d="M67.0 72.0 V81.875 C70.5 81.875 72.375 80.0 72.375 76.875" fill="none" stroke="#1D5FB8" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/><path d="M64.625 76.625 L70.125 74.25 M64.625 79.375 L70.125 77.0" fill="none" stroke="#1D5FB8" stroke-width="2.16" stroke-linecap="round"/></g>
<g transform="translate(30 30) scale(0.40)"><path d="M50 6 C50 6 12 36 12 57 C12 72 25 80 37 76 C42 74 45.5 70.5 46.5 67.5 C46 78 42 86 35 93 H65 C58 86 54 78 53.5 67.5 C54.5 70.5 58 74 63 76 C75 80 88 72 88 57 C88 36 50 6 50 6 Z" fill="url(#au)" stroke="#8A5A0B" stroke-width="3"/></g>
</g></svg>"""


def logo_pixmap(size, scale=2):
    pm = QPixmap(size * scale, size * scale)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    QSvgRenderer(QByteArray(LOGO_SVG.encode())).render(p)
    p.end()
    pm.setDevicePixelRatio(scale)
    return pm


def logo_icon():
    ic = QIcon()
    for s in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        ic.addPixmap(logo_pixmap(s, 1))
    return ic


_ICON_USERS = []      # (zayıf başvuru, simge adı, renk, boyut) — tema değişince yeniden boyanır


def set_icon(w, name, color=None, size=16):
    w.setIcon(icon(name, color, size))
    try:
        _ICON_USERS.append((weakref.ref(w), name, color, size))
    except TypeError:
        pass


def _retheme_icons():
    alive = []
    for ref, name, color, size in _ICON_USERS:
        w = ref()
        if w is None:
            continue
        try:
            w.setIcon(icon(name, color, size))
            alive.append((ref, name, color, size))
        except RuntimeError:          # Qt nesnesi silinmiş
            pass
    _ICON_USERS[:] = alive


def _arrow_file():
    """Açılır listelerin ok simgesi (QSS dosya yolu ister)."""
    path = os.path.join(DATA_DIR, f"ok_{T['mid'].lstrip('#')}.svg")
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8") as f:
                f.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
                        f'stroke="{T["mid"]}" stroke-width="2.4" stroke-linecap="round" '
                        f'stroke-linejoin="round"><path d="{ICONS["down"]}"/></svg>')
    except Exception:
        pass
    return path.replace("\\", "/")


# ── Giriş noktası ─────────────────────────────────────────────────────────────
def set_theme(mode):
    """Renk belirteçlerini değiştirip tüm uygulamaya uygular (koyu / açık)."""
    mode = mode if mode in THEMES else "dark"
    T.clear()
    T.update(THEMES[mode])
    T["_mode"] = mode
    _QC.clear()
    _ICON_CACHE.clear()
    qapp = QApplication.instance()
    if qapp is None:
        return
    pal = qapp.palette()
    pal.setColor(QPalette.Window, QColor(T["bg"]))
    pal.setColor(QPalette.Base, QColor(T["surf"]))
    pal.setColor(QPalette.AlternateBase, QColor(T["row_alt"]))
    pal.setColor(QPalette.Highlight, QColor(T["sel"]))
    pal.setColor(QPalette.HighlightedText, QColor(T["txt"]))
    pal.setColor(QPalette.Text, QColor(T["txt"]))
    pal.setColor(QPalette.WindowText, QColor(T["txt"]))
    pal.setColor(QPalette.ButtonText, QColor(T["txt"]))
    pal.setColor(QPalette.Button, QColor(T["surf"]))
    pal.setColor(QPalette.ToolTipBase, QColor(T["txt"]))
    pal.setColor(QPalette.ToolTipText, QColor(T["bg"]))
    qapp.setPalette(pal)
    qapp.setStyleSheet(QSS % dict(T, font=FONT, arrow=_arrow_file()))
