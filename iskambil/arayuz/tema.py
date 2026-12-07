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
        "border2": "#C9D1DC", "head": "#F6F8FA", "txt": "#1B2533", "mid": "#5B6675",
        "lo": "#8A94A3", "up": "#0E7C47", "down": "#C62828", "warn": "#B45309",
        "warn_lt": "#FFF7E6", "gold_lt": "#FFF8E6", "row_alt": "#FAFBFC", "sel": "#DCEBFA",
        "ok_lt": "#E9F7EF", "fail_lt": "#FDECEC", "gold": "#B7791F",
        "line": "#EEF1F4", "brandsub": "#A9BCD6", "topborder": "#3A5A86",
        "topborder_h": "#5D7DAA", "vbadge": "#C9D7EA", "scroll": "#C3CAD4",
        "scroll_h": "#9AA5B4", "primary_dis": "#9DB9D8", "grid": "#E8ECF1",
    },
    "dark": {
        "navy": "#05080D", "navy2": "#151C28", "primary": "#3B8BEB", "primary_dk": "#2F74C8",
        "primary_lt": "#132640", "bg": "#0B0E13", "surf": "#12161D", "border": "#232A35",
        "border2": "#323B49", "head": "#171C24", "txt": "#E6EAF0", "mid": "#9AA4B2",
        "lo": "#6B7584", "up": "#2BC48A", "down": "#F05D5D", "warn": "#F0A23B",
        "warn_lt": "#2A2010", "gold_lt": "#1F1A0E", "row_alt": "#151A22", "sel": "#1C3352",
        "ok_lt": "#10241A", "fail_lt": "#2A1517", "gold": "#E5AE45",
        "line": "#1C222C", "brandsub": "#7F8A9A", "topborder": "#2A3240",
        "topborder_h": "#46556B", "vbadge": "#AEB8C6", "scroll": "#2E3745",
        "scroll_h": "#475365", "primary_dis": "#27405F", "grid": "#1E2530",
    },
}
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
#topBtn { background: transparent; color: white; border: 1px solid %(topborder)s;
          border-radius: 4px; padding: 5px 12px; }
#topBtn:hover { background: %(navy2)s; border-color: %(topborder_h)s; }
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
#nav { background: transparent; border: none; border-bottom: 3px solid transparent;
       color: %(mid)s; font-weight: 600; padding: 12px 14px 9px 14px; }
#nav:hover { color: %(primary)s; }
#nav:checked { color: %(primary)s; border-bottom: 3px solid %(primary)s; }

/* Sayfa başlığı */
#pageTitle { font-size: 21px; font-weight: 600; color: %(txt)s; }
#pageSub { color: %(mid)s; font-size: 12px; }
#srcBadge { background: %(primary_lt)s; color: %(primary)s; border-radius: 4px;
            padding: 3px 10px; font-size: 12px; font-weight: 600; }
#srcBadge[warn="true"] { background: %(warn_lt)s; color: %(warn)s; }
#countdown { color: %(lo)s; font-size: 12px; }

/* Paneller ve kartlar */
#panel { background: %(surf)s; border: 1px solid %(border)s; border-radius: 6px; }
#card { background: %(surf)s; border: 1px solid %(border)s; border-radius: 6px; }
#card[click="true"]:hover { border-color: %(primary)s; }
#cardTitle { font-weight: 600; font-size: 13px; color: %(txt)s; }
#cardSub { color: %(lo)s; font-size: 11px; }
#cardValue { font-size: 23px; font-weight: 600; color: %(txt)s; }
#cardChg { font-size: 12px; font-weight: 600; }
#cardSrc { color: %(lo)s; font-size: 11px; }
#accent { background: %(primary)s; border: none; border-radius: 0; }
#note { color: %(lo)s; font-size: 12px; }
#hint { color: %(mid)s; font-size: 12px; }
#fieldLbl { color: %(mid)s; font-size: 12px; }
#formLbl { color: %(txt)s; font-size: 12px; font-weight: 600; }
#empty { color: %(mid)s; font-size: 14px; }
#emptyTitle { color: %(txt)s; font-size: 18px; font-weight: 600; }
#chartTitle { font-size: 18px; font-weight: 600; }
#chartPrice { font-size: 18px; font-weight: 600; }

/* Giriş alanları */
QLineEdit, QComboBox { background: %(surf)s; border: 1px solid %(border2)s; border-radius: 4px;
                       padding: 0 9px; min-height: 30px; selection-background-color: %(primary)s; }
QLineEdit:focus, QComboBox:focus { border-color: %(primary)s; }
QLineEdit:disabled, QComboBox:disabled { background: %(head)s; color: %(lo)s; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox::down-arrow { image: url(%(arrow)s); width: 10px; height: 10px; }
QComboBox QAbstractItemView { background: %(surf)s; border: 1px solid %(border2)s;
                              selection-background-color: %(sel)s; selection-color: %(txt)s;
                              outline: none; padding: 2px; }
#bigInput { min-height: 36px; font-size: 14px; }

/* Düğmeler */
QPushButton { background: %(surf)s; border: 1px solid %(border2)s; border-radius: 4px;
              padding: 0 14px; min-height: 30px; color: %(txt)s; }
QPushButton:hover { border-color: %(primary)s; color: %(primary)s; }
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
#seg { border-radius: 0; margin: 0; padding: 0 14px; font-weight: 600; color: %(mid)s; }
#seg[pos="first"] { border-top-left-radius: 4px; border-bottom-left-radius: 4px; }
#seg[pos="last"] { border-top-right-radius: 4px; border-bottom-right-radius: 4px; }
#seg[pos="mid"], #seg[pos="last"] { border-left: none; }
#seg:checked { background: %(primary)s; border-color: %(primary)s; color: white; }

/* Tablolar */
QTableView, QTreeWidget { background: %(surf)s; border: none; gridline-color: %(border)s;
                          alternate-background-color: %(row_alt)s;
                          selection-background-color: %(sel)s; selection-color: %(txt)s;
                          outline: none; }
QTreeWidget::item { padding: 0 8px; border-bottom: 1px solid %(line)s; }
QTreeWidget::item:selected { background: %(sel)s; color: %(txt)s; }
QHeaderView { background: %(head)s; border: none; }
QHeaderView::section { background: %(head)s; color: %(mid)s; font-weight: 600; font-size: 12px;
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

# Basit çizgi simgeler (24×24, ince kenarlı). Emoji yerine her Windows'ta aynı görünür.
ICONS = {
    "home": "M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z",
    "fx": "M7 7h13M16 3l4 4-4 4M17 17H4M8 13l-4 4 4 4",
    "gold": "M3 19h8l1-4H4zM13 19h8l-1-4h-8zM8 13h8l-1-4H9z",
    "borsa": "M3 17l6-6 4 4 8-8M15 7h6v6",
    "crypto": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM9.5 8h4a2 2 0 0 1 0 4h-4zM9.5 12h4.5"
              "a2 2 0 0 1 0 4H9.5zM9.5 8v8M11 6.5V8M11 16v1.5",
    "chart": "M3 3v18h18M7 15l4-4 3 3 5-6",
    "port": "M3 8h18v11H3zM9 8V5h6v3M3 13h18",
    "faiz": "M19 5 5 19M7 9a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM17 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4z",
    "src": "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6zM8.5 12l2.5 2.5 4.5-5",
    "star": "M12 3l2.8 5.7 6.2.9-4.5 4.4 1 6.2L12 17.3 6.5 20.2l1-6.2L3 9.6l6.2-.9z",
    "refresh": "M20 11a8 8 0 0 0-14.6-4.5L4 8M4 4v4h4M4 13a8 8 0 0 0 14.6 4.5L20 16M20 20v-4h-4",
    "search": "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM21 21l-5-5",
    "x": "M6 6l12 12M18 6 6 18",
    "plus": "M12 5v14M5 12h14",
    "trash": "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13",
    "edit": "M4 20h4L19 9l-4-4L4 16zM14 6l4 4",
    "down": "M6 9l6 6 6-6",
    "set": "M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1M15 4v4M9 10v4M17 16v4",
    "bell": "M6 16v-5a6 6 0 0 1 12 0v5l2 2H4zM10 20a2 2 0 0 0 4 0",
    "alert": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7.5v6M12 16.5v.5",
    "doc": "M6 3h9l4 4v14H6zM14 3v5h5M9 13h7M9 17h7",
    "alarm": "M6 16v-5a6 6 0 0 1 12 0v5l2 2H4zM10 20a2 2 0 0 0 4 0",
    "upd": "M12 4v11M7 10l5 5 5-5M5 20h14",
    "moon": "M20.5 13.2A8.5 8.5 0 1 1 10.8 3.5a6.6 6.6 0 0 0 9.7 9.7z",
    "sun": "M12 3v1.6M12 19.4V21M3 12h1.6M19.4 12H21M5.6 5.6l1.1 1.1M17.3 17.3l1.1 1.1"
           "M5.6 18.4l1.1-1.1M17.3 6.7l1.1-1.1M12 16.2a4.2 4.2 0 1 0 0-8.4 4.2 4.2 0 0 0 0 8.4z",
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
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
           f'stroke="{col}" stroke-width="1.8" stroke-linecap="round" '
           f'stroke-linejoin="round"><path d="{ICONS[name]}"/></svg>')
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
