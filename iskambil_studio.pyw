"""
İSKAMBİL Studio — Döviz · Altın · Borsa · Kripto · Grafik · Portföy · Faiz
==========================================================================
Açık kaynaklı masaüstü piyasa takip uygulaması (MIT lisansı).

Kurulum:   pip install -r requirements.txt
Çalıştırma: python iskambil_studio.pyw

Yerleşik veri kaynakları yalnızca resmi / açık API'lerdir:
    TCMB gösterge kurları · Frankfurter (Avrupa Merkez Bankası) · BtcTurk
Altın ve borsa için kullanıcı kendi kaynağını ekler (link ya da eklenti).

Veriler %APPDATA% içindeki IskambilStudio klasöründe tutulur.
"""
import bisect, ctypes, datetime as dt, json, os, re, sys, threading, time, uuid
import importlib.util, subprocess, traceback, weakref
import tkinter as tk
from tkinter import messagebox
from xml.etree import ElementTree as ET

LOG_FILE = os.path.join(os.path.expanduser("~"), ".iskambil_studio", "hata.log")


def _write_log(text):
    try:
        os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n{text}\n")
    except Exception:
        pass


def _show_fatal(title, text):
    """Pencere açılamadan oluşan hatayı ekranda göster ve dosyaya yaz.
    (Çift tıklayınca açılan konsol hatayla birlikte anında kapandığı için
    eskiden mesaj hiç görünmüyordu.)"""
    _write_log(text)
    try:
        r = tk.Tk()
        r.withdraw()
        messagebox.showerror(title, f"{text[-1500:]}\n\nAyrıntılar şu dosyaya yazıldı:\n{LOG_FILE}")
        r.destroy()
    except Exception:
        print(text)
        try:
            input("\nKapatmak için Enter'a basın…")
        except Exception:
            pass


# ── Paket kontrolü ───────────────────────────────────────────────────────────
# (pip paketi, import adı, zorunlu mu)
_PKGS = [("requests", "requests", True), ("PySide6-Essentials", "PySide6", True),
         ("matplotlib", "matplotlib", False)]


def _ensure_packages():
    missing = [p for p, mod, _ in _PKGS if importlib.util.find_spec(mod) is None]
    if not missing:
        return
    must = [p for p, mod, req in _PKGS if req and p in missing]
    r = tk.Tk()
    r.withdraw()
    ok = messagebox.askyesno(
        "İSKAMBİL Studio — eksik paket",
        "Uygulamanın ihtiyaç duyduğu şu paketler bu bilgisayarda yüklü değil:\n\n"
        f"    {', '.join(missing)}\n\n"
        "Şimdi otomatik olarak yüklensin mi? (İnternet gerekir, 1-2 dakika sürebilir.)\n\n"
        f"Kullanılan Python:\n{sys.executable}")
    if not ok:
        r.destroy()
        if must:
            sys.exit(1)
        return
    win = tk.Toplevel(r)
    win.title("Paketler yükleniyor")
    tk.Label(win, text="Paketler yükleniyor, lütfen bekleyin…\n\n" + ", ".join(missing),
             padx=30, pady=24, font=("Segoe UI", 11)).pack()
    win.update()
    cmd = [sys.executable, "-m", "pip", "install", "--upgrade", *missing]
    try:
        kw = {"creationflags": 0x08000000} if os.name == "nt" else {}  # konsol açma
        res = subprocess.run(cmd, capture_output=True, text=True, **kw)
        out, code = (res.stdout or "") + (res.stderr or ""), res.returncode
    except Exception as e:
        out, code = str(e), 1
    win.destroy()
    if code != 0:
        _write_log("pip hatası:\n" + out)
        messagebox.showerror(
            "Yükleme başarısız",
            "Paketler otomatik yüklenemedi. Komut satırında (cmd) şunu çalıştırın:\n\n"
            f'"{sys.executable}" -m pip install {" ".join(missing)}\n\n'
            f"Hata ayrıntısı: {LOG_FILE}")
        r.destroy()
        if must:
            sys.exit(1)
        return
    r.destroy()
    importlib.invalidate_caches()


try:
    _ensure_packages()
except SystemExit:
    raise
except Exception:
    _show_fatal("İSKAMBİL Studio", traceback.format_exc())
    sys.exit(1)

import requests
from PySide6.QtCore import (Qt, QObject, Signal, QTimer, QAbstractTableModel, QModelIndex, QRect,
                            QSortFilterProxyModel, QSize, QByteArray)
from PySide6.QtGui import (QFont, QColor, QIcon, QPixmap, QPainter, QPalette, QKeySequence,
                           QShortcut, QBrush)
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFrame, QLabel, QPushButton, QToolButton, QHBoxLayout,
    QVBoxLayout, QGridLayout, QFormLayout, QStackedWidget, QLineEdit, QComboBox, QTableView,
    QHeaderView, QAbstractItemView, QTreeWidget, QTreeWidgetItem, QScrollArea, QMenu,
    QMessageBox, QDialog, QDialogButtonBox, QButtonGroup, QStatusBar, QGraphicsDropShadowEffect,
    QStyledItemDelegate, QStyleOptionViewItem, QStyle)
from PySide6.QtSvg import QSvgRenderer

os.environ.setdefault("QT_API", "pyside6")     # matplotlib Qt arka ucu PySide6'yı kullansın
try:
    import matplotlib
    matplotlib.use("QtAgg")
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
    import matplotlib.dates as mdates
    from matplotlib.ticker import FuncFormatter
    _MPL = True
except Exception:
    _MPL = False

# ── Kimlik ───────────────────────────────────────────────────────────────────
BRAND     = "İSKAMBİL Studio"
VERSION   = "1.1.1"
APP_TITLE = f"{BRAND}  |  Döviz · Altın · Borsa · Kripto"
APP_ID    = "IskambilStudio.Acik.2"
# GitHub deposu ("kullaniciadi/depo-adi"). Doldurulunca uygulama yeni sürümleri
# GitHub "Releases" sayfasından kontrol eder; boşsa güncelleme kontrolü kapalıdır.
GITHUB_REPO = "SametSerkan/iskambil-studio-doviz"
REPO_URL  = f"https://github.com/{GITHUB_REPO}" if GITHUB_REPO else ""
# Exe'de (PyInstaller) Windows görev çubuğu simgesini exe'nin içine gömülü logodan
# kendisi alır; özel kimlik vermek bunu bozar. Kimlik yalnız Python ile çalışırken verilir.
if not getattr(sys, "frozen", False):
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:
        pass


def resource_path(p):
    b = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(b, p)


def _app_dir():
    """Uygulamanın bulunduğu klasör (exe ise exe'nin yanı)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


# Microsoft Store'dan kurulan Python, %APPDATA% ve kayıt defterine (HKCU) yazılanları
# kendi gizli klasörüne yönlendirir. Dosya uygulamaya görünür ama Windows Gezgini ve
# görev çubuğu onu göremez (logo boş görünür, "Veri klasörünü aç" boş klasör açar).
# Bu durumda veriler kullanıcı klasöründe tutulur.
_STORE_PY = (sys.platform == "win32" and not getattr(sys, "frozen", False)
             and "\\WindowsApps\\" in (sys.base_prefix + ";" + sys.executable))


def _data_dir():
    home = os.path.join(os.path.expanduser("~"), ".iskambil_studio_acik")
    appdata = os.environ.get("APPDATA")
    if os.name != "nt" or not appdata:
        return home
    roaming = os.path.join(appdata, "IskambilStudio")
    if not _STORE_PY:
        return roaming
    if not os.path.isdir(home) and os.path.isdir(roaming):
        try:                         # önceki sürümün (yönlendirilmiş) verilerini taşı
            import shutil
            shutil.copytree(roaming, home)
        except Exception:
            pass
    return home


DATA_DIR      = _data_dir()
FAVS_FILE     = os.path.join(DATA_DIR, "favorites.json")
PORT_FILE     = os.path.join(DATA_DIR, "portfolio.json")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")
LINKS_FILE    = os.path.join(DATA_DIR, "link_kaynaklari.json")
CACHE_FILE    = os.path.join(DATA_DIR, "son_fiyatlar.json")
PLUGIN_DIRS   = [os.path.join(DATA_DIR, "kaynaklar"), os.path.join(_app_dir(), "kaynaklar")]

# Geliştirme/test için: ISKAMBIL_DEMO=1 ile internetsiz sahte verilerle açılır.
DEMO = os.environ.get("ISKAMBIL_DEMO") == "1"

# ── Sabitler ─────────────────────────────────────────────────────────────────
# Yerleşik kaynakların hepsi herkese açık, resmi ya da açık lisanslı API'lerdir:
#   TCMB gösterge kurları (XML), Frankfurter (Avrupa Merkez Bankası kurları),
#   BtcTurk herkese açık piyasa API'si.
FRANK_URLS  = ["https://api.frankfurter.dev/v1", "https://api.frankfurter.app"]
TCMB_URL    = "https://www.tcmb.gov.tr/kurlar/today.xml"

TCMB_TTL    = 300
FRANK_TTL   = 60
SRC_TTL     = 60
AUTO_MS     = 60_000

SRC_TCMB   = "TCMB (Türkiye)"
SRC_FRANK  = "Frankfurter (ECB)"
FX_BUILTIN = [SRC_TCMB, SRC_FRANK]

CURRENCIES = [
    ("TRY", "Türk Lirası",       "₺"),
    ("USD", "Amerikan Doları",   "$"),
    ("EUR", "Euro",              "€"),
    ("GBP", "İngiliz Sterlini",  "£"),
    ("CHF", "İsviçre Frangı",    "Fr"),
    ("JPY", "Japon Yeni",        "¥"),
    ("SAR", "Suudi Riyali",      "﷼"),
    ("AED", "BAE Dirhemi",       "د.إ"),
    ("CAD", "Kanada Doları",     "C$"),
    ("AUD", "Avustralya Doları", "A$"),
    ("RUB", "Rus Rublesi",       "₽"),
]
CODES = [c[0] for c in CURRENCIES]
FXV_UNIT, FXV_CONV = "Birim fiyatı", "Çevir"     # Döviz tablosu görünümü
META  = {c[0]: {"name": c[1], "symbol": c[2]} for c in CURRENCIES}

# (anahtar, etiket, sembol, brüt gram, saflık)
# Çeyrek/Yarım/Tam/Ata 22 ayardır (saflık 0.916); hesaplarda saf altın gramı kullanılır.
GOLD_ITEMS = [
    ("gram",   "Gram Altın (24 Ayar)",          "g",   1.0,     1.0),
    ("ceyrek", "Çeyrek  1.754 g  22 ay",        "¼",   1.754,   0.916),
    ("yarim",  "Yarım   3.508 g  22 ay",        "½",   3.508,   0.916),
    ("tam",    "Tam     7.016 g  22 ay",        "■",   7.016,   0.916),
    ("ata",    "Ata / Cumhuriyet  7.216 g",      "✦",   7.216,   0.916),
    ("ons",    "Ons  31.103 g",                 "oz",  31.1035, 1.0),
]
GOLD_GRAM = {k: g * pur for k, _, _, g, pur in GOLD_ITEMS}   # saf altın gramı
GOLD_KEYS = [k for k, *_ in GOLD_ITEMS]

DEC_MAP = {"JPY": 0, "RUB": 0}

HDRS = {
    "User-Agent": (f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) IskambilStudio/{VERSION}"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.7",
    # "br" bilerek istenmiyor: brotli paketi kurulu değilse yanıt çözülemez.
    "Accept-Encoding": "gzip, deflate",
}

# ── Yardımcılar ───────────────────────────────────────────────────────────────
def _dec(code, v=None):
    if v is None:
        return DEC_MAP.get(code.upper(), 4)
    if code.upper() in DEC_MAP and v >= 100:
        return 0
    return 4 if abs(v) < 10 else 2

def _fmt(v, d=2):
    s = f"{v:,.{d}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")

def _sf(t):
    if t is None:
        return None
    try:
        v = float(str(t).strip().replace(",", "."))
        return v if v > 0 else None
    except Exception:
        return None

def _si(t, default=1):
    try:
        v = int(float(str(t).strip().replace(",", ".")))
        return v if v > 0 else default
    except Exception:
        return default

def _num_tr(t):
    """Türkçe ve İngilizce biçimli sayıları okur:
    '5.432,10' -> 5432.1 · '5,432.10' -> 5432.1 · '12,5' -> 12.5 · '1.000' -> 1000."""
    if t is None:
        return None
    if isinstance(t, (int, float)):
        return float(t) if t > 0 else None
    s = re.sub(r"[^\d.,]", "", str(t))
    if not s or not re.search(r"\d", s):
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", "") if s.count(",") > 1 else s.replace(",", ".")
    elif s.count(".") > 1:
        s = s.replace(".", "")
    elif "." in s:
        whole, frac = s.split(".")
        if len(frac) == 3 and whole.strip("0"):
            s = whole + frac          # '1.000' → 1000 (Türkçe binlik)
    try:
        v = float(s)
        return v if v > 0 else None
    except Exception:
        return None


def _signed(t):
    """'%-1,25' → -1.25 · '%0,00' → 0.0 · sayı → kendisi"""
    if isinstance(t, (int, float)):
        return float(t)
    v = _num_tr(t)
    if v is None:
        return 0.0 if re.search(r"\d", str(t or "")) else None
    return -v if re.search(r"[-−]", str(t or "")) else v


def _parse_date(txt):
    """'15.11.2026', '15/11/2026', '2026-11-15' → date; boş → bugün; geçersiz → None."""
    t = (txt or "").strip()
    if not t:
        return dt.date.today()
    for f in ("%d.%m.%Y", "%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d.%m.%y"):
        try:
            return dt.datetime.strptime(t, f).date()
        except ValueError:
            pass
    return None


def _fmt_date(it):
    raw = it.get("date") or it.get("added") or ""
    try:
        return dt.date.fromisoformat(raw).strftime("%d.%m.%Y")
    except ValueError:
        return "—"


def _parse_amount(txt):
    raw = (txt or "").strip()
    if not raw or raw in {".", ",", "+", "-"}:
        return None
    return _num_tr(raw)

# ── Döviz: Frankfurter (ECB) ─────────────────────────────────────────────────
def _frank_get(path, params):
    last = None
    for url in FRANK_URLS:
        try:
            r = requests.get(f"{url}/{path}", params=params, headers=HDRS, timeout=12)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            last = e
    raise RuntimeError(f"Frankfurter erişilemedi: {last}")


def _fetch_frank(base):
    """1 birim 'base' için kurlar."""
    rates = dict(_frank_get("latest", {"from": base}).get("rates", {}))
    rates[base] = 1.0
    return rates


# ── Döviz: TCMB ───────────────────────────────────────────────────────────────
# TCMB sunucusu aynı adresten eşzamanlı gelen ikinci bağlantıyı kesebiliyor; tüm
# istekler tek kilitten geçer ve kesilen bağlantı bir kez daha denenir.
_TCMB_NET_LOCK = threading.Lock()


def _tcmb_get():
    with _TCMB_NET_LOCK:
        last = None
        for attempt in range(2):
            if attempt:
                time.sleep(2.0)
            try:
                r = requests.get(TCMB_URL, headers=HDRS, timeout=(15, 30))
                r.raise_for_status()
                return r
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
                last = e
        raise last


def _fetch_tcmb():
    r = _tcmb_get()
    root = ET.fromstring(r.content)
    ds = root.attrib.get("Tarih", "") or root.attrib.get("Date", "") or ""
    bid = {"TRY": 1.0}
    ask = {"TRY": 1.0}
    for cur in root.findall("Currency"):
        code = (cur.attrib.get("CurrencyCode") or "").upper()
        if not code:
            continue
        unit = _si(cur.findtext("Unit"), 1)
        bv = _sf(cur.findtext("ForexBuying")) or _sf(cur.findtext("BanknoteBuying"))
        av = _sf(cur.findtext("ForexSelling")) or _sf(cur.findtext("BanknoteSelling"))
        if not bv and not av:
            continue
        bv = bv or av
        av = av or bv
        bid[code] = bv / unit
        ask[code] = av / unit
    return bid, ask, ds


def _conv_tcmb(amount, base, bid, ask):
    """'amount' birim 'base' paranın her dövizdeki (alış, satış) karşılığı.
    bid/ask: 1 birim döviz kaç ₺."""
    base = base.upper()
    ob, os_ = {}, {}
    for code, *_ in CURRENCIES:
        t = code.upper()
        if t == base:
            ob[t] = os_[t] = amount
            continue
        if base not in bid:
            raise ValueError(f"'{base}' bu kaynakta bulunamadı")
        if t not in bid:
            ob[t] = os_[t] = None
            continue
        if base == "TRY":
            bv, sv = amount / ask[t], amount / bid[t]
        elif t == "TRY":
            bv, sv = amount * bid[base], amount * ask[base]
        else:
            bv, sv = (amount * bid[base]) / ask[t], (amount * ask[base]) / bid[t]
        if bv > sv:
            bv, sv = sv, bv
        ob[t], os_[t] = bv, sv
    return ob, os_


def _frank_spread(mid, base, sp=0.01):
    ob, os_ = {}, {}
    for code, *_ in CURRENCIES:
        m = (mid or {}).get(code)
        if m is None:
            ob[code] = os_[code] = None
        elif code == base:
            ob[code] = os_[code] = m
        else:
            b, s = sorted((m * (1 - sp), m * (1 + sp)))
            ob[code], os_[code] = b, s
    return ob, os_


# ── Kripto (BtcTurk herkese açık API) ────────────────────────────────────────
BTCTURK_URL = "https://api.btcturk.com/api/v2/ticker"
BTCTURK_OHLC_URL = "https://graph-api.btcturk.com/v1/ohlcs"
SRC_BTCTURK = "BtcTurk"
CRYPTO_TTL = 25
CRYPTO_AUTO_MS = 30_000
CRYPTO_TOP = ["BTC", "ETH", "XRP", "USDT", "SOL", "DOGE", "ADA", "AVAX", "TRX",
              "LINK", "LTC", "DOT"]
CRYPTO_NAMES = {
    "BTC": "Bitcoin", "ETH": "Ethereum", "XRP": "XRP", "USDT": "Tether (dolar)",
    "USDC": "USD Coin (dolar)", "SOL": "Solana", "DOGE": "Dogecoin", "ADA": "Cardano",
    "AVAX": "Avalanche", "TRX": "TRON", "DOT": "Polkadot", "LINK": "Chainlink",
    "LTC": "Litecoin", "SHIB": "Shiba Inu", "XLM": "Stellar", "ATOM": "Cosmos",
    "UNI": "Uniswap", "NEAR": "NEAR Protocol", "PEPE": "Pepe", "SUI": "Sui",
    "HBAR": "Hedera", "APT": "Aptos", "ARB": "Arbitrum", "OP": "Optimism",
    "ETC": "Ethereum Classic", "FIL": "Filecoin", "PAXG": "PAX Gold (altın)",
    "XAUT": "Tether Gold (altın)", "BONK": "Bonk", "FLOKI": "Floki", "RENDER": "Render",
    "INJ": "Injective", "AAVE": "Aave", "CHZ": "Chiliz", "SAND": "The Sandbox",
    "MANA": "Decentraland", "GALA": "Gala", "AXS": "Axie Infinity", "ALGO": "Algorand",
    "WIF": "dogwifhat", "ENA": "Ethena", "ONDO": "Ondo", "SEI": "Sei", "TIA": "Celestia",
    "WLD": "Worldcoin", "LDO": "Lido DAO", "GRT": "The Graph", "QNT": "Quant",
    "XTZ": "Tezos", "EOS": "EOS", "NEO": "NEO", "DASH": "Dash", "FET": "Fetch.ai",
    "IMX": "Immutable", "STX": "Stacks", "CRV": "Curve", "COMP": "Compound",
    "SNX": "Synthetix", "BAT": "Basic Attention Token", "ENJ": "Enjin", "APE": "ApeCoin",
    "JUP": "Jupiter", "PYTH": "Pyth Network", "POL": "Polygon", "RUNE": "THORChain",
    "TRUMP": "Official Trump", "HYPE": "Hyperliquid", "MNT": "Mantle", "KAVA": "Kava",
}


def _cfmt(v):
    """Kripto fiyatı: 3.013.681,00 · 84,0940 · 0,00001234 gibi değere uygun basamak."""
    if v is None:
        return "—"
    a = abs(v)
    if a >= 100:
        return _fmt(v, 2)
    if a >= 1:
        return _fmt(v, 4)
    if a >= 0.01:
        return _fmt(v, 5)
    return _fmt(v, 8)


def _compact(v):
    if v is None:
        return "—"
    for lim, suf in ((1e9, " Mr"), (1e6, " Mn"), (1e3, " B")):
        if abs(v) >= lim:
            return _fmt(v / lim, 2) + suf
    return _fmt(v, 0)


def _parse_btcturk(j):
    """BtcTurk ticker JSON'u → (TL çiftleri, 1 USDT kaç ₺). Hacme göre sıralı."""
    data = j.get("data") if isinstance(j, dict) else None
    if not data:
        raise ValueError("BtcTurk: fiyat listesi boş geldi")
    usdt = next((float(x["last"]) for x in data
                 if x.get("pair") == "USDTTRY" and x.get("last")), None)
    out = []
    for x in data:
        if x.get("denominatorSymbol") != "TRY":
            continue
        code = (x.get("numeratorSymbol") or "").upper()
        try:
            last = float(x.get("last") or 0)
        except (TypeError, ValueError):
            continue
        if not code or last <= 0:
            continue

        def f(k):
            try:
                v = float(x.get(k))
                return v if v > 0 else None
            except (TypeError, ValueError):
                return None
        vol = f("volume") or 0.0
        out.append({"code": code, "name": CRYPTO_NAMES.get(code, ""), "last": last,
                    "bid": f("bid") or last, "ask": f("ask") or last,
                    "chg": float(x.get("dailyPercent") or 0), "low": f("low"),
                    "high": f("high"), "vol_try": vol * (f("average") or last),
                    "usd": last / usdt if usdt else None,
                    "ts": (x.get("timestamp") or 0) / 1000})
    if not out:
        raise ValueError("BtcTurk: TL çifti bulunamadı")
    out.sort(key=lambda r: -r["vol_try"])
    return out, usdt


def _fetch_btcturk():
    r = requests.get(BTCTURK_URL, headers={**HDRS, "Accept": "application/json"}, timeout=15)
    r.raise_for_status()
    return _parse_btcturk(r.json())


def _fetch_crypto():
    """Dönüş: (satırlar, kaynak, yedek_mi)."""
    rows, _u = _fetch_btcturk()
    return rows, SRC_BTCTURK, False


# ── Geçmiş fiyat (grafikler) ──────────────────────────────────────────────────
# Döviz: Frankfurter zaman serisi (ECB). Kripto: BtcTurk günlük mum verisi.
RANGES = [("1A", 31), ("3A", 92), ("6A", 183), ("1Y", 366), ("5Y", 1827)]
RANGE_DAYS = dict(RANGES)
RANGE_TEXT = {"1A": "1 ay", "3A": "3 ay", "6A": "6 ay", "1Y": "1 yıl", "5Y": "5 yıl"}


def _thin(pts, n=600):
    """Çok uzun serileri grafiğe sığacak kadar seyrelt (son nokta korunur)."""
    if len(pts) <= n:
        return pts
    step = len(pts) / n
    out = [pts[int(i * step)] for i in range(n)]
    if out[-1] is not pts[-1]:
        out.append(pts[-1])
    return out


def _fetch_fx_history(code, days):
    """1 birim 'code' kaç ₺ — ECB günlük referans kurları."""
    start = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    j = _frank_get(f"{start}..", {"from": code, "to": "TRY"})
    rates = j.get("rates") or {}
    pts = sorted((dt.datetime.fromisoformat(d), float(v["TRY"]))
                 for d, v in rates.items() if v.get("TRY"))
    if len(pts) < 2:
        raise ValueError(f"{code} için geçmiş kur bulunamadı")
    return pts


def _fetch_crypto_history(code, days):
    """BtcTurk günlük kapanışları (₺)."""
    to = int(time.time())
    frm = to - days * 86400
    last = None
    for pair in (f"{code}TRY", f"{code}_TRY"):
        try:
            r = requests.get(BTCTURK_OHLC_URL, headers={**HDRS, "Accept": "application/json"},
                             params={"pair": pair, "from": frm, "to": to}, timeout=15)
            r.raise_for_status()
            j = r.json()
            data = j.get("data") if isinstance(j, dict) else j
            pts = sorted((dt.datetime.fromtimestamp(int(x["time"])), float(x["close"]))
                         for x in (data or []) if x.get("close"))
            if len(pts) >= 2:
                return pts
            last = ValueError(f"{code} için geçmiş fiyat yok")
        except Exception as e:
            last = e
    raise ValueError(f"'{code}' için BtcTurk'te geçmiş fiyat bulunamadı ({last})")


def history_for(kind, code, rng_label):
    """Dönüş: (noktalar, başlık, birim, kaynak)."""
    days = RANGE_DAYS[rng_label]
    if kind == "fx":
        if code == "TRY":
            raise ValueError("TRY için grafik yok — başka bir para birimi seçin")
        return _thin(_fetch_fx_history(code, days)), f"{code} / TRY", "₺", "Frankfurter (ECB)"
    if kind == "crypto":
        return (_thin(_fetch_crypto_history(code, days)), f"{code} / TRY", "₺",
                "BtcTurk")
    raise ValueError("Bu tür için grafik yok")


# ═════════════════════════════════════════════════════════════════════════════
# Kullanıcı kaynakları: eklentiler (kaynaklar/*.py) ve linkten eklenen sayfalar
# ═════════════════════════════════════════════════════════════════════════════
# Uygulama, yerleşik olarak yalnızca resmi/açık API'leri kullanır. Altın ve borsa
# fiyatları için kullanıcı kendi kaynağını ekler:
#   1) Link: fiyatların HTML tablosunda durduğu bir sayfanın adresi; hangi sütunun
#      alış/satış olduğu bir kez seçilir.
#   2) Eklenti: kaynaklar klasörüne konan, AD / TUR / cek() tanımlayan bir .py dosyası.
KINDS_TR = {"doviz": "fx", "altin": "gold", "borsa": "borsa",
            "fx": "fx", "gold": "gold"}
KIND_LABEL = {"fx": "Döviz", "gold": "Altın", "borsa": "Borsa"}
KIND_BY_LABEL = {v: k for k, v in KIND_LABEL.items()}

# Döviz adlarından kod bulma (link kaynakları için)
FX_WORDS = [("USD", ("usd", "dolar", "dollar")), ("EUR", ("eur", "euro", "avro")),
            ("GBP", ("gbp", "sterlin", "pound")), ("CHF", ("chf", "frang", "frank")),
            ("JPY", ("jpy", "yen")), ("SAR", ("sar", "riyal")), ("AED", ("aed", "dirhem")),
            ("CAD", ("cad", "kanada")), ("AUD", ("aud", "avustralya")),
            ("RUB", ("rub", "ruble"))]
GOLD_WORDS = [("ceyrek", ("çeyrek", "ceyrek")), ("yarim", ("yarım", "yarim")),
              ("ata", ("cumhuriyet", "ata ", "ata altın", "ata altin")),
              ("tam", ("tam altın", "tam altin", "tam ")), ("ons", ("ons", "xau")),
              ("gram", ("gram", "has altın", "24 ayar"))]


def _match_fx(name):
    t = f" {name.casefold()} "
    for code, words in FX_WORDS:
        if re.search(rf"\b{code.casefold()}\b", t):
            return code
    if "kanada" in t:
        return "CAD"
    if "avustralya" in t:
        return "AUD"
    for code, words in FX_WORDS:
        if any(w in t for w in words[1:]):
            return code
    return None


def _match_gold(name):
    t = f" {name.casefold()} "
    for key, words in GOLD_WORDS:
        if any(w in t for w in words):
            # "22 ayar gram" / "bilezik" gibi satırlar 24 ayar gram değildir
            if key == "gram" and re.search(r"\b(22|18|14)\s*ayar|bilezik", t):
                continue
            return key
    return None


def _html_tables(text):
    """Sayfadaki HTML tablolarını [[hücre metni, ...], ...] listesi olarak döner."""
    from html.parser import HTMLParser

    class P(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.tables, self.stack = [], []
            self.cell = None
            self.skip = 0

        def handle_starttag(self, tag, attrs):
            if tag in ("script", "style", "noscript"):
                self.skip += 1
            elif tag == "table":
                self.stack.append([])
            elif tag == "tr" and self.stack:
                self.stack[-1].append([])
            elif tag in ("td", "th") and self.stack:
                if not self.stack[-1]:
                    self.stack[-1].append([])
                self.cell = []
            elif tag == "br" and self.cell is not None:
                self.cell.append(" ")

        def handle_endtag(self, tag):
            if tag in ("script", "style", "noscript"):
                self.skip = max(0, self.skip - 1)
            elif tag in ("td", "th") and self.cell is not None and self.stack:
                self.stack[-1][-1].append(" ".join("".join(self.cell).split()))
                self.cell = None
            elif tag == "table" and self.stack:
                rows = [r for r in self.stack.pop() if any(c for c in r)]
                if rows:
                    self.tables.append(rows)

        def handle_data(self, data):
            if self.cell is not None and not self.skip:
                self.cell.append(data)

    p = P()
    p.feed(text)
    return p.tables


def _numeric_cols(rows):
    """En az 2 satırında sayı bulunan sütunların indeksleri."""
    width = max(len(r) for r in rows)
    out = []
    for c in range(width):
        n = sum(1 for r in rows if c < len(r) and _num_tr(r[c]) is not None)
        if n >= 2:
            out.append(c)
    return out


def _useful_tables(text):
    """En az iki satırı ve sayısal sütunu olan tablolar."""
    return [t for t in _html_tables(text) if len(t) >= 2 and _numeric_cols(t)]


def _fetch_page(url):
    r = requests.get(url, headers=HDRS, timeout=20)
    r.raise_for_status()
    if not r.encoding or r.encoding.lower() == "iso-8859-1":
        r.encoding = r.apparent_encoding or "utf-8"
    return r.text


def _table_signature(rows):
    return " | ".join(rows[0])[:200]


def _pick_table(tables, cfg):
    sig = cfg.get("signature")
    for t in tables:
        if sig and _table_signature(t) == sig:
            return t
    i = cfg.get("table", 0)
    if 0 <= i < len(tables):
        return tables[i]
    raise ValueError("Sayfada seçilen tablo bulunamadı (sayfa yapısı değişmiş olabilir)")


def _cell(row, i):
    return row[i] if i is not None and 0 <= i < len(row) else ""


def _extract(kind, rows, cols):
    """Seçilen sütunlara göre tablo satırlarından veri çıkarır.
    fx/gold: {anahtar: (alış, satış)} · borsa: [satır, ...]"""
    name_c, buy_c, sell_c = cols.get("name"), cols.get("buy"), cols.get("sell")
    if kind == "borsa":
        out, seen = [], set()
        for r in rows:
            tok = (_cell(r, name_c).split() or [""])[0]
            code = tok if re.fullmatch(r"[A-Z0-9][A-Z0-9.\-]{0,11}", tok) else ""
            last = _num_tr(_cell(r, buy_c))
            if not code or not last or code in seen:
                continue
            seen.add(code)
            chg = _signed(_cell(r, cols.get("chg"))) if cols.get("chg") is not None else None
            out.append({"code": code, "last": last, "chg": chg,
                        "low": _num_tr(_cell(r, cols.get("low"))),
                        "high": _num_tr(_cell(r, cols.get("high"))),
                        "close": _num_tr(_cell(r, cols.get("close")))})
        return out
    match = _match_fx if kind == "fx" else _match_gold
    out = {}
    for r in rows:
        key = match(_cell(r, name_c))
        if not key or key in out:
            continue
        b = _num_tr(_cell(r, buy_c))
        s = _num_tr(_cell(r, sell_c)) if sell_c is not None else b
        if b or s:
            b, s = b or s, s or b
            out[key] = (min(b, s), max(b, s))
    return out


def _norm_pairs(d, keyfix=None):
    """Eklentiden gelen {anahtar: (alış, satış) | sayı} → {anahtar: (alış, satış)}"""
    out = {}
    for k, v in (d or {}).items():
        k = keyfix(k) if keyfix else k
        if not k:
            continue
        if isinstance(v, (list, tuple)) and v:
            b = _num_tr(v[0])
            s = _num_tr(v[1]) if len(v) > 1 else b
        else:
            b = s = _num_tr(v)
        if b or s:
            b, s = b or s, s or b
            out[k] = (min(b, s), max(b, s))
    return out


def _norm_rows(rows):
    out = []
    for r in rows or []:
        g = lambda *ks: next((r[k] for k in ks if k in r and r[k] is not None), None)  # noqa
        code = str(g("code", "kod") or "").strip().upper()
        last = _num_tr(g("last", "son", "fiyat"))
        if not code or not last:
            continue
        chg = g("chg", "degisim", "değişim")
        out.append({"code": code, "last": last,
                    "chg": _signed(chg) if chg is not None else None,
                    "low": _num_tr(g("low", "dusuk", "düşük")),
                    "high": _num_tr(g("high", "yuksek", "yüksek")),
                    "close": _num_tr(g("close", "kapanis", "kapanış"))})
    return out


def _gold_key(k):
    k = str(k).casefold()
    return k if k in GOLD_GRAM else _match_gold(k)


class UserSource:
    """Kullanıcının eklediği kaynak (link ya da eklenti)."""

    def __init__(self, name, kind, origin, fetch, ident, curr="TRY", info=""):
        self.name, self.kind, self.origin = name, kind, origin
        self._fetch, self.id, self.curr, self.info = fetch, ident, curr, info

    @property
    def label(self):
        return f"{self.name}  ·  {'eklenti' if self.origin == 'plugin' else 'link'}"

    def fetch(self):
        data = self._fetch()
        if self.kind == "fx":
            data = _norm_pairs(data, lambda k: str(k).upper() if str(k).upper() in CODES
                               else _match_fx(str(k)))
            data["TRY"] = (1.0, 1.0)
            if len(data) < 2:
                raise ValueError("Kaynaktan döviz fiyatı okunamadı")
        elif self.kind == "gold":
            data = _norm_pairs(data, _gold_key)
            if not data:
                raise ValueError("Kaynaktan altın fiyatı okunamadı")
        else:
            data = _norm_rows(data)
            if not data:
                raise ValueError("Kaynaktan hisse fiyatı okunamadı")
            data.sort(key=lambda x: x["code"])
        return data


def _link_source(cfg):
    def fetch():
        tables = _useful_tables(_fetch_page(cfg["url"]))
        rows = _pick_table(tables, cfg)
        data = _extract(cfg["kind"], rows, cfg["cols"])
        if cfg["kind"] == "borsa":
            return [{"kod": r["code"], "son": r["last"], "degisim": r["chg"], "dusuk": r["low"],
                     "yuksek": r["high"], "kapanis": r["close"]} for r in data]
        return data
    return UserSource(cfg.get("name") or cfg["url"], cfg["kind"], "link", fetch,
                      f"link:{cfg['id']}", cfg.get("curr", "TRY"), cfg["url"])


def _load_plugins():
    """kaynaklar klasörlerindeki .py eklentilerini yükler. Dönüş: (kaynaklar, hatalar)."""
    import importlib.util as ilu
    out, errs, seen = [], [], set()
    for d in PLUGIN_DIRS:
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".py") or fn.startswith("_") or fn in seen:
                continue
            seen.add(fn)
            path = os.path.join(d, fn)
            try:
                spec = ilu.spec_from_file_location(f"iskambil_eklenti_{fn[:-3]}", path)
                mod = ilu.module_from_spec(spec)
                spec.loader.exec_module(mod)
                kind = KINDS_TR.get(str(getattr(mod, "TUR", "")).casefold())
                fn_ = getattr(mod, "cek", None) or getattr(mod, "fetch", None)
                if not kind or not callable(fn_):
                    raise ValueError("TUR ('doviz' / 'altin' / 'borsa') ve cek() tanımlanmalı")
                out.append(UserSource(str(getattr(mod, "AD", fn[:-3])), kind, "plugin", fn_,
                                      f"plugin:{fn}", str(getattr(mod, "PARA", "TRY")).upper(),
                                      path))
            except Exception as e:
                errs.append((fn, path, f"{type(e).__name__}: {e}"))
                _write_log(f"Eklenti yüklenemedi: {path}\n{traceback.format_exc()}")
    return out, errs


def load_user_sources():
    links = _load_json(LINKS_FILE, [])
    srcs = [_link_source(c) for c in links if isinstance(c, dict) and c.get("url")
            and c.get("kind") in KIND_LABEL]
    plugs, errs = _load_plugins()
    return plugs + srcs, errs


PLUGIN_EXAMPLE = '''"""
İSKAMBİL Studio kaynak eklentisi — örnek
Bu dosyanın adını ".py" ile bitecek şekilde değiştirip (örn. benim_kaynagim.py)
uygulamayı yeniden başlatın ya da Kaynaklar sayfasında "Yeniden yükle"ye basın.

Gerekenler:
    AD   : listede görünecek ad
    TUR  : "doviz", "altin" ya da "borsa"
    PARA : (yalnız borsa için, isteğe bağlı) fiyatların para birimi: "TRY" ya da "USD"
    cek(): fiyatları döndüren fonksiyon

cek() dönüş biçimi:
    doviz : {"USD": (alış, satış), "EUR": (alış, satış), ...}     # 1 birim kaç ₺
    altin : {"gram": (alış, satış), "ceyrek": (...), "yarim": (...),
             "tam": (...), "ata": (...), "ons": (...)}           # 1 adet kaç ₺
    borsa : [{"kod": "ABC", "son": 12.5, "degisim": -1.2,
              "dusuk": 12.1, "yuksek": 12.9, "kapanis": 12.65}, ...]

Not: Verisini kullandığınız sitenin kullanım koşullarına uymak sizin sorumluluğunuzdadır.
Mümkünse sitenin resmi API'sini kullanın.
"""
import requests

AD = "Örnek altın kaynağı"
TUR = "altin"


def cek():
    # r = requests.get("https://ornek-api.com/altin", timeout=15)
    # r.raise_for_status()
    # j = r.json()
    # return {"gram": (j["gram_alis"], j["gram_satis"])}
    return {"gram": (5400.0, 5450.0)}
'''


def _ensure_plugin_dir():
    d = PLUGIN_DIRS[0]
    try:
        os.makedirs(d, exist_ok=True)
        ex = os.path.join(d, "ornek_kaynak.py.ornek")
        if not os.path.exists(ex):
            with open(ex, "w", encoding="utf-8") as f:
                f.write(PLUGIN_EXAMPLE)
    except Exception:
        pass
    return d


# ── Demo verisi (yalnızca ISKAMBIL_DEMO=1 iken) ───────────────────────────────
def _install_demo():
    import random
    g = globals()
    base = {"USD": 41.92, "EUR": 48.61, "GBP": 55.20, "CHF": 52.14, "JPY": 0.2761,
            "SAR": 11.17, "AED": 11.41, "CAD": 30.02, "AUD": 27.43, "RUB": 0.518}

    def jit(v, p=0.002):
        return v * (1 + random.uniform(-p, p))

    def fake_tcmb():
        bid, ask = {"TRY": 1.0}, {"TRY": 1.0}
        for k, v in base.items():
            m = jit(v)
            bid[k], ask[k] = m * 0.998, m * 1.002
        return bid, ask, "04.11.2026"

    def fake_frank(b):
        per = dict(base, TRY=1.0)
        return {k: per[b] / v for k, v in per.items()}

    cbase = {"BTC": 3013681.0, "ETH": 84094.0, "XRP": 104.2, "USDT": 50.74,
             "SOL": 7850.0, "DOGE": 8.12, "ADA": 30.4, "AVAX": 1105.0,
             "PEPE": 0.000412, "SHIB": 0.000613, "TRX": 13.9, "LINK": 702.0}

    def fake_crypto():
        out = []
        for i, (c, v) in enumerate(cbase.items()):
            last = jit(v, 0.01)
            out.append({"code": c, "name": CRYPTO_NAMES.get(c, ""), "last": last,
                        "bid": last * 0.999, "ask": last * 1.001,
                        "chg": random.uniform(-5, 5), "low": last * 0.97,
                        "high": last * 1.03, "vol_try": 9e8 / (i + 1),
                        "usd": last / 50.74, "ts": time.time()})
        return out, SRC_BTCTURK, False

    def fake_series(seed, days, startv):
        rnd = random.Random(seed + days)
        v, pts = startv, []
        t0 = dt.datetime.now() - dt.timedelta(days=days)
        for i in range(days):
            v *= 1 + rnd.gauss(0.0006, 0.012)
            pts.append((t0 + dt.timedelta(days=i), v))
        return pts

    def fake_page(url):
        return """<html><body><table>
        <tr><th>Altın</th><th>Alış</th><th>Satış</th><th>Değişim</th></tr>
        <tr><td>Gram Altın</td><td>5.432,10</td><td>5.470,25</td><td>%0,42</td></tr>
        <tr><td>Çeyrek Altın</td><td>8.910,00</td><td>9.020,00</td><td>%0,40</td></tr>
        <tr><td>Yarım Altın</td><td>17.820,00</td><td>18.040,00</td><td>%0,40</td></tr>
        <tr><td>Tam Altın</td><td>35.500,00</td><td>35.950,00</td><td>%0,39</td></tr>
        <tr><td>Cumhuriyet Altını</td><td>36.400,00</td><td>36.900,00</td><td>%0,38</td></tr>
        </table><table>
        <tr><th>Kod</th><th>Son</th><th>%</th></tr>
        <tr><td>ABC</td><td>12,50</td><td>-1,20</td></tr>
        <tr><td>XYZ</td><td>301,25</td><td>2,05</td></tr></table></body></html>"""

    g.update({
        "_fetch_tcmb": fake_tcmb, "_fetch_frank": fake_frank, "_fetch_crypto": fake_crypto,
        "_fetch_fx_history": lambda code, days: fake_series(sum(map(ord, code)), days,
                                                            base.get(code, 40) * 0.9),
        "_fetch_crypto_history": lambda code, days: fake_series(sum(map(ord, code)), days,
                                                                cbase.get(code, 100) * 0.9),
        "_fetch_page": fake_page,
    })


# ── Mevduat getirisi hesabı ───────────────────────────────────────────────────
# TL mevduat stopajı (Cumhurbaşkanı Kararı; oranlar değişebilir — gerekirse
# hesaplayıcıdaki stopaj kutusundan elle değiştirilebilir).
STOPAJ = [(182, 17.5), (365, 15.0), (10 ** 9, 10.0)]   # (en fazla gün, oran %)
FAIZ_TERMS = [32, 46, 92, 181, 365]


def _stopaj(days):
    for lim, rate in STOPAJ:
        if days <= lim:
            return rate
    return STOPAJ[-1][1]


def _deposit_calc(amount, rate, days, stopaj=None):
    """Basit mevduat getirisi: brüt = anapara × oran × gün / 36500."""
    gross = amount * rate * days / 36500.0
    sp = _stopaj(days) if stopaj is None else stopaj
    tax = gross * sp / 100.0
    net = gross - tax
    return {"gross": gross, "stopaj": sp, "tax": tax, "net": net, "total": amount + net}


# ── Kaynak doğrulama ─────────────────────────────────────────────────────────
OK, WARN, FAIL = "ok", "warn", "fail"
VERIFY_AUTO_MS = 30 * 60_000
VERIFY_TIMEOUT_S = 45


def _last_business_day(now, cutoff_hm):
    d = now.date()
    if (now.hour, now.minute) < cutoff_hm:
        d -= dt.timedelta(days=1)
    while d.weekday() >= 5:
        d -= dt.timedelta(days=1)
    return d


def _prev_business_day(d):
    d -= dt.timedelta(days=1)
    while d.weekday() >= 5:
        d -= dt.timedelta(days=1)
    return d


def _daily_status(data_date, now, cutoff_hm, what):
    exp = _last_business_day(now, cutoff_hm)
    if data_date >= exp:
        return OK, f"{what} güncel"
    if data_date >= _prev_business_day(exp):
        return WARN, f"{what} 1 iş günü geride (resmi tatil ya da yayın gecikmesi olabilir)"
    return FAIL, f"{what} eski: {data_date.strftime('%d.%m.%Y')} (beklenen {exp.strftime('%d.%m.%Y')})"


def _live_status(when, now, ok_min, warn_min):
    age = max(0.0, (now - when).total_seconds() / 60)
    if age < 1:
        return OK, "az önce güncellenmiş"
    if age <= ok_min:
        return OK, f"{age:.0f} dk önce güncellenmiş"
    if age <= warn_min:
        return WARN, f"{age / 60:.1f} saat önce güncellenmiş"
    return FAIL, f"{age / 60:.1f} saattir güncellenmemiş"


def _friendly_err(e):
    """Ağ hatalarını kullanıcının anlayacağı Türkçe açıklamaya çevirir."""
    t = str(e)
    low = t.lower()
    if "certificate has expired" in low:
        return ("Sitenin SSL (güvenlik) sertifikasının süresi dolmuş; güvenli bağlantı "
                "kurulamıyor. Bu, site sahibinin düzeltmesi gereken bir sorun")
    if "certificate_verify_failed" in low or isinstance(e, requests.exceptions.SSLError):
        return "Sitenin güvenlik sertifikası doğrulanamadı; güvenli bağlantı kurulamıyor"
    if isinstance(e, requests.exceptions.ConnectTimeout):
        return "Siteye bağlanılamadı (zaman aşımı; site kapalı ya da erişim engelli olabilir)"
    if isinstance(e, requests.exceptions.ReadTimeout) or "read timed out" in low:
        return "Site bağlandı ama yanıtı çok geç gönderdi (zaman aşımı)"
    if "name or service not known" in low or "getaddrinfo failed" in low \
            or "nameresolution" in low.replace(" ", ""):
        return "Site adresi çözülemedi (DNS); internet bağlantısını kontrol edin"
    if isinstance(e, requests.exceptions.ConnectionError):
        return "Siteye bağlanılamadı (bağlantı reddedildi ya da kesildi)"
    if isinstance(e, requests.exceptions.HTTPError):
        return f"Site hata döndürdü: {t[:120]}"
    return t[:220]


def _check_tcmb(now):
    if DEMO:
        b, a, d = _fetch_tcmb()
        return OK, d, "Demo verisi", {"usd": b["USD"]}, f"USD {_fmt(a['USD'], 4)} ₺"
    r = _tcmb_get()
    root = ET.fromstring(r.content)
    d = root.attrib.get("Tarih", "") or ""
    bid, ask = {}, {}
    for cur in root.findall("Currency"):
        if (cur.attrib.get("CurrencyCode") or "").upper() == "USD":
            unit = _si(cur.findtext("Unit"), 1)
            bid["USD"] = (_sf(cur.findtext("ForexBuying")) or 0) / unit
            ask["USD"] = (_sf(cur.findtext("ForexSelling")) or 0) / unit
    if not d or not bid.get("USD"):
        return FAIL, d or "—", "Bülten okundu ama tarih / USD bulunamadı", {}, ""
    day = dt.datetime.strptime(d, "%d.%m.%Y").date()
    st, msg = _daily_status(day, now, (15, 45), "Günlük bülten")
    return st, d, msg, {"usd": (bid["USD"] + ask["USD"]) / 2}, f"USD {_fmt(ask['USD'], 4)} ₺"


def _check_frank(now):
    if DEMO:
        usd = _fetch_frank("USD")["TRY"]
        return OK, "—", "Demo verisi", {"usd": usd}, f"USD {_fmt(usd, 4)} ₺"
    j = _frank_get("latest", {"from": "USD", "to": "TRY"})
    day = dt.date.fromisoformat(j["date"])
    usd = float(j["rates"]["TRY"])
    st, msg = _daily_status(day, now, (18, 15), "ECB referans kuru")
    return st, day.strftime("%d.%m.%Y"), msg, {"usd": usd}, f"USD {_fmt(usd, 4)} ₺"


def _check_btcturk(now):
    rows, _src, _fb = _fetch_crypto()
    usdt = next((r["last"] for r in rows if r["code"] == "USDT"), None)
    btc = next((r for r in rows if r["code"] == "BTC"), None)
    vals = {"usd": usdt} if usdt else {}       # 1 USDT ≈ 1 dolar → kur tutarlılığı
    sample = f"{len(rows)} coin" + (f" · BTC {_fmt(btc['last'], 0)} ₺" if btc else "")
    w = dt.datetime.fromtimestamp(max(r["ts"] for r in rows))
    st, msg = _live_status(w, now, 10, 60)      # kripto 7/24 işlem görür
    return st, w.strftime("%d.%m %H:%M"), f"Anlık fiyat {msg}", vals, sample


# (ad, ne için kullanılıyor, kontrol fonksiyonu)
VERIFY_BUILTIN = [
    ("TCMB", "Döviz", _check_tcmb),
    ("Frankfurter (ECB)", "Döviz · Döviz grafiği", _check_frank),
    ("BtcTurk", "Kripto · Kripto grafiği", _check_btcturk),
]

CROSS = {"usd": ("Dolar", 3.0)}


def _cross_check(results):
    import statistics
    notes = {}
    for key, (label, lim) in CROSS.items():
        pts = {n: r["vals"][key] for n, r in results.items()
               if r.get("vals") and r["vals"].get(key)}
        if len(pts) < 2:
            continue
        med = statistics.median(pts.values())
        for n, v in pts.items():
            dev = (v - med) / med * 100
            if abs(dev) > lim:
                notes.setdefault(n, []).append(
                    f"{label} diğer kaynaklardan %{abs(dev):.1f} {'yüksek' if dev > 0 else 'düşük'}")
    return notes


# ── Güncelleme kontrolü (GitHub Releases) ─────────────────────────────────────
def _ver_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:3]) or (0,)


def _fetch_latest_release():
    """GitHub'daki son sürüm: {"version", "url", "exe", "notes", "date"} ya da None."""
    if not GITHUB_REPO:
        return None
    r = requests.get(f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest",
                     headers={"Accept": "application/vnd.github+json",
                              "User-Agent": f"IskambilStudio/{VERSION}"}, timeout=12)
    if r.status_code == 404:          # henüz sürüm yayınlanmamış
        return None
    r.raise_for_status()
    j = r.json()
    exe = next((a.get("browser_download_url") for a in j.get("assets") or []
                if str(a.get("name", "")).lower().endswith(".exe")), None)
    return {"version": str(j.get("tag_name", "")).lstrip("vV"), "url": j.get("html_url"),
            "exe": exe, "notes": (j.get("body") or "").strip()[:2000],
            "date": (j.get("published_at") or "")[:10]}


# ── Windows ile başlat ────────────────────────────────────────────────────────
_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN_NAME = "IskambilStudio"


def _launch_command():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    exe = sys.executable
    if exe.lower().endswith("python.exe"):
        exe = exe[:-10] + "pythonw.exe"
    return f'"{exe}" "{os.path.abspath(sys.argv[0] if sys.argv and sys.argv[0] else __file__)}"'


def _autostart_get():
    if sys.platform != "win32" or _STORE_PY:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as k:
            winreg.QueryValueEx(k, _RUN_NAME)
            return True
    except Exception:
        return False


def _autostart_set(on):
    if sys.platform != "win32":
        raise RuntimeError("Yalnızca Windows'ta kullanılabilir")
    if _STORE_PY:
        raise RuntimeError("Microsoft Store Python'unda Windows bu ayarın kaydedilmesine izin "
                           "vermiyor; exe sürümünde çalışır")
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, _RUN_NAME, 0, winreg.REG_SZ, _launch_command())
        else:
            try:
                winreg.DeleteValue(k, _RUN_NAME)
            except FileNotFoundError:
                pass


def _ago(ts):
    """Kayıt zamanı: bugünse '14:30', değilse '05.12 14:30'."""
    t = time.localtime(ts)
    if time.strftime("%Y%m%d", t) == time.strftime("%Y%m%d"):
        return time.strftime("%H:%M", t)
    return time.strftime("%d.%m %H:%M", t)


# ── Kalıcı dosyalar ───────────────────────────────────────────────────────────
def _load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _save_json(path, data):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)   # yarım yazılmış dosya kalmasın
    except Exception as e:
        print("Kaydetme hatası:", e)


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
    "upd": "M12 4v11M7 10l5 5 5-5M5 20h14",
    "moon": "M20.5 13.2A8.5 8.5 0 1 1 10.8 3.5a6.6 6.6 0 0 0 9.7 9.7z",
    "sun": "M12 3v1.6M12 19.4V21M3 12h1.6M19.4 12H21M5.6 5.6l1.1 1.1M17.3 17.3l1.1 1.1"
           "M5.6 18.4l1.1-1.1M17.3 6.7l1.1-1.1M12 16.2a4.2 4.2 0 1 0 0-8.4 4.2 4.2 0 0 0 0 8.4z",
}
NAV = [("home", "Özet"), ("fx", "Döviz"), ("gold", "Altın"), ("borsa", "Borsa"),
       ("crypto", "Kripto"), ("chart", "Grafik"), ("port", "Portföy"), ("faiz", "Faiz"),
       ("src", "Kaynaklar"), ("set", "Ayarlar")]
PAGE_NAME = dict(NAV, favs="Favoriler")
HOME_AUTO_MS = 60_000
PAGE_SUB = {
    "home": "Piyasaların ve portföyünün güncel özeti · ayrıntı için bir karta tıklayın",
    "favs": "Takip ettiğiniz varlıklar · ayrıntı için bir karta tıklayın",
    "fx": "TCMB, Avrupa Merkez Bankası ya da eklediğiniz kaynakla anlık çeviri",
    "gold": "Gram, çeyrek, yarım, tam, ata ve ons altın fiyatları (eklediğiniz kaynaktan)",
    "borsa": "Hisse fiyatları (eklediğiniz kaynaktan)",
    "crypto": "BtcTurk'teki kripto paraların anlık TL ve dolar fiyatları",
    "chart": "Döviz (ECB) ve kripto paraların (BtcTurk) geçmiş fiyatları",
    "port": "Varlıklarınızın güncel değeri ve kâr / zarar durumu",
    "faiz": "Mevduat getirisi hesaplayıcı: brüt faiz, stopaj, net kazanç",
    "src": "Kaynak kontrolü ve kendi kaynaklarınızı ekleme",
    "set": "Görünüm, yenileme, başlangıç, güncellemeler ve veriler",
}

GOLD_SHORT    = {"gram": "Gram", "ceyrek": "Çeyrek", "yarim": "Yarım",
                 "tam": "Tam", "ata": "Ata", "ons": "Ons"}
GOLD_BY_SHORT = {v: k for k, v in GOLD_SHORT.items()}

CH_KINDS  = {"Döviz": "fx", "Kripto": "crypto"}
CH_LABELS = {v: k for k, v in CH_KINDS.items()}
PORT_KINDS = {"Döviz": "fx", "Altın": "gold", "Borsa": "borsa", "Kripto": "crypto"}
KIND_NAMES = {v: k for k, v in PORT_KINDS.items()}
PORT_AUTO_MS = 120_000
NO_SRC = "— kaynak eklenmedi —"
# (görünen ad, milisaniye; 0 = kapalı)
REFRESH_OPTS = [("30 saniye", 30_000), ("1 dakika", 60_000), ("2 dakika", 120_000),
                ("5 dakika", 300_000), ("Kapalı", 0)]
UPDATE_EVERY_S = 20 * 3600


def _qty(v):
    """Miktarı gereksiz sıfırlar olmadan göster: 2 → '2', 0,5 → '0,5'."""
    s = _fmt(v, 4).rstrip("0").rstrip(",")
    return s or "0"


def _signed_tr(v, d=2, suffix=""):
    """+1.234,50 / −12,30 biçiminde işaretli Türkçe sayı."""
    if v is None:
        return "—"
    return f"{'+' if v >= 0 else '−'}{_fmt(abs(v), d)}{suffix}"


def _pct(v):
    return "—" if v is None else f"{'+' if v >= 0 else '−'}%{_fmt(abs(v), 2)}"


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
    """Tıklanabilir kart."""
    clicked = Signal()

    def __init__(self, name="card"):
        super().__init__()
        self.setObjectName(name)
        self.setProperty("click", True)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(e)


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



# ═════════════════════════════════════════════════════════════════════════════
# Uygulama
# ═════════════════════════════════════════════════════════════════════════════
class App(QMainWindow):

    # ── Kurulum ───────────────────────────────────────────────────────────────
    def __init__(self):
        super().__init__()
        self._settings = _load_json(SETTINGS_FILE, {})
        if not isinstance(self._settings, dict):
            self._settings = {}

        # İş parçacıkları arayüze dokunmaz; sonuçları köprü üzerinden ana döngüye gelir.
        self._bridge = Bridge()
        self._bridge.call.connect(self._run_ui, Qt.QueuedConnection)

        self.setWindowTitle(APP_TITLE)
        self.resize(1240, 780)
        self.setMinimumSize(1060, 660)
        geo = self._settings.get("geometry")
        if geo:
            try:
                self.restoreGeometry(QByteArray.fromBase64(geo.encode()))
            except Exception:
                pass
        self.setWindowIcon(logo_icon())
        self._theme = T.get("_mode", "dark")
        self._auto_ms = int(self._settings.get("refresh_ms", 60_000))

        # ── Çevrimdışı önbellek: son başarılı fiyatlar diske kaydedilir ──
        last = _load_json(CACHE_FILE, {})
        self._last = last if isinstance(last, dict) else {}
        self._last_lock = threading.Lock()
        self._last_saved = 0.0
        self._stale = {}
        self._update = None

        # ── Kullanıcı kaynakları ──
        _ensure_plugin_dir()
        self._usrc, self._plugin_errs = load_user_sources()
        self._scache, self._scache_lock = {}, threading.Lock()

        # ── Durum ──
        self._page = "home"
        self._hm = time.strftime("%H:%M")
        self._next_due, self._timers = {}, {}
        self._req = {"fx": 0, "gold": 0, "borsa": 0, "chart": 0, "port": 0, "crypto": 0}
        self._cdata, self._csrc, self._cfb, self._cerr = [], "", False, ""
        self._ccache = {"ts": 0.0, "data": None, "src": "", "fb": False}
        self._crypto_lock = threading.Lock()

        self._buy, self._sell = {}, {}
        self._fx_amt = None
        self._fx_src, self._fx_date, self._fx_fb, self._fx_err = "", "", False, ""
        self._gdata, self._gsrc, self._gfb, self._gerr = {}, "", False, ""
        self._bdata, self._bsrc, self._bfb, self._berr = [], "", False, ""
        self._bcurr = "TRY"

        self._tcmb = {"ts": 0.0, "bid": None, "ask": None, "date": ""}
        self._frank = {"ts": 0.0, "base": "", "rates": None}
        self._tcmb_lock = threading.Lock()

        favs = _load_json(FAVS_FILE, [])
        self._favs = set(str(x) for x in favs) if isinstance(favs, list) else set()
        self._fav_values = {}
        port = _load_json(PORT_FILE, [])
        self._port = [p for p in port if isinstance(p, dict)] if isinstance(port, list) else []
        self._port_px, self._port_err, self._port_ts = {}, "", ""
        self._pcost_manual = False
        self._port_last = 0.0
        self._port_open = {}
        self._port_tot = None

        self._chart = {"kind": "fx", "code": "USD", "rng": "3A",
                       "pts": [], "title": "", "unit": "", "sym": "", "err": ""}
        self._home, self._home_ts = {}, 0.0
        self._fav_cards, self._fav_keys = {}, None
        self._verifying, self._vres, self._vleft, self._vts = False, {}, 0, ""

        self._build_ui()
        self._restore_sources()
        start = self._settings.get("start_page", "home")
        self._show(start if start in self._pages else "home")

        self._clock = QTimer(self)
        self._clock.timeout.connect(self._clock_tick)
        self._clock.start(1000)
        QTimer.singleShot(100, self._refresh_fx)
        QTimer.singleShot(250, self._refresh_gold)
        QTimer.singleShot(400, self._refresh_borsa)
        QTimer.singleShot(550, self._refresh_crypto)
        QTimer.singleShot(700, self._refresh_port)
        QTimer.singleShot(3000, self._run_verify)
        QTimer.singleShot(8000, self._check_updates)
        if not self._settings.get("onboarded") and not DEMO:
            QTimer.singleShot(700, self._show_onboarding)

    @property
    def _auto_on(self):
        return self._auto_ms > 0

    # ── Çevrimdışı önbellek ──────────────────────────────────────────────────
    def _remember(self, key, fn):
        """fn() başarılıysa sonucu kaydeder; başarısızsa (internet yoksa) son kayıtlı
        veriyi döner ve o anahtarı 'eski' olarak işaretler."""
        try:
            data = fn()
        except Exception:
            ent = self._last.get(key) if self._settings.get("offline_cache", True) else None
            if ent and ent.get("data") is not None:
                if self._stale.get(key) != ent["ts"]:
                    self._stale[key] = ent["ts"]
                    self._ui(self._upd_offline)
                return ent["data"]
            raise
        snap = None
        with self._last_lock:
            self._last[key] = {"ts": time.time(), "data": data}
            if time.time() - self._last_saved > 20:
                self._last_saved = time.time()
                snap = dict(self._last)
        if snap is not None and self._settings.get("offline_cache", True):
            _save_json(CACHE_FILE, snap)
        if self._stale.pop(key, None) is not None:
            self._ui(self._upd_offline)
        return data

    def _page_keys(self, page):
        if page == "fx":
            src = self._src_by_label(self.fx_src.currentText())
            return [src.id] if src else ["tcmb", "ecb"]
        if page in ("gold", "borsa"):
            cb = self.g_src if page == "gold" else self.b_src
            src = self._src_by_label(cb.currentText())
            return [src.id] if src else []
        if page == "crypto":
            return ["crypto"]
        if page == "chart":
            return []
        return list(self._stale)

    def _stale_note(self, page):
        ts = [self._stale[k] for k in self._page_keys(page) if k in self._stale]
        return f"  ·  ⚠ Çevrimdışı: {_ago(min(ts))} itibarıyla son kayıtlı fiyatlar" if ts else ""

    def _upd_offline(self):
        if self._stale:
            self._off_lbl.setText(f"● Çevrimdışı · son kayıtlı fiyatlar "
                                  f"({_ago(min(self._stale.values()))})")
            self._off_lbl.show()
        else:
            self._off_lbl.hide()
        self._upd_stat()

    # ── Seçili kaynakları hatırla ──
    def _restore_sources(self):
        for cb, key in ((self.fx_src, "src_fx"), (self.g_src, "src_gold"),
                        (self.b_src, "src_borsa")):
            want = self._settings.get(key)
            if want and cb.findText(want) >= 0:
                cb.blockSignals(True)
                cb.setCurrentText(want)
                cb.blockSignals(False)
            cb.currentTextChanged.connect(lambda t, k=key: self._remember_choice(k, t))

    def _remember_choice(self, key, text):
        if text and text != NO_SRC:
            self._settings[key] = text
            _save_json(SETTINGS_FILE, self._settings)

    # ── Kullanıcı kaynakları ─────────────────────────────────────────────────
    def _srcs(self, kind):
        return [s for s in self._usrc if s.kind == kind]

    def _src_by_label(self, lbl):
        return next((s for s in self._usrc if s.label == lbl), None)

    def _get_src(self, src, force=False):
        """Kullanıcı kaynağından veri (önbellekli, kaynak başına kilit)."""
        with self._scache_lock:
            ent = self._scache.setdefault(src.id, {"ts": 0.0, "data": None,
                                                   "lock": threading.Lock()})
        with ent["lock"]:
            if force or ent["data"] is None or time.time() - ent["ts"] > SRC_TTL:
                ent["data"] = self._remember(src.id, src.fetch)
                ent["ts"] = time.time()
            return ent["data"]

    def _reload_sources(self, msg=True):
        self._usrc, self._plugin_errs = load_user_sources()
        self._scache = {}
        self._home_ts = 0.0
        for cb, kind, extra in ((self.fx_src, "fx", FX_BUILTIN), (self.g_src, "gold", []),
                                (self.b_src, "borsa", [])):
            cur = cb.currentText()
            vals = extra + [s.label for s in self._srcs(kind)]
            self._set_combo_values(cb, vals or [NO_SRC], cur if cur in vals else
                                   (vals[0] if vals else NO_SRC))
        self._gold_empty_state()
        self._borsa_empty_state()
        self._render_user_sources()
        self._refresh_gold(force=True)
        self._refresh_borsa(force=True)
        self._refresh_fx(force=True)
        if not self._verifying:
            QTimer.singleShot(500, self._run_verify)
        if msg:
            self._set_stat("src", f"{len(self._usrc)} kullanıcı kaynağı yüklendi"
                           + (f" · {len(self._plugin_errs)} eklenti hatalı"
                              if self._plugin_errs else ""))

    # ── İş parçacığı → arayüz köprüsü ─────────────────────────────────────────
    def _ui(self, fn):
        self._bridge.call.emit(fn)

    def _run_ui(self, fn):
        try:
            fn()
        except Exception:
            _write_log("Arayüz güncelleme hatası:\n" + traceback.format_exc())

    def _bg(self, work):
        threading.Thread(target=work, daemon=True).start()

    def _schedule(self, kind, ms, fn):
        old = self._timers.get(kind)
        if old is not None:
            old.stop()
        if not ms:                     # otomatik yenileme kapalı
            self._next_due.pop(kind, None)
            self._cd_update()
            return
        t = QTimer(self)
        t.setSingleShot(True)
        t.timeout.connect(fn)
        t.start(ms)
        self._timers[kind] = t
        self._next_due[kind] = time.time() + ms / 1000
        self._cd_update()

    # ═════════════════════════════════════════════════════════════════════════
    # Arayüz iskeleti
    # ═════════════════════════════════════════════════════════════════════════
    def _build_ui(self):
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        v = QVBoxLayout(root)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        # ── Üst şerit (lacivert) ──
        top = QFrame()
        top.setObjectName("topbar")
        top.setFixedHeight(54)
        tl = hbox(spacing=10, margins=(22, 0, 18, 0))
        top.setLayout(tl)
        logo = QLabel()
        logo.setPixmap(logo_pixmap(36))
        logo.setFixedSize(36, 36)
        tl.addWidget(logo)
        tl.addWidget(label("İSKAMBİL Studio", "brand"))
        tl.addWidget(label("Döviz · Altın · Borsa · Kripto", "brandSub"))
        tl.addStretch(1)
        self._vbadge = QPushButton("Kaynaklar kontrol ediliyor…")
        self._vbadge.setObjectName("vbadge")
        self._vbadge.setFlat(True)
        set_icon(self._vbadge, "src", "vbadge", 16)
        self._vbadge.setCursor(Qt.PointingHandCursor)
        self._vbadge.clicked.connect(lambda: self._show("src"))
        tl.addWidget(self._vbadge)
        tl.addSpacing(6)
        self._upd_btn = button("Yeni sürüm", "updBtn", "upd", "#FFFFFF")
        self._upd_btn.clicked.connect(self._show_update)
        self._upd_btn.hide()
        tl.addWidget(self._upd_btn)
        self._favs_btn = button("Favoriler (0)", "topBtn", "star", "#FFD166")
        self._favs_btn.setCheckable(True)
        self._favs_btn.clicked.connect(lambda: self._show("favs"))
        tl.addWidget(self._favs_btn)
        rb = button("Yenile", "topBtn", "refresh", "#FFFFFF")
        rb.setToolTip("Bu sayfanın verilerini şimdi yenile (F5)")
        rb.clicked.connect(self._manual_refresh)
        tl.addWidget(rb)
        self._theme_btn = QPushButton()
        self._theme_btn.setObjectName("topBtn")
        self._theme_btn.setCursor(Qt.PointingHandCursor)
        self._theme_btn.setFixedWidth(40)
        self._theme_btn.clicked.connect(self._toggle_theme)
        self._upd_theme_btn()
        tl.addWidget(self._theme_btn)
        tl.addSpacing(8)
        self._clk = label(self._hm, "clock")
        tl.addWidget(self._clk)
        v.addWidget(top)

        # ── Ana menü (beyaz) ──
        mb = QFrame()
        mb.setObjectName("menubar")
        ml = hbox(spacing=2, margins=(14, 0, 14, 0))
        mb.setLayout(ml)
        self._nav = {}
        grp = QButtonGroup(self)
        for key, name in NAV:
            b = QPushButton(name)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setIcon(icon(key, "mid", 17))
            b.setIconSize(QSize(17, 17))
            b.clicked.connect(lambda _c=False, k=key: self._show(k))
            grp.addButton(b)
            ml.addWidget(b)
            self._nav[key] = b
        self._nav_grp = grp
        ml.addStretch(1)
        v.addWidget(mb)

        # ── Sayfa başlığı ──
        body = QWidget()
        bl = QVBoxLayout(body)
        bl.setContentsMargins(24, 18, 24, 14)
        bl.setSpacing(14)
        head = hbox(spacing=12)
        tbox = QVBoxLayout()
        tbox.setSpacing(2)
        self._title = label("", "pageTitle")
        self._subtitle = label("", "pageSub")
        tbox.addWidget(self._title)
        tbox.addWidget(self._subtitle)
        head.addLayout(tbox)
        head.addStretch(1)
        rbox = QVBoxLayout()
        rbox.setSpacing(4)
        self._pill = label("", "srcBadge")
        self._cd_lbl = label("", "countdown")
        self._cd_lbl.setAlignment(Qt.AlignRight)
        rbox.addWidget(self._pill, 0, Qt.AlignRight)
        rbox.addWidget(self._cd_lbl, 0, Qt.AlignRight)
        head.addLayout(rbox)
        bl.addLayout(head)

        self._stack = QStackedWidget()
        bl.addWidget(self._stack, 1)
        v.addWidget(body, 1)

        # ── Durum çubuğu ──
        sb = QStatusBar()
        sb.setSizeGripEnabled(True)
        self._stat = QLabel("Başlatılıyor…")
        sb.addWidget(self._stat, 1)
        self._off_lbl = QLabel("")
        self._off_lbl.setObjectName("offline")
        self._off_lbl.setToolTip("İnternete ulaşılamıyor; uygulama son kaydedilen fiyatları "
                                 "gösteriyor. Bağlantı gelince kendiliğinden güncellenir.")
        self._off_lbl.hide()
        sb.addPermanentWidget(self._off_lbl)
        sb.addPermanentWidget(QLabel(f"{BRAND} {VERSION}" + ("  ·  DEMO" if DEMO else "")))
        self.setStatusBar(sb)
        self._pages = {}
        for key, build in (("home", self._build_home), ("fx", self._build_fx),
                           ("gold", self._build_gold), ("borsa", self._build_borsa),
                           ("crypto", self._build_crypto), ("chart", self._build_chart),
                           ("port", self._build_port), ("faiz", self._build_faiz),
                           ("src", self._build_src), ("favs", self._build_favs),
                           ("set", self._build_settings)):
            pg = QWidget()
            lay = QVBoxLayout(pg)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(12)
            build(pg, lay)
            self._stack.addWidget(pg)
            self._pages[key] = pg


        QShortcut(QKeySequence("F5"), self, activated=self._manual_refresh)
        QShortcut(QKeySequence("Ctrl+,"), self, activated=lambda: self._show("set"))
        for i, (key, _n) in enumerate(NAV[:9], start=1):
            QShortcut(QKeySequence(f"Ctrl+{i}"), self, activated=lambda k=key: self._show(k))

    # ═════════════════════════════════════════════════════════════════════════
    # Tema (koyu / açık)
    # ═════════════════════════════════════════════════════════════════════════
    def _upd_theme_btn(self):
        dark = self._theme == "dark"
        self._theme_btn.setIcon(icon("sun" if dark else "moon", "#FFFFFF", 17))
        self._theme_btn.setToolTip("Açık temaya geç" if dark else "Koyu temaya geç")

    def _toggle_theme(self):
        self._theme = "light" if self._theme == "dark" else "dark"
        self._settings["qt_theme"] = self._theme
        _save_json(SETTINGS_FILE, self._settings)
        set_theme(self._theme)
        _win_titlebar(self, self._theme == "dark")
        _retheme_icons()
        self._upd_theme_btn()
        if hasattr(self, "s_theme"):
            self.s_theme.set("Koyu" if self._theme == "dark" else "Açık")
        for k, b in self._nav.items():
            b.setIcon(icon(k, "primary" if k == self._page else "mid", 17))
        # Satır içi renk verilen yerleri yeniden çiz
        for L in self._home_lbl.values():
            L["_last"] = None
        for key, *_ in self.HOME_CARDS:
            self._upd_home_card(key)
        self._upd_fx_table()
        self._upd_gold_table()
        self._upd_borsa_table()
        self._upd_crypto_table()
        self._upd_port_table()
        self._upd_faiz_calc()
        self._render_verify()
        self._fav_keys = None
        if self._page == "favs":
            self._render_favs_page()
        if self._chart.get("pts"):
            self.ch_chg.setStyleSheet(f"color: {T['up' if getattr(self, '_ch_up', True) else 'down']};")
        self._draw_chart()
        self._pill_state = None
        self._upd_pill()

    # ═════════════════════════════════════════════════════════════════════════
    # Gezinme, saat, durum
    # ═════════════════════════════════════════════════════════════════════════
    def _show(self, key):
        self._page = key
        self._stack.setCurrentWidget(self._pages[key])
        if key in self._nav:
            self._nav[key].setChecked(True)
        else:                           # menüde olmayan sayfa (Favoriler)
            self._nav_grp.setExclusive(False)
            for b in self._nav.values():
                b.setChecked(False)
            self._nav_grp.setExclusive(True)
        for k, b in self._nav.items():
            b.setIcon(icon(k, "primary" if k == key else "mid", 17))
        self._favs_btn.setChecked(key == "favs")
        self._title.setText(PAGE_NAME[key])
        self._subtitle.setText(PAGE_SUB[key])
        self._upd_pill()
        self._upd_stat()
        self._cd_update()
        if key == "home" and time.time() - self._home_ts > 30:
            self._refresh_home()
        elif key == "favs":
            self._render_favs_page()
        elif key == "crypto" and time.time() - self._ccache["ts"] > CRYPTO_TTL:
            self._refresh_crypto()
        elif key == "chart" and not self._chart["pts"] and not self._chart["err"]:
            self._load_chart()
        elif key == "port":
            if time.time() - self._port_last > 30:
                self._refresh_port()
            if not self.p_cost.text().strip():
                self._port_autofill()

    def _clock_tick(self):
        if self.isMinimized():
            return
        hm = time.strftime("%H:%M")
        if hm != self._hm:
            self._hm = hm
            self._clk.setText(hm)
            self._upd_stat()
        self._cd_update()

    def _cd_update(self):
        due = self._next_due.get(self._page)
        rem = int(round(due - time.time())) if due else 0
        txt = (f"{rem} sn" if rem <= 120 else f"{(rem + 59) // 60} dk")
        new = f"{txt} sonra yenilenir" if rem > 0 else ""
        if self._cd_lbl.text() != new:
            self._cd_lbl.setText(new)

    def _set_stat(self, page, msg):
        if self._page == page:
            self._stat.setText(msg)

    def _upd_pill(self):
        p = self._page
        if p == "fx":
            src, fb = self._fx_src or self.fx_src.currentText(), self._fx_fb
        elif p == "gold":
            src, fb = self._gsrc or "kaynak yok", False
        elif p == "borsa":
            src, fb = self._bsrc or "kaynak yok", self._bfb
        elif p == "crypto":
            src, fb = self._csrc or SRC_BTCTURK, self._cfb
        else:
            src, fb = {"home": "Canlı özet", "chart": self._chart.get("sym") or "Grafik",
                       "faiz": "Hesaplayıcı", "src": "Kaynak yönetimi",
                       "set": f"Sürüm {VERSION}",
                       "favs": f"{len(self._favs)} favori", "port": "Portföy"}.get(p, ""), False
        text = f"Kaynak: {src}" + ("  ·  yedek kaynak" if fb else "") \
            if p in ("fx", "gold", "borsa", "crypto") else src
        state = (text, fb)
        if getattr(self, "_pill_state", None) == state:
            return
        self._pill_state = state
        self._pill.setText(text)
        self._pill.setProperty("warn", "true" if fb else "false")
        self._pill.style().unpolish(self._pill)
        self._pill.style().polish(self._pill)

    def _manual_refresh(self):
        p = self._page
        {"home": lambda: self._refresh_home(force=True),
         "favs": lambda: (self._refresh_fx(force=True), self._refresh_gold(force=True),
                          self._refresh_borsa(force=True), self._refresh_crypto(force=True)),
         "fx": lambda: self._refresh_fx(force=True),
         "gold": lambda: self._refresh_gold(force=True),
         "borsa": lambda: self._refresh_borsa(force=True),
         "crypto": lambda: self._refresh_crypto(force=True),
         "chart": self._load_chart,
         "faiz": self._upd_faiz_calc,
         "src": lambda: self._run_verify(manual=True),
         "set": lambda: self._check_updates(manual=True),
         "port": lambda: self._refresh_port(force=True)}[p]()

    def _upd_stat(self):
        self._upd_stat_base()
        note = self._stale_note(self._page) if self._page not in ("set", "faiz") else ""
        if note and not self._stat.text().endswith(note):
            self._stat.setText(self._stat.text() + note)

    def _upd_stat_base(self):
        p = self._page
        s = self._stat.setText
        if p == "fx":
            if self._fx_err and not self._buy:
                s(f"⚠ {self._fx_err}")
                return
            amt = _parse_amount(self.fx_amt.text())
            if amt is None:
                s("Miktar giriliyor…")
                return
            di = f"  ·  {self._fx_date}" if self._fx_date else ""
            fb = (f"  ·  ⚠ {self.fx_src.currentText()} alınamadı, yedek kaynak kullanılıyor"
                  if self._fx_fb else "")
            if self._buy:
                miss = [c for c in CODES if self._buy.get(c) is None]
                if miss:
                    fb += f"  ·  {', '.join(miss)} bu kaynakta yok"
            base = self.fx_base.currentText()
            what = (f"{_fmt(amt, 0 if amt == int(amt) else 2)} birim dövizin {base} karşılığı"
                    if self.fx_view.value() == FXV_UNIT else f"{_fmt(amt, 2)} {base} karşılığı")
            s(f"{self._fx_src or '—'}{di}  ·  {what}  ·  {self._hm}{fb}")
        elif p == "gold":
            if not self._srcs("gold"):
                s("Altın kaynağı eklenmedi — Kaynaklar sayfasından link ya da eklenti ekleyin")
                return
            if not self._gdata:
                s(f"⚠ {self._gerr}" if self._gerr else "Altın fiyatları bekleniyor…")
                return
            gr = self._gdata.get("gram")
            gls = f"  ·  Gram: {_fmt(gr[0], 2)} / {_fmt(gr[1], 2)} ₺" if gr else ""
            err = f"  ·  ⚠ {self._gerr}" if self._gerr else ""
            s(f"{self._gsrc or '—'}{gls}  ·  {self._hm}{err}")
        elif p == "borsa":
            if not self._srcs("borsa"):
                s("Borsa kaynağı eklenmedi — Kaynaklar sayfasından link ya da eklenti ekleyin")
                return
            if not self._bdata:
                s(f"⚠ Borsa verisi alınamadı: {self._berr}" if self._berr
                  else "Borsa verileri bekleniyor…")
                return
            fb = "  ·  ⚠ bağlantı hatası, son alınan veri gösteriliyor" if self._bfb else ""
            s(f"{self._bsrc}  ·  {len(self._bdata)} hisse  ·  {self._hm}{fb}")
        elif p == "crypto":
            if not self._cdata:
                s(f"⚠ Kripto fiyatları alınamadı: {self._cerr}" if self._cerr
                  else "Kripto fiyatları bekleniyor…")
                return
            err = f"  ·  ⚠ {self._cerr}" if self._cerr else ""
            ts = time.strftime("%H:%M:%S", time.localtime(self._ccache["ts"]))
            s(f"{self._csrc}  ·  {len(self._cdata)} coin  ·  {ts}{err}")
        elif p == "home":
            if not self._home_ts:
                s("Özet hazırlanıyor…")
                return
            srcs = sorted({v["src"] for v in self._home.values() if v.get("src")})
            s(f"Kaynaklar: {', '.join(srcs) or '—'}  ·  son güncelleme "
              f"{time.strftime('%H:%M', time.localtime(self._home_ts))}")
        elif p == "favs":
            n = len(self._favs)
            s(f"{n} favori" if n else "Henüz favori yok — tablolarda bir satıra çift tıklayın")
        elif p == "chart":
            ch = self._chart
            if ch["err"]:
                s(f"⚠ {ch['err']}")
            elif ch["pts"]:
                s(f"{ch['sym']}  ·  {len(ch['pts'])} veri noktası")
            else:
                s("Bir sembol seçip Göster'e basın")
        elif p == "faiz":
            s("Faiz oranını bankanızdan öğrenip yazın; net getiri stopaj düşülerek hesaplanır")
        elif p == "src":
            s(self.v_sum.text())
        elif p == "set":
            s(f"{BRAND} {VERSION}  ·  ayarlar otomatik kaydedilir  ·  veri klasörü: {DATA_DIR}")
        else:
            n = len(self._port)
            if not n:
                s("Portföy boş — yukarıdaki formdan alım ekleyin")
            elif self._port_err:
                s(f"{n} kayıt  ·  ⚠ {self._port_err}")
            else:
                t = f"  ·  fiyatlar {self._port_ts}" if self._port_ts else "  ·  fiyatlar alınıyor…"
                s(f"{n} kayıt{t}  ·  değerler bozdurma (alış) fiyatıyla hesaplanır")

    # ═════════════════════════════════════════════════════════════════════════
    # Özet (ana sayfa)
    # ═════════════════════════════════════════════════════════════════════════
    # (anahtar, başlık, alt başlık, tıklayınca)
    HOME_CARDS = [
        ("usd", "Amerikan Doları", "USD / TRY · satış", ("chart", "fx", "USD")),
        ("eur", "Euro", "EUR / TRY · satış", ("chart", "fx", "EUR")),
        ("gram", "Gram Altın", "24 ayar · satış", ("page", "gold", None)),
        ("ceyrek", "Çeyrek Altın", "satış", ("page", "gold", None)),
        ("gbp", "İngiliz Sterlini", "GBP / TRY · satış", ("chart", "fx", "GBP")),
        ("btc", "Bitcoin", "BTC / TRY", ("chart", "crypto", "BTC")),
        ("eth", "Ethereum", "ETH / TRY", ("chart", "crypto", "ETH")),
        ("port", "Portföyüm", "güncel değer", ("page", "port", None)),
    ]

    def _stat_card(self, title, sub, click=None, compact=False):
        """Başlık, alt başlık, büyük değer, değişim ve kaynak satırı olan kart."""
        card = ClickFrame() if click else panel("card")
        if click:
            card.clicked.connect(click)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        bar = QFrame()
        bar.setObjectName("accent")
        bar.setFixedHeight(3)
        lay.addWidget(bar)
        inner = QVBoxLayout()
        inner.setContentsMargins(*((16, 8, 16, 9) if compact else (18, 12, 18, 14)))
        inner.setSpacing(1 if compact else 2)
        lbls = {"title": label(title, "cardTitle"), "sub": label(sub, "cardSub"),
                "val": label("…", "cardValue"), "chg": label(" ", "cardChg"),
                "src": label(" ", "cardSrc")}
        inner.addWidget(lbls["title"])
        inner.addWidget(lbls["sub"])
        inner.addSpacing(2 if compact else 8)
        inner.addWidget(lbls["val"])
        inner.addWidget(lbls["chg"])
        inner.addSpacing(0 if compact else 4)
        inner.addWidget(lbls["src"])
        lay.addLayout(inner)
        lbls["_last"] = None
        return card, lbls

    def _build_home(self, pg, lay):
        grid = QGridLayout()
        grid.setSpacing(14)
        self._home_lbl = {}
        for i, (key, title, sub, act) in enumerate(self.HOME_CARDS):
            def go(a=act):
                if a[0] == "page":
                    self._show(a[1])
                else:
                    self.open_chart(a[1], a[2])
            card, lbls = self._stat_card(title, sub, go)
            r, c = divmod(i, 4)
            grid.addWidget(card, r, c)
            grid.setColumnStretch(c, 1)
            self._home_lbl[key] = lbls
        lay.addLayout(grid)
        lay.addWidget(label("Döviz kartları Döviz sayfasında seçili kaynaktan, altın kartları "
                            "Altın sayfasında seçili kaynaktan gelir. Dövizlerin günlük değişimi "
                            "Avrupa Merkez Bankası'nın son iki günlük referans kuruna göredir.",
                            "note", wrap=True))
        lay.addStretch(1)

    def _fx_daily_change(self):
        """ECB referans kurlarına göre son iş günündeki % değişim {kod: %}."""
        start = (dt.date.today() - dt.timedelta(days=10)).isoformat()
        j = _frank_get(f"{start}..", {"from": "TRY", "to": "USD,EUR,GBP"})
        days = sorted((j.get("rates") or {}).items())
        if len(days) < 2:
            return {}
        a, b = days[-2][1], days[-1][1]
        out = {}
        for c in ("USD", "EUR", "GBP"):
            if a.get(c) and b.get(c):
                out[c] = ((1 / b[c]) / (1 / a[c]) - 1) * 100
        return out

    def _refresh_home(self, force=False):
        self._req["home"] = self._req.get("home", 0) + 1
        rid = self._req["home"]
        fxsrc = self.fx_src.currentText()
        gsrc = self._src_by_label(self.g_src.currentText())

        def work():
            out = {}
            try:
                chg = self._fx_daily_change() if not DEMO else {}
            except Exception:
                chg = {}
            try:
                pairs, used, _d, _fb = self._fx_pairs(fxsrc, force)
                for code in ("USD", "EUR", "GBP"):
                    if code in pairs:
                        out[code.lower()] = {"val": pairs[code][1], "unit": "₺",
                                             "chg": chg.get(code), "src": used}
            except Exception:
                pass
            if gsrc is None:
                for key in ("gram", "ceyrek"):
                    out[key] = {"msg": "Altın kaynağı eklenmedi",
                                "hint": "Kaynaklar sayfasından ekleyebilirsiniz"}
            else:
                try:
                    units = self._gold_unit_prices(self._get_src(gsrc, force))
                    for key in ("gram", "ceyrek"):
                        if key in units:
                            out[key] = {"val": units[key][1], "unit": "₺", "chg": None,
                                        "src": gsrc.name}
                except Exception:
                    pass
            try:
                rows, csrc, _fb = self._get_crypto(force)
                for code, key in (("BTC", "btc"), ("ETH", "eth")):
                    r = next((x for x in rows if x["code"] == code), None)
                    if r:
                        out[key] = {"val": r["last"], "unit": "₺", "chg": r.get("chg"),
                                    "src": csrc, "usd": r.get("usd")}
            except Exception:
                pass
            self._ui(lambda: self._got_home(rid, out))

        self._bg(work)
        self._schedule("home", self._auto_ms, self._auto_home)

    def _auto_home(self):
        if self._page == "home" and not self.isMinimized():
            self._refresh_home(force=True)
        else:
            self._schedule("home", self._auto_ms, self._auto_home)

    def _got_home(self, rid, out):
        if rid != self._req.get("home"):
            return
        self._home.update(out)
        self._home_ts = time.time()
        for key, *_ in self.HOME_CARDS:
            self._upd_home_card(key, missing=key not in out and key != "port")
        self._upd_stat()

    def _upd_home_card(self, key, missing=False):
        L = self._home_lbl.get(key)
        if not L:
            return
        if key == "port":
            tot = self._port_tot
            if not tot or not tot[3]:
                state = ("—", "Portföy boş", "mid", "Portföy sayfasından alım ekleyebilirsiniz")
            else:
                tv, tc, priced, n = tot
                pl = tv - tc
                pct = f"  ({_pct(pl / tc * 100)})" if tc else ""
                state = (f"{_fmt(tv, 2)} ₺", f"{'▲' if pl >= 0 else '▼'} {_signed_tr(pl)} ₺{pct}",
                         "up" if pl >= 0 else "down", f"{n} alım · {priced}/{n} fiyatlandı")
        else:
            d = self._home.get(key)
            if d and d.get("msg"):
                state = ("—", d["msg"], "mid", d.get("hint", " "))
            elif not d:
                state = ("—", "alınamadı" if missing else " ", "mid", " ")
            else:
                v = d["val"]
                txt = _cfmt(v) if key in ("btc", "eth") else _fmt(v, 4 if v < 10 else 2)
                txt += f" {d['unit']}" if d["unit"] else ""
                c = d.get("chg")
                if c is None:
                    ctext, col = "günlük değişim yok", "mid"
                else:
                    ctext = (f"{'▲' if c >= 0 else '▼'} {'≈ ' if d.get('approx') else ''}"
                             f"{_pct(c)} bugün")
                    col = "up" if c >= 0 else "down"
                extra = f"  ·  {_cfmt(d['usd'])} $" if d.get("usd") else ""
                state = (txt, ctext, col, f"Kaynak: {d['src']}{extra}")
        if L["_last"] == state:
            return
        L["_last"] = state
        L["val"].setText(state[0])
        L["chg"].setText(state[1])
        L["chg"].setStyleSheet(f"color: {T[state[2]]};")
        L["src"].setText(state[3])


    # ═════════════════════════════════════════════════════════════════════════
    # Paylaşılan veri (kilitli önbellek — farklı iş parçacıkları aynı anda
    # TCMB'yi/altını çekmesin)
    # ═════════════════════════════════════════════════════════════════════════
    def _get_tcmb(self, force=False):
        with self._tcmb_lock:
            now = time.time()
            if force or not self._tcmb["bid"] or now - self._tcmb["ts"] > TCMB_TTL:
                bid, ask, d = self._remember("tcmb", _fetch_tcmb)
                self._tcmb.update({"ts": now, "bid": bid, "ask": ask, "date": d})
            return dict(self._tcmb)

    def _get_frank_try(self, force=False):
        """ECB: {kod: (alış, satış)} — 1 birim kaç ₺ (orta kur ±%1 makas)."""
        now = time.time()
        if (force or self._frank["rates"] is None or self._frank["base"] != "TRY"
                or now - self._frank["ts"] > FRANK_TTL):
            self._frank.update({"ts": now, "base": "TRY",
                                "rates": self._remember("ecb", lambda: _fetch_frank("TRY"))})
        out = {"TRY": (1.0, 1.0)}
        for k, v in self._frank["rates"].items():
            if v and k != "TRY":
                m = 1.0 / v
                out[k] = (m * 0.99, m * 1.01)
        return out

    def _fx_pairs(self, name, force=False):
        """Seçili döviz kaynağı: ({kod: (alış, satış)}, kullanılan ad, tarih, yedek_mi).
        Kaynak alınamazsa TCMB'ye, o da olmazsa ECB'ye düşer."""
        pairs, used, date, fb = None, "", "", False
        src = self._src_by_label(name)
        if src is not None:
            try:
                pairs, used = self._get_src(src, force), src.name
            except Exception as e:
                _write_log(f"{src.name} alınamadı: {e}")
        if pairs is None and name != SRC_FRANK:
            try:
                t = self._get_tcmb(force)
                pairs = {k: (t["bid"][k], t["ask"][k]) for k in t["bid"]}
                used, date, fb = SRC_TCMB, f"bülten {t['date']}", name != SRC_TCMB
            except Exception as e:
                _write_log(f"TCMB alınamadı: {e}")
        if pairs is None:
            pairs, used, fb = self._get_frank_try(force), SRC_FRANK, name != SRC_FRANK
        return pairs, used, date, fb

    def _get_try_rates(self):
        """1 birim döviz kaç ₺ (bozdurma/alış), seçili döviz kaynağına göre."""
        pairs, *_ = self._fx_pairs(self.fx_src.currentText())
        return {k: v[0] for k, v in pairs.items()}

    def _get_crypto(self, force=False):
        """Kilitli önbellek: sayfa, portföy ve otomatik doldurma aynı veriyi paylaşır."""
        with self._crypto_lock:
            c = self._ccache
            if force or c["data"] is None or time.time() - c["ts"] > CRYPTO_TTL:
                rows, src, fb = self._remember("crypto", _fetch_crypto)
                c.update({"ts": time.time(), "data": rows, "src": src, "fb": fb})
            return list(c["data"]), c["src"], c["fb"]

    def _debouncer(self, ms, fn):
        t = QTimer(self)
        t.setSingleShot(True)
        t.setInterval(ms)
        t.timeout.connect(fn)
        return t

    # ═════════════════════════════════════════════════════════════════════════
    # Döviz
    # ═════════════════════════════════════════════════════════════════════════
    def _build_fx(self, pg, lay):
        bar, row = toolbar()
        row.addWidget(label("Kaynak", "fieldLbl"))
        self.fx_src = combo(FX_BUILTIN + [x.label for x in self._srcs("fx")], 230)
        row.addWidget(self.fx_src)
        row.addSpacing(12)
        self.fx_view = Segmented([FXV_UNIT, FXV_CONV],
                                 FXV_CONV if self._settings.get("fx_view") == "conv" else FXV_UNIT)
        self.fx_view.setToolTip("Birim fiyatı: 1 dövizin baz para karşılığı · "
                                "Çevir: girilen baz tutarın her dövizdeki karşılığı")
        row.addWidget(self.fx_view)
        row.addSpacing(12)
        self.fx_amt_lbl = label("Adet", "fieldLbl")
        row.addWidget(self.fx_amt_lbl)
        self.fx_amt = line(100, "", "1", "c")
        row.addWidget(self.fx_amt)
        row.addSpacing(12)
        row.addWidget(label("Baz", "fieldLbl"))
        self.fx_base = combo(CODES, 90)
        row.addWidget(self.fx_base)
        row.addStretch(1)
        self.fx_q = search_box(190, "Kod veya ad ara")
        row.addWidget(self.fx_q)
        lay.addWidget(bar)

        self.fx_table = Table([("Kod", 130, "l", False), ("Para birimi", 240, "l", True),
                               ("Alış", 180, "r", False), ("Satış", 180, "r", False),
                               ("Simge", 90, "c", False)])
        self.fx_table.on_activate = lambda code: self._toggle_fav("fx", code)
        self.fx_table.on_menu = lambda code, pos: self._ctx("fx", code, pos)
        lay.addWidget(table_panel(self.fx_table), 1)
        lay.addWidget(label("Çift tıklayınca favorilere eklenir; sağ tıkla grafik, portföy ve baz "
                            "para birimi seçenekleri açılır.", "note"))

        self._fx_dbt = self._debouncer(220, self._refresh_fx)
        self.fx_src.currentTextChanged.connect(lambda _t: self._refresh_fx(force=True))
        self.fx_view.changed.connect(lambda _v: self._on_fxview())
        self.fx_amt.textEdited.connect(lambda _t: self._fx_dbt.start())
        self.fx_base.currentTextChanged.connect(lambda _t: self._on_base())
        self.fx_q.textChanged.connect(lambda _t: self._upd_fx_table())
        self._fx_heads()
        self._upd_fx_table()

    def _on_base(self):
        self._fx_heads()
        self._refresh_fx()

    def _fx_heads(self):
        """Görünüme göre miktar etiketi ve sütun başlıkları."""
        base = self.fx_base.currentText().upper()
        if self.fx_view.value() == FXV_UNIT:
            sym = META.get(base, {}).get("symbol", base)
            self.fx_amt_lbl.setText("Adet")
            self.fx_table.set_header(2, f"Alış ({sym})")
            self.fx_table.set_header(3, f"Satış ({sym})")
        else:
            self.fx_amt_lbl.setText(f"Tutar ({base})")
            self.fx_table.set_header(2, "Alış")
            self.fx_table.set_header(3, "Satış")

    def _on_fxview(self):
        self._settings["fx_view"] = "conv" if self.fx_view.value() == FXV_CONV else "unit"
        _save_json(SETTINGS_FILE, self._settings)
        self._fx_heads()
        self._upd_fx_table()

    def _refresh_fx(self, force=False):
        amt = _parse_amount(self.fx_amt.text())
        if amt is None:
            self._set_stat("fx", "Miktar giriliyor…")
            return
        base, name = self.fx_base.currentText().upper(), self.fx_src.currentText()
        self._req["fx"] += 1
        rid = self._req["fx"]
        if not self._buy:
            self._set_stat("fx", "Döviz verileri alınıyor…")

        def work():
            try:
                pairs, used, date, fb = self._fx_pairs(name, force)
                if base not in pairs:
                    raise ValueError(f"{base} bu kaynakta yok — başka bir baz para seçin")
                bid = {k: v[0] for k, v in pairs.items()}
                ask = {k: v[1] for k, v in pairs.items()}
                br, sr = _conv_tcmb(amt, base, bid, ask)
                self._ui(lambda: self._got_fx(rid, br, sr, used, date, fb, amt))
            except Exception as e:
                msg = f"Döviz verisi alınamadı: {_friendly_err(e)}"
                self._ui(lambda: self._got_fx_err(rid, msg))

        self._bg(work)
        self._schedule("fx", self._auto_ms, lambda: self._refresh_fx(force=True))

    def _got_fx(self, rid, br, sr, src, date, fb, amt):
        if rid != self._req["fx"]:
            return
        self._buy, self._sell, self._fx_amt = br, sr, amt
        self._fx_src, self._fx_date, self._fx_fb, self._fx_err = src, date, fb, ""
        self._upd_fx_table()
        self._upd_pill()

    def _got_fx_err(self, rid, msg):
        if rid != self._req["fx"]:
            return
        self._fx_err = msg
        self._upd_stat()

    def _upd_fx_table(self):
        base = self.fx_base.currentText().upper()
        unit = self.fx_view.value() == FXV_UNIT
        amt = self._fx_amt
        q = self.fx_q.text().strip().casefold()
        rows = []
        for code in CODES:
            m = META[code]
            bv, sv = self._buy.get(code), self._sell.get(code)
            d = _dec(code, bv) if bv is not None else 2
            lo = hi = None
            if bv is None or sv is None or bv <= 0 or sv <= 0:
                bs = ss = "—"
            elif unit and amt:
                # 1 birim bu para = kaç baz para (adet ile çarpılır). Çeviri tablosunda
                # "amt baz → sv birim" olduğundan 1 birim = amt / sv baz.
                lo, hi = sorted((amt / sv, amt / bv))
                lo, hi = lo * amt, hi * amt
                dd = 2 if code == base else None
                bs = _fmt(lo, dd or (4 if lo < 10 else 2))
                ss = _fmt(hi, dd or (4 if hi < 10 else 2))
            else:
                lo, hi = min(bv, sv), max(bv, sv)
                bs, ss = _fmt(lo, d), _fmt(hi, d)
            tb, ts_ = self._buy.get("TRY"), self._sell.get("TRY")
            if bv and sv and tb and ts_ and code != "TRY":
                one = ((tb + ts_) / 2) / ((bv + sv) / 2)    # 1 birim kaç ₺ (orta)
                self._fav_values[f"fx:{code}"] = {
                    "title": code, "subtitle": m["name"], "icon": m["symbol"],
                    "main": f"{_fmt(one, 4 if one < 10 else 2)} ₺", "trend": None,
                    "detail": f"1 {code} · {m['name']}"}
            if q and q not in code.casefold() and q not in m["name"].casefold():
                continue
            star = "★  " if f"fx:{code}" in self._favs else ""
            is_base = code == base
            rows.append({"id": code, "cells": [f"{star}{code}", m["name"], bs, ss, m["symbol"]],
                         "sort": [code, m["name"], lo, hi, m["symbol"]],
                         "bg": "primary_lt" if is_base else None, "bold": is_base,
                         "fg": {0: "gold"} if star else None})
        self.fx_table.set_rows(rows)
        self._upd_stat()
        self._render_favs_btn()

    # ═════════════════════════════════════════════════════════════════════════
    # Altın
    # ═════════════════════════════════════════════════════════════════════════
    def _empty_src_box(self, kind):
        """Kaynak yokken tablo yerine gösterilen kutu."""
        box = panel()
        v = QVBoxLayout(box)
        v.setContentsMargins(30, 50, 30, 50)
        v.setSpacing(10)
        what = {"gold": "altın", "borsa": "borsa"}[kind]
        t = label(f"Henüz bir {what} kaynağı eklenmedi", "emptyTitle")
        t.setAlignment(Qt.AlignCenter)
        e = label(f"{BRAND}, yerleşik olarak yalnızca resmi ve açık veri kaynaklarını kullanır "
                  f"(TCMB, Avrupa Merkez Bankası, BtcTurk). {what.capitalize()} fiyatları için "
                  "kendi kaynağınızı ekleyin: fiyatların tablo halinde durduğu bir sayfanın "
                  "linkini yapıştırabilir ya da kaynaklar klasörüne bir eklenti "
                  "koyabilirsiniz.", "empty", wrap=True)
        e.setAlignment(Qt.AlignCenter)
        e.setFixedWidth(620)
        add = button("Linkten kaynak ekle", "primary", "plus")
        add.clicked.connect(lambda: self._add_link_dialog(kind))
        more = button("Kaynaklar sayfası", None, "src")
        more.clicked.connect(lambda: self._show("src"))
        v.addWidget(t)
        e.setMinimumHeight(e.heightForWidth(620) + 4)
        v.addLayout(hbox(None, e, None))
        v.addSpacing(6)
        v.addLayout(hbox(None, add, more, None))
        v.addStretch(1)
        return box

    def _build_gold(self, pg, lay):
        bar, row = toolbar()
        row.addWidget(label("Kaynak", "fieldLbl"))
        self.g_src = combo([s.label for s in self._srcs("gold")] or [NO_SRC], 260)
        row.addWidget(self.g_src)
        row.addSpacing(12)
        row.addWidget(label("Miktar", "fieldLbl"))
        self.g_amt = line(90, "", "1", "c")
        row.addWidget(self.g_amt)
        row.addWidget(label("Birim", "fieldLbl"))
        self.g_unit = combo(list(GOLD_SHORT.values()), 110)
        row.addWidget(self.g_unit)
        row.addStretch(1)
        lay.addWidget(bar)
        self.g_table = Table([("Tür", 130, "l", False), ("Açıklama", 230, "l", True),
                              ("1 adet (satış) ₺", 170, "r", False),
                              ("Bozdurma / alış ₺", 180, "r", False),
                              ("Satın alma / satış ₺", 190, "r", False)], sortable=False)
        self.g_table.on_activate = lambda k: self._toggle_fav("gold", k)
        self.g_table.on_menu = lambda k, pos: self._ctx("gold", k, pos)
        self.g_card = table_panel(self.g_table)
        lay.addWidget(self.g_card, 1)
        self.g_empty = self._empty_src_box("gold")
        lay.addWidget(self.g_empty, 1)
        self.g_note = label("Alış / satış sütunları, yukarıdaki miktar ve birimin her türdeki "
                            "karşılığıdır. Sikke fiyatı kaynakta yoksa gram fiyatından saf altına "
                            "göre (22 ayar = 0,916) hesaplanır.", "note", wrap=True)
        lay.addWidget(self.g_note)
        self.g_src.currentTextChanged.connect(lambda _t: self._refresh_gold(force=True))
        self.g_amt.textEdited.connect(lambda _t: self._upd_gold_table())
        self.g_unit.currentTextChanged.connect(lambda _t: self._upd_gold_table())
        self._gold_empty_state()
        self._upd_gold_table()

    def _gold_empty_state(self):
        has = bool(self._srcs("gold"))
        for w in (self.g_card, self.g_note):
            w.setVisible(has)
        self.g_empty.setVisible(not has)
        self.g_src.setEnabled(has)

    def _refresh_gold(self, force=False):
        src = self._src_by_label(self.g_src.currentText())
        self._req["gold"] += 1
        rid = self._req["gold"]
        if src is None:
            self._gdata, self._gsrc, self._gerr = {}, "", ""
            self._upd_gold_table()
            self._upd_pill()
            return
        if not self._gdata:
            self._set_stat("gold", "Altın fiyatları alınıyor…")

        def work():
            try:
                data = self._get_src(src, force)
                self._ui(lambda: self._got_gold(rid, data, src.name, False))
            except Exception as e:
                msg = f"{src.name}: {_friendly_err(e)}"
                self._ui(lambda: self._got_gold_err(rid, msg))

        self._bg(work)
        self._schedule("gold", self._auto_ms, lambda: self._refresh_gold(force=True))

    def _got_gold(self, rid, data, src, fb):
        if rid != self._req["gold"]:
            return
        self._gdata, self._gsrc, self._gfb, self._gerr = data, src, fb, ""
        self._upd_gold_table()
        self._upd_pill()
        if self._port:
            self._upd_port_table()

    def _got_gold_err(self, rid, msg):
        if rid != self._req["gold"]:
            return
        self._gerr = msg
        self._upd_stat()

    def _gold_unit_prices(self, data=None):
        """Her altın türünün 1 adet (bozdurma, satış) ₺ fiyatı."""
        data = data if data is not None else self._gdata
        out, gr = {}, data.get("gram")
        for key in GOLD_KEYS:
            if data.get(key):
                out[key] = data[key]
            elif gr:
                w = GOLD_GRAM[key]
                out[key] = (gr[0] * w, gr[1] * w)
        return out

    def _upd_gold_table(self):
        amt = _parse_amount(self.g_amt.text())
        unit = GOLD_BY_SHORT.get(self.g_unit.currentText(), "gram")
        units = self._gold_unit_prices() if self._gdata else {}
        rows = []
        for key, label_, sym, *_w in GOLD_ITEMS:
            star = "★  " if f"gold:{key}" in self._favs else ""
            cells = [f"{star}{GOLD_SHORT[key]}", label_, "—", "—", "—"]
            if key in units and amt is not None:
                tg = amt * GOLD_GRAM[unit]
                n = tg / GOLD_GRAM[key]
                cells[2:] = [_fmt(units[key][1], 2), _fmt(n * units[key][0], 2),
                             _fmt(n * units[key][1], 2)]
            if key in units:
                self._fav_values[f"gold:{key}"] = {
                    "title": f"{GOLD_SHORT[key]} Altın", "subtitle": label_, "icon": "◆",
                    "main": f"{_fmt(units[key][1], 2)} ₺", "trend": None,
                    "detail": f"1 adet · alış {_fmt(units[key][0], 2)} ₺"}
            rows.append({"id": key, "cells": cells, "bg": "gold_lt" if key == "gram" else None,
                         "bold_cols": (0,), "fg": {0: "gold"} if star else None})
        self.g_table.set_rows(rows)
        if amt is None and self._page == "gold":
            self._set_stat("gold", "Miktar giriliyor…")
        else:
            self._upd_stat()
        self._render_favs_btn()

    # ═════════════════════════════════════════════════════════════════════════
    # Borsa
    # ═════════════════════════════════════════════════════════════════════════
    def _build_borsa(self, pg, lay):
        bar, row = toolbar()
        row.addWidget(label("Kaynak", "fieldLbl"))
        self.b_src = combo([s.label for s in self._srcs("borsa")] or [NO_SRC], 260)
        row.addWidget(self.b_src)
        row.addSpacing(12)
        self.b_q = search_box(220, "Kod ara")
        row.addWidget(self.b_q)
        self.b_hint = label("", "hint")
        row.addWidget(self.b_hint)
        row.addStretch(1)
        lay.addWidget(bar)
        self.b_table = Table([("Kod", 220, "l", True), ("Son", 140, "r", False),
                              ("Değişim", 120, "r", False), ("Düşük", 130, "r", False),
                              ("Yüksek", 130, "r", False), ("Önceki kapanış", 150, "r", False)])
        self.b_table.on_activate = lambda code: self._toggle_fav("borsa", code)
        self.b_table.on_menu = lambda code, pos: self._ctx("borsa", code, pos)
        self.b_card = table_panel(self.b_table)
        lay.addWidget(self.b_card, 1)
        self.b_empty = self._empty_src_box("borsa")
        lay.addWidget(self.b_empty, 1)
        self.b_src.currentTextChanged.connect(lambda _t: self._refresh_borsa(force=True))
        self.b_q.textChanged.connect(lambda _t: self._upd_borsa_table())
        self._borsa_empty_state()

    def _borsa_empty_state(self):
        has = bool(self._srcs("borsa"))
        self.b_card.setVisible(has)
        self.b_empty.setVisible(not has)
        self.b_src.setEnabled(has)
        self.b_q.setEnabled(has)

    def _refresh_borsa(self, force=False):
        src = self._src_by_label(self.b_src.currentText())
        self._req["borsa"] += 1
        rid = self._req["borsa"]
        if src is None:
            self._bdata, self._bsrc, self._berr = [], "", ""
            self._upd_borsa_table()
            self._upd_pill()
            return
        if not self._bdata:
            self._set_stat("borsa", "Borsa verileri alınıyor…")
        old = list(self._bdata) if self._bsrc == src.name else None

        def work():
            try:
                data = self._get_src(src, force)
                self._ui(lambda: self._got_borsa(rid, list(data), src, False))
            except Exception as e:
                msg = _friendly_err(e)
                if old:
                    self._ui(lambda: self._got_borsa(rid, old, src, True,
                                                     f"Erişilemedi, eski veri gösteriliyor: {msg}"))
                else:
                    self._ui(lambda: self._got_borsa_err(rid, msg))

        self._bg(work)
        self._schedule("borsa", self._auto_ms, self._auto_borsa)

    def _auto_borsa(self):
        if (self._page != "borsa" or self.isMinimized()) and self._bdata:
            self._schedule("borsa", self._auto_ms, self._auto_borsa)
            return
        self._refresh_borsa(force=True)

    def _got_borsa(self, rid, data, src, fb, msg=""):
        if rid != self._req["borsa"]:
            return
        self._bdata, self._bsrc, self._bfb, self._bcurr = data, src.name, fb, src.curr
        self._berr = msg if fb else ""
        self._upd_borsa_table()
        self._upd_pill()
        if self._port:
            self._upd_port_table()

    def _got_borsa_err(self, rid, msg):
        if rid != self._req["borsa"]:
            return
        self._bdata, self._berr = [], msg
        self._upd_borsa_table()
        self._upd_pill()

    def _upd_borsa_table(self):
        q = self.b_q.text().strip().upper()
        sym = {"TRY": "₺", "USD": "$", "EUR": "€"}.get(self._bcurr, self._bcurr)
        rows = []
        for r in self._bdata:
            chg = r.get("chg")
            has_chg = isinstance(chg, (int, float))
            trend = ("up" if chg > 0 else "down") if has_chg and chg else None
            self._fav_values[f"borsa:{r['code']}"] = {
                "title": r["code"], "icon": "▲", "subtitle": self._bsrc or "Borsa",
                "main": f"{_fmt(r['last'], 2)} {sym}", "trend": trend,
                "detail": f"Değişim {_pct(chg) if has_chg else '—'}"}
            if q and q not in r["code"]:
                continue
            star = "★  " if f"borsa:{r['code']}" in self._favs else ""
            fg = {2: trend} if trend else {}
            if star:
                fg[0] = "gold"
            f2 = lambda v: _fmt(v, 2) if v else "—"  # noqa
            rows.append({"id": r["code"], "cells": [
                f"{star}{r['code']}", _fmt(r["last"], 2), _pct(chg) if has_chg else "—",
                f2(r.get("low")), f2(r.get("high")), f2(r.get("close"))],
                "sort": [r["code"], r["last"], chg if has_chg else None,
                         r.get("low"), r.get("high"), r.get("close")],
                "fg": fg, "bold_cols": (0,)})
        self.b_table.set_rows(rows)
        self.b_hint.setText(f"{len(rows)} sonuç" if q else "")
        self._upd_stat()
        self._render_favs_btn()

    # ═════════════════════════════════════════════════════════════════════════
    # Kripto
    # ═════════════════════════════════════════════════════════════════════════
    def _build_crypto(self, pg, lay):
        bar, row = toolbar()
        self.c_q = search_box(240, "BTC, ethereum, sol…")
        row.addWidget(self.c_q)
        self.c_hint = label("", "hint")
        row.addWidget(self.c_hint)
        row.addStretch(1)
        row.addWidget(label("Hacme göre sıralı · başlığa tıklayarak sıralayabilirsiniz", "note"))
        lay.addWidget(bar)
        self.c_table = Table([("Coin", 110, "l", False), ("Ad", 160, "l", True),
                              ("Son ₺", 150, "r", False), ("Son $", 120, "r", False),
                              ("24 saat", 95, "r", False), ("Düşük ₺", 140, "r", False),
                              ("Yüksek ₺", 140, "r", False), ("Hacim ₺", 110, "r", False)])
        self.c_table.on_activate = lambda code: self._toggle_fav("crypto", code)
        self.c_table.on_menu = lambda code, pos: self._ctx("crypto", code, pos)
        lay.addWidget(table_panel(self.c_table), 1)
        lay.addWidget(label("Fiyatlar BtcTurk'ün anlık işlem fiyatlarıdır. $ sütunu aynı borsadaki "
                            "USDT/TRY ile hesaplanır. Kripto paralar 7/24 işlem görür.", "note"))
        self.c_q.textChanged.connect(lambda _t: self._upd_crypto_table())

    def _refresh_crypto(self, force=False):
        self._req["crypto"] += 1
        rid = self._req["crypto"]
        if not self._cdata:
            self._set_stat("crypto", "Kripto fiyatları alınıyor…")

        def work():
            try:
                rows, src, fb = self._get_crypto(force)
                self._ui(lambda: self._got_crypto(rid, rows, src, fb, ""))
            except Exception as e:
                err = _friendly_err(e)
                self._ui(lambda: self._got_crypto(rid, None, "", False, err))

        self._bg(work)
        self._schedule("crypto", self._auto_on and CRYPTO_AUTO_MS, self._auto_crypto)

    def _auto_crypto(self):
        # Sayfa açık değilken 30 sn'de bir istek atma; favoriler/portföy için 2 dk yeter
        if (self._page != "crypto" or self.isMinimized()) and self._cdata \
                and time.time() - self._ccache["ts"] < 120:
            self._schedule("crypto", self._auto_on and CRYPTO_AUTO_MS, self._auto_crypto)
            return
        self._refresh_crypto(force=True)

    def _got_crypto(self, rid, rows, src, fb, err):
        if rid != self._req["crypto"]:
            return
        if rows is not None:
            self._cdata, self._csrc, self._cfb, self._cerr = rows, src, fb, ""
        else:
            self._cerr = err          # eski liste (varsa) ekranda kalır
        self._upd_crypto_table()
        self._upd_pill()

    def _upd_crypto_table(self):
        q = self.c_q.text().strip().casefold()
        rows = []
        for r in self._cdata:
            chg = r.get("chg")
            trend = ("up" if chg > 0 else "down") if chg else None
            self._fav_values[f"crypto:{r['code']}"] = {
                "title": r["code"], "subtitle": r["name"] or "Kripto", "icon": "₿",
                "main": f"{_cfmt(r['last'])} ₺", "trend": trend,
                "detail": f"24 saat {_pct(chg)}" + (f" · {_cfmt(r['usd'])} $" if r.get("usd")
                                                    else "")}
            # Kod ya da adın bir kelimesi aranan metinle başlamalı ("eth" → Tether değil)
            if q and not (r["code"].casefold().startswith(q)
                          or any(w.startswith(q) for w in r["name"].casefold().split())):
                continue
            star = "★  " if f"crypto:{r['code']}" in self._favs else ""
            fg = {4: trend} if trend else {}
            if star:
                fg[0] = "gold"
            rows.append({"id": r["code"], "cells": [
                f"{star}{r['code']}", r["name"], _cfmt(r["last"]), _cfmt(r.get("usd")),
                _pct(chg), _cfmt(r.get("low")), _cfmt(r.get("high")),
                _compact(r.get("vol_try"))],
                "sort": [r["code"], r["name"], r["last"], r.get("usd"), chg, r.get("low"),
                         r.get("high"), r.get("vol_try")],
                "fg": fg, "bold_cols": (0,)})
        self.c_table.set_rows(rows)
        self.c_hint.setText(f"{len(rows)} sonuç" if q else "")
        self._upd_stat()
        self._render_favs_btn()


    # ═════════════════════════════════════════════════════════════════════════
    # Grafik
    # ═════════════════════════════════════════════════════════════════════════
    def _build_chart(self, pg, lay):
        bar, row = toolbar()
        row.addWidget(label("Tür", "fieldLbl"))
        self.ch_kind = Segmented(list(CH_KINDS), "Döviz")
        row.addWidget(self.ch_kind)
        row.addSpacing(12)
        row.addWidget(label("Sembol", "fieldLbl"))
        self.ch_sym = combo(CODES[1:], 150, editable=True)
        self.ch_sym.setCurrentText("USD")
        row.addWidget(self.ch_sym)
        row.addSpacing(12)
        row.addWidget(label("Dönem", "fieldLbl"))
        self.ch_rng = Segmented([r[0] for r in RANGES], "3A")
        for lbl, _d in RANGES:
            self.ch_rng._btn[lbl].setToolTip(RANGE_TEXT[lbl])
        row.addWidget(self.ch_rng)
        row.addSpacing(8)
        gb = button("Göster", "primary")
        gb.clicked.connect(lambda: self._load_chart())
        row.addWidget(gb)
        row.addStretch(1)
        lay.addWidget(bar)

        card = panel()
        cl = QVBoxLayout(card)
        cl.setContentsMargins(18, 14, 18, 10)
        info = hbox(spacing=14)
        self.ch_title = label("", "chartTitle")
        self.ch_price = label("", "chartPrice")
        self.ch_chg = label("", "cardChg")
        self.ch_hover = label("", "hint")
        info.addWidget(self.ch_title)
        info.addWidget(self.ch_price)
        info.addWidget(self.ch_chg)
        info.addStretch(1)
        info.addWidget(self.ch_hover)
        cl.addLayout(info)
        if _MPL:
            self._fig = Figure(figsize=(8, 4), dpi=100)
            self._canvas = FigureCanvasQTAgg(self._fig)
            self._canvas.mpl_connect("motion_notify_event", self._on_chart_hover)
            self._ax = None
            cl.addWidget(self._canvas, 1)
        else:
            e = label("Grafikler için matplotlib gerekli:\n\npip install matplotlib", "empty")
            e.setAlignment(Qt.AlignCenter)
            cl.addWidget(e, 1)
        lay.addWidget(card, 1)

        self.ch_kind.changed.connect(lambda v: self._on_chart_kind(CH_KINDS[v]))
        self.ch_rng.changed.connect(lambda v: self._load_chart(rng=v))
        self.ch_sym.activated.connect(lambda _i: self._load_chart())
        self.ch_sym.lineEdit().returnPressed.connect(self._load_chart)

    def _chart_values(self, kind):
        if kind == "fx":
            return CODES[1:]
        if kind == "gold":
            return list(GOLD_SHORT.values())
        if kind == "borsa":
            return [r["code"] for r in self._bdata]
        return [r["code"] for r in self._cdata[:60]] or CRYPTO_TOP

    def _set_combo_values(self, cb, values, text):
        cb.blockSignals(True)
        cb.clear()
        cb.addItems(values)
        cb.setCurrentText(text)
        cb.blockSignals(False)

    def _on_chart_kind(self, kind):
        self._chart["kind"] = kind
        self._set_combo_values(self.ch_sym, self._chart_values(kind),
                               {"fx": "USD", "crypto": "BTC"}[kind])
        self._load_chart()

    def open_chart(self, kind, code):
        """Herhangi bir sayfadan grafiğe geçiş. Grafiği olmayan türlerde (altın, borsa:
        geçmiş fiyat için açık bir kaynak yok) ilgili sayfaya gider."""
        if kind not in CH_LABELS:
            self._show({"gold": "gold", "borsa": "borsa"}.get(kind, "home"))
            return
        self._chart["kind"] = kind
        self.ch_kind.set(CH_LABELS[kind])
        self._set_combo_values(self.ch_sym, self._chart_values(kind), code)
        self._show("chart")
        self._load_chart()

    def _load_chart(self, rng=None):
        if not _MPL:
            return
        kind = self._chart["kind"]
        code = self.ch_sym.currentText().strip().upper()
        rng = rng or self.ch_rng.value() or "3A"
        if not code:
            return
        self._req["chart"] += 1
        rid = self._req["chart"]
        self.ch_title.setText("Yükleniyor…")
        self.ch_price.setText("")
        self.ch_chg.setText("")
        self._set_stat("chart", "Geçmiş fiyatlar alınıyor…")

        def work():
            try:
                pts, title, unit, sym = history_for(kind, code, rng)
                self._ui(lambda: self._got_chart(rid, pts, title, unit, sym, rng, ""))
            except Exception as e:
                err = str(e) if isinstance(e, ValueError) else _friendly_err(e)
                self._ui(lambda: self._got_chart(rid, [], "", "", "", rng, err))

        self._bg(work)

    def _got_chart(self, rid, pts, title, unit, sym, rng, err):
        if rid != self._req["chart"]:
            return
        self._chart.update({"pts": pts, "title": title, "unit": unit, "sym": sym,
                            "rng": rng, "err": err})
        if pts:
            first, last = pts[0][1], pts[-1][1]
            chg = (last - first) / first * 100 if first else 0
            dec = 4 if last < 1 else 2
            self.ch_title.setText(title)
            self.ch_price.setText(f"{_fmt(last, dec)} {unit}")
            self.ch_chg.setText(f"{'▲' if chg >= 0 else '▼'} {_pct(chg)}  ·  son {RANGE_TEXT[rng]}")
            self._ch_up = chg >= 0
            self.ch_chg.setStyleSheet(f"color: {T['up' if chg >= 0 else 'down']};")
        else:
            self.ch_title.setText("Grafik yüklenemedi")
        self._draw_chart()
        self._upd_pill()
        self._upd_stat()

    def _draw_chart(self):
        if not _MPL:
            return
        ch = self._chart
        self._fig.clear()
        self._fig.set_facecolor(T["surf"])
        ax = self._fig.add_subplot(111)
        ax.set_facecolor(T["surf"])
        self._ax = ax
        self._hover_artists = None
        if not ch["pts"]:
            ax.axis("off")
            ax.text(0.5, 0.5, ch["err"] or "Grafik için bir sembol seçin", ha="center",
                    va="center", color=T["mid"], fontsize=11, transform=ax.transAxes, wrap=True)
            self._canvas.draw_idle()
            return
        xs = [t for t, _ in ch["pts"]]
        ys = [v for _, v in ch["pts"]]
        col = T["primary"]
        lo, hi = min(ys), max(ys)
        pad = (hi - lo) * 0.08 or hi * 0.01
        ax.plot(xs, ys, color=col, lw=1.8, solid_capstyle="round")
        ax.fill_between(xs, ys, lo - pad, color=col, alpha=0.07)
        ax.axhline(ys[0], color=T["lo"], lw=0.8, ls=(0, (3, 3)))
        end_col = T["up"] if ys[-1] >= ys[0] else T["down"]
        ax.scatter([xs[-1]], [ys[-1]], color=end_col, s=26, zorder=3)
        ax.set_ylim(lo - pad, hi + pad)
        ax.set_xlim(xs[0], xs[-1])
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
        ax.spines["bottom"].set_color(T["border"])
        ax.tick_params(colors=T["mid"], labelsize=9, length=0, pad=6)
        ax.grid(True, axis="y", color=T["grid"], lw=0.8)
        ax.set_axisbelow(True)
        dec = 4 if hi < 1 else 2
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _p: _fmt(v, dec)))
        ax.yaxis.tick_right()
        ax.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=4, maxticks=8))
        ax.xaxis.set_major_formatter(mdates.DateFormatter(
            "%m.%Y" if ch["rng"] in ("1Y", "5Y") else "%d.%m"))
        vline = ax.axvline(xs[-1], color=T["lo"], lw=0.8, ls="--", visible=False)
        dot = ax.scatter([xs[-1]], [ys[-1]], s=44, color=col, edgecolor=T["surf"],
                         linewidth=1.5, zorder=4, visible=False)
        self._hover_artists = (vline, dot, [mdates.date2num(x) for x in xs], xs, ys, dec)
        self._fig.subplots_adjust(left=0.02, right=0.92, top=0.97, bottom=0.09)
        self._canvas.draw_idle()

    def _on_chart_hover(self, event):
        ha = getattr(self, "_hover_artists", None)
        if not ha or event.inaxes is not self._ax or event.xdata is None:
            if ha and ha[0].get_visible():
                ha[0].set_visible(False)
                ha[1].set_visible(False)
                self.ch_hover.setText("")
                self._canvas.draw_idle()
            return
        vline, dot, nums, xs, ys, dec = ha
        i = min(max(bisect.bisect_left(nums, event.xdata), 0), len(nums) - 1)
        if i > 0 and abs(nums[i - 1] - event.xdata) < abs(nums[i] - event.xdata):
            i -= 1
        vline.set_xdata([xs[i], xs[i]])
        vline.set_visible(True)
        dot.set_offsets([[nums[i], ys[i]]])
        dot.set_visible(True)
        self.ch_hover.setText(f"{xs[i].strftime('%d.%m.%Y')}    "
                              f"{_fmt(ys[i], dec)} {self._chart['unit']}")
        self._canvas.draw_idle()

    # ═════════════════════════════════════════════════════════════════════════
    # Portföy
    # ═════════════════════════════════════════════════════════════════════════
    PORT_COLS = [("Tür", 96, "l"), ("Varlık", 200, "l"), ("Alış tarihi", 100, "c"),
                 ("Miktar", 80, "r"), ("Alış fiyatı ₺", 140, "r"), ("Güncel ₺", 135, "r"),
                 ("Değer ₺", 140, "r"), ("Kâr / zarar ₺", 130, "r"), ("K/Z %", 80, "r")]

    def _build_port(self, pg, lay):
        sums = QGridLayout()
        sums.setSpacing(14)
        self._sum = {}
        for i, (key, title) in enumerate([("value", "Toplam değer"), ("cost", "Toplam maliyet"),
                                          ("pl", "Kâr / zarar")]):
            card, lbls = self._stat_card(title, " ")
            lbls["chg"].hide()
            sums.addWidget(card, 0, i)
            sums.setColumnStretch(i, 1)
            self._sum[key] = lbls
        lay.addLayout(sums)

        form = panel()
        fl = QVBoxLayout(form)
        fl.setContentsMargins(14, 10, 14, 10)
        fl.setSpacing(8)
        r1 = hbox()
        r1.addWidget(label("Tür", "fieldLbl"))
        self.p_kind = combo(list(PORT_KINDS), 100)
        r1.addWidget(self.p_kind)
        r1.addSpacing(10)
        r1.addWidget(label("Varlık", "fieldLbl"))
        self.p_code = combo(CODES[1:], 130, editable=True)
        self.p_code.setCurrentText("USD")
        r1.addWidget(self.p_code)
        r1.addSpacing(10)
        r1.addWidget(label("Miktar", "fieldLbl"))
        self.p_qty = line(100, "örn. 2,5")
        r1.addWidget(self.p_qty)
        r1.addSpacing(10)
        r1.addWidget(label("Alış fiyatı ₺ (birim)", "fieldLbl"))
        self.p_cost = line(120)
        r1.addWidget(self.p_cost)
        cur = button("Güncel fiyat", None, "refresh")
        cur.setToolTip("Bugünkü satış fiyatını yaz")
        cur.clicked.connect(lambda: self._port_autofill())
        r1.addWidget(cur)
        r1.addStretch(1)
        fl.addLayout(r1)
        r2 = hbox()
        r2.addWidget(label("Alış tarihi", "fieldLbl"))
        self.p_date = line(110, "GG.AA.YYYY", dt.date.today().strftime("%d.%m.%Y"), "c")
        r2.addWidget(self.p_date)
        r2.addSpacing(10)
        add = button("Alım ekle", "primary", "plus")
        add.clicked.connect(lambda: self._port_add())
        r2.addWidget(add)
        r2.addSpacing(8)
        self.p_cost_lbl = label("", "hint")
        r2.addWidget(self.p_cost_lbl)
        r2.addStretch(1)
        dl = button("Seçiliyi sil", "danger", "trash", "down")
        dl.clicked.connect(self._port_del_selected)
        r2.addWidget(dl)
        fl.addLayout(r2)
        lay.addWidget(form)

        tree = QTreeWidget()
        tree.setColumnCount(len(self.PORT_COLS))
        tree.setHeaderLabels([c[0] for c in self.PORT_COLS])
        tree.setRootIsDecorated(True)
        tree.setUniformRowHeights(True)
        tree.setAlternatingRowColors(True)
        tree.setSelectionMode(QAbstractItemView.SingleSelection)
        tree.setIndentation(16)
        hh = tree.header()
        hh.setStretchLastSection(False)
        hh.setFixedHeight(36)
        for i, (_h, w, a) in enumerate(self.PORT_COLS):
            tree.setColumnWidth(i, w)
            hh.setSectionResizeMode(i, QHeaderView.Stretch if i == 1 else QHeaderView.Interactive)
            tree.headerItem().setTextAlignment(
                i, (Qt.AlignRight if a == "r" else Qt.AlignHCenter if a == "c" else Qt.AlignLeft)
                | Qt.AlignVCenter)
        tree.setStyleSheet("QTreeWidget::item { min-height: 32px; }")
        tree.setContextMenuPolicy(Qt.CustomContextMenu)
        tree.customContextMenuRequested.connect(self._port_menu)
        tree.itemDoubleClicked.connect(self._port_dbl)
        tree.itemExpanded.connect(lambda it: self._port_open.__setitem__(it.data(0, Qt.UserRole), True))
        tree.itemCollapsed.connect(lambda it: self._port_open.__setitem__(it.data(0, Qt.UserRole), False))
        QShortcut(QKeySequence(Qt.Key_Delete), tree, activated=self._port_del_selected)
        self.p_tree = tree
        lay.addWidget(table_panel(tree), 1)

        self._pfill_dbt = self._debouncer(600, self._port_autofill_now)
        self._pcost_dbt = self._debouncer(800, self._port_autofill_now)
        self.p_kind.currentTextChanged.connect(lambda _t: self._on_port_kind())
        self.p_code.activated.connect(lambda _i: self._port_autofill())
        self.p_code.lineEdit().textEdited.connect(lambda _t: self._port_autofill(delay=True))
        self.p_cost.textEdited.connect(lambda _t: self._on_pcost_typed())
        self._upd_port_table()

    @staticmethod
    def _pkey(it):
        return f"{it['kind']}:{it['code']}"

    def _port_name(self, it):
        k, c = it["kind"], it["code"]
        if k == "fx":
            return f"{c} · {META.get(c, {}).get('name', '')}"
        if k == "gold":
            return f"{GOLD_SHORT.get(c, c)} Altın"
        if k == "crypto":
            nm = CRYPTO_NAMES.get(c, "")
            return f"{c}" + (f" · {nm}" if nm else "")
        return f"{c} (hisse)"

    def _on_port_kind(self):
        kind = PORT_KINDS[self.p_kind.currentText()]
        self._set_combo_values(self.p_code, self._chart_values(kind),
                               {"fx": "USD", "gold": "Çeyrek", "borsa": "",
                                "crypto": "BTC"}[kind])
        self._port_autofill()

    def _stock_price_try(self, code, rates=None):
        """Hisse fiyatı (₺): önce seçili, sonra diğer borsa kaynaklarında aranır."""
        sel = self._src_by_label(self.b_src.currentText())
        order = ([sel] if sel else []) + [s for s in self._srcs("borsa") if s is not sel]
        if not order:
            raise ValueError("Borsa kaynağı eklenmedi (Kaynaklar sayfası)")
        for s in order:
            try:
                r = next((x for x in self._get_src(s) if x["code"] == code), None)
            except Exception:
                continue
            if r:
                if s.curr == "TRY":
                    return r["last"]
                rates = rates or self._get_try_rates()
                if s.curr in rates:
                    return r["last"] * rates[s.curr]
        raise ValueError(f"{code} borsa kaynaklarında bulunamadı")

    def _buy_price_try(self, kind, code):
        """1 birimin bugün SATIN ALMA (satış) fiyatı, ₺ cinsinden."""
        if kind == "fx":
            pairs, *_ = self._fx_pairs(self.fx_src.currentText())
            if code not in pairs:
                raise ValueError(f"{code} kaynakta yok")
            return pairs[code][1]
        if kind == "gold":
            src = self._src_by_label(self.g_src.currentText())
            if src is None:
                raise ValueError("Altın kaynağı eklenmedi")
            return self._gold_unit_prices(self._get_src(src))[code][1]
        if kind == "crypto":
            r = next((x for x in self._get_crypto()[0] if x["code"] == code), None)
            if not r:
                raise ValueError(f"{code} BtcTurk'te TL ile işlem görmüyor")
            return r["ask"]
        return self._stock_price_try(code)

    @staticmethod
    def _port_code(kind, raw):
        """Formdaki varlık metnini kayıt koduna çevirir; geçersizse None."""
        raw = (raw or "").strip()
        if kind == "gold":
            code = GOLD_BY_SHORT.get(raw.capitalize(), GOLD_BY_SHORT.get(raw, raw.lower()))
            return code if code in GOLD_GRAM else None
        code = raw.upper()
        if kind == "fx":
            return code if code in CODES[1:] else None
        if kind == "crypto":
            return code if re.fullmatch(r"[A-Z0-9]{1,12}", code or "") else None
        return code if re.fullmatch(r"[A-Z0-9.\-^=]{1,15}", code or "") else None

    # ── Birim maliyeti otomatik doldurma ──
    def _on_pcost_typed(self):
        # Kutuyu elle değiştirdiyse dokunma; tamamen sildiyse yeniden doldur.
        if self.p_cost.text().strip():
            self._pcost_manual = True
            self._pfill_dbt.stop()
            self._pcost_dbt.stop()
            self._req["pfill"] = self._req.get("pfill", 0) + 1
            self.p_cost_lbl.setText("Yazdığınız alış fiyatı kullanılacak")
        else:
            self._pcost_manual = False
            self._pcost_dbt.start()

    def _port_autofill(self, delay=False):
        self._pcost_manual = False
        if delay:
            self._pfill_dbt.start()
        else:
            self._pfill_dbt.stop()
            QTimer.singleShot(50, self._port_autofill_now)

    def _port_autofill_now(self):
        kind = PORT_KINDS[self.p_kind.currentText()]
        code = self._port_code(kind, self.p_code.currentText())
        self._req["pfill"] = self._req.get("pfill", 0) + 1
        rid = self._req["pfill"]
        self.p_cost.setText("")
        if not code:
            self.p_cost_lbl.setText("")
            return
        self.p_cost_lbl.setText("Güncel fiyat alınıyor…")

        def work():
            try:
                px = self._buy_price_try(kind, code)
                self._ui(lambda: self._got_autofill(rid, px, ""))
            except Exception as e:
                err = str(e)
                self._ui(lambda: self._got_autofill(rid, None, err))

        self._bg(work)

    def _got_autofill(self, rid, px, err):
        if rid != self._req.get("pfill") or self._pcost_manual:
            return
        if px is None:
            self.p_cost_lbl.setText("⚠ Güncel fiyat alınamadı — alış fiyatını kendiniz yazın")
            return
        self.p_cost.setText(_fmt(px, 4 if px < 10 else 2))
        self.p_cost_lbl.setText("Bugünkü satış fiyatı yazıldı · aldığınız fiyatı yazabilirsiniz")

    def _warn(self, text):
        QMessageBox.warning(self, "Portföy", text)

    def _port_add(self):
        kind = PORT_KINDS[self.p_kind.currentText()]
        code = self._port_code(kind, self.p_code.currentText())
        if code is None:
            self._warn({"gold": "Geçerli bir altın türü seçin.",
                        "fx": "Listeden bir para birimi seçin.",
                        "crypto": "Coin kodunu yazın (örn. BTC, ETH)."}.get(
                kind, "Hisse kodunu yazın (örn. THYAO, AAPL)."))
            return
        qty = _parse_amount(self.p_qty.text())
        if qty is None:
            self._warn("Miktarı girin (örn. 2 veya 0,5).")
            return
        cost_txt = self.p_cost.text().strip()
        cost = _parse_amount(cost_txt) if cost_txt else None
        if cost_txt and cost is None:
            self._warn("Alış fiyatı geçerli bir sayı olmalı.")
            return
        bdate = _parse_date(self.p_date.text())
        if bdate is None:
            self._warn("Alış tarihini GG.AA.YYYY biçiminde yazın (örn. 15.11.2026).")
            return
        it = {"id": uuid.uuid4().hex[:10], "kind": kind, "code": code, "qty": qty,
              "cost": cost, "date": bdate.isoformat(), "added": dt.date.today().isoformat()}
        self._port.append(it)
        _save_json(PORT_FILE, self._port)
        self.p_qty.setText("")
        if not self.p_date.text().strip():
            self.p_date.setText(dt.date.today().strftime("%d.%m.%Y"))
        self._upd_port_table()
        self._refresh_port(force=True)
        self._port_autofill()        # aynı varlıktan bir daha eklemek için tazele

    def _port_selected(self):
        it = self.p_tree.currentItem()
        return it.data(0, Qt.UserRole) if it else None

    def _port_del_selected(self, sel=None):
        sel = sel or self._port_selected()
        if not sel:
            return
        ask = lambda t: QMessageBox.question(self, "Portföy", t) == QMessageBox.Yes  # noqa
        if sel.startswith("g:"):
            _g, kind, code = sel.split(":", 2)
            lots = [x for x in self._port if x["kind"] == kind and x["code"] == code]
            if lots and ask(f"{self._port_name(lots[0])} — {len(lots)} alımın hepsi silinsin mi?"):
                ids = {x["id"] for x in lots}
                self._port = [x for x in self._port if x["id"] not in ids]
                _save_json(PORT_FILE, self._port)
                self._upd_port_table()
            return
        it = next((x for x in self._port if x["id"] == sel), None)
        if it and ask(f"{self._port_name(it)} — {_fmt_date(it)} tarihli alım silinsin mi?"):
            self._port = [x for x in self._port if x["id"] != sel]
            _save_json(PORT_FILE, self._port)
            self._upd_port_table()

    def _port_dbl(self, item, _col):
        iid = item.data(0, Qt.UserRole)
        if iid and not iid.startswith("g:"):
            self._port_edit(iid)

    def _port_edit(self, lot_id):
        """Bir alımın miktarını, alış fiyatını ve tarihini düzenle."""
        it = next((x for x in self._port if x["id"] == lot_id), None)
        if not it:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Alımı düzenle")
        dlg.setMinimumWidth(380)
        v = QVBoxLayout(dlg)
        v.setContentsMargins(22, 18, 22, 16)
        v.setSpacing(12)
        v.addWidget(label(self._port_name(it), "chartTitle"))
        form = QFormLayout()
        form.setSpacing(10)
        cost = it.get("cost")
        qe = line(None, "", _qty(float(it.get("qty") or 0)))
        ce = line(None, "", _fmt(cost, 4 if cost < 10 else 2) if cost else "")
        de = line(None, "GG.AA.YYYY", _fmt_date(it))
        form.addRow(label("Miktar", "fieldLbl"), qe)
        form.addRow(label("Alış fiyatı ₺ (birim)", "fieldLbl"), ce)
        form.addRow(label("Alış tarihi", "fieldLbl"), de)
        v.addLayout(form)
        msg = label("", "hint")
        msg.setStyleSheet(f"color: {T['down']};")
        v.addWidget(msg)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Save).setText("Kaydet")
        bb.button(QDialogButtonBox.Save).setObjectName("primary")
        bb.button(QDialogButtonBox.Cancel).setText("İptal")
        v.addWidget(bb)

        def save():
            q = _parse_amount(qe.text())
            ctext = ce.text().strip()
            c = _parse_amount(ctext) if ctext else None
            d = _parse_date(de.text())
            if q is None:
                msg.setText("Miktar geçerli bir sayı olmalı")
                return
            if ctext and c is None:
                msg.setText("Alış fiyatı geçerli bir sayı olmalı")
                return
            if d is None:
                msg.setText("Tarih GG.AA.YYYY biçiminde olmalı")
                return
            it.update({"qty": q, "cost": c, "date": d.isoformat()})
            _save_json(PORT_FILE, self._port)
            dlg.accept()
            self._upd_port_table()
            if c is None:
                self._refresh_port(force=True)

        bb.accepted.connect(save)
        bb.rejected.connect(dlg.reject)
        ce.setFocus()
        self._port_edit_win = dlg
        dlg.open()

    def _refresh_port(self, force=False):
        items = list(self._port)
        self._port_last = time.time()
        self._schedule("port", self._auto_on and PORT_AUTO_MS, self._auto_port)
        if not items:
            self._upd_port_table()
            return
        self._req["port"] += 1
        rid = self._req["port"]
        gsrc = self._src_by_label(self.g_src.currentText())

        def work():
            px, errs = {}, []
            kinds = {it["kind"] for it in items}
            rates = gold = None
            if kinds & {"fx", "borsa"}:
                try:
                    rates = self._get_try_rates()
                except Exception as e:
                    errs.append(f"kur: {_friendly_err(e)}")
            if "gold" in kinds:
                if gsrc is None:
                    errs.append("altın kaynağı eklenmedi")
                else:
                    try:
                        gold = self._gold_unit_prices(self._get_src(gsrc))
                    except Exception as e:
                        errs.append(f"altın: {_friendly_err(e)}")
            crypto = {}
            if "crypto" in kinds:
                try:
                    crypto = {r["code"]: r["bid"] for r in self._get_crypto()[0]}
                except Exception as e:
                    errs.append(f"kripto: {_friendly_err(e)}")
            for it in items:
                k, c, key = it["kind"], it["code"], self._pkey(it)
                if key in px:
                    continue
                if k == "fx" and rates and c in rates:
                    px[key] = rates[c]
                elif k == "gold" and gold and c in gold:
                    px[key] = gold[c][0]
                elif k == "crypto" and c in crypto:
                    px[key] = crypto[c]
                elif k == "borsa":
                    try:
                        px[key] = self._stock_price_try(c, rates)
                    except Exception as e:
                        errs.append(str(e))
            err = "; ".join(dict.fromkeys(errs[:3]))
            self._ui(lambda: self._got_port(rid, px, err))

        self._bg(work)

    def _auto_port(self):
        if self._page == "port" and not self.isMinimized():
            self._refresh_port(force=True)
        else:
            self._schedule("port", self._auto_on and PORT_AUTO_MS, self._auto_port)

    def _got_port(self, rid, px, err):
        if rid != self._req["port"]:
            return
        self._port_px.update(px)
        self._port_err = err
        self._port_ts = time.strftime("%H:%M")
        changed = False
        for it in self._port:   # maliyeti boş bırakılan kayıt: ilk fiyatı maliyet say
            if it.get("cost") is None and self._pkey(it) in px:
                it["cost"] = px[self._pkey(it)]
                changed = True
        if changed:
            _save_json(PORT_FILE, self._port)
        self._upd_port_table()

    def _port_item(self, parent, iid, values, kind="row", pl=None):
        it = QTreeWidgetItem(values)
        it.setData(0, Qt.UserRole, iid)
        for i, (_h, _w, a) in enumerate(self.PORT_COLS):
            it.setTextAlignment(i, (Qt.AlignRight if a == "r" else Qt.AlignHCenter if a == "c"
                                    else Qt.AlignLeft) | Qt.AlignVCenter)
        if kind == "grp":
            f = it.font(0)
            f.setBold(True)
            for i in range(len(values)):
                it.setFont(i, f)
        elif kind == "lot":
            for i in range(len(values)):
                it.setForeground(i, QC("mid"))
        if pl:
            for i in (7, 8):
                it.setForeground(i, QC("up" if pl > 0 else "down"))
        (parent.addChild(it) if isinstance(parent, QTreeWidgetItem)
         else self.p_tree.addTopLevelItem(it))
        return it

    def _upd_port_table(self):
        """Aynı varlığın alımları tek bir TOPLAM satırının altında listelenir:
        toplam miktar, ortalama alış fiyatı, toplam değer ve kâr/zarar."""
        sel = self._port_selected()
        tree = self.p_tree
        tree.setUpdatesEnabled(False)
        tree.clear()
        tv = tc = 0.0
        priced = 0
        groups = {}
        for it in self._port:
            groups.setdefault((it["kind"], it["code"]), []).append(it)

        def calc(lots, price):
            qty = sum(float(x.get("qty") or 0) for x in lots)
            with_cost = [x for x in lots if x.get("cost")]
            cq = sum(float(x["qty"]) for x in with_cost)
            cst = sum(float(x["qty"]) * x["cost"] for x in with_cost) if with_cost else None
            avg = cst / cq if cq else None
            if price is None:
                return qty, avg, None, None, None, cst
            val = qty * price
            pl = (cq * price - cst) if cst is not None else None   # yalnız fiyatı bilinenler
            plp = pl / cst * 100 if cst else None
            return qty, avg, val, pl, plp, cst

        def money(v):
            return _fmt(v, 2) if v is not None else "…"

        target = None
        for (kind, code), lots in groups.items():
            lots.sort(key=lambda x: x.get("date") or x.get("added") or "")
            price = self._port_px.get(f"{kind}:{code}")
            qty, avg, val, pl, plp, cst = calc(lots, price)
            if val is not None:
                tv += val
                if cst is not None:
                    tc += cst
                priced += len(lots)
            name = self._port_name(lots[0])
            pl_s = _signed_tr(pl) if val is not None else "…"
            plp_s = (_pct(plp) if plp is not None else "—") if val is not None else "…"
            if len(lots) == 1:
                it = lots[0]
                item = self._port_item(tree, it["id"], [
                    KIND_NAMES[kind], name, _fmt_date(it), _qty(qty),
                    _fmt(it["cost"], 2) if it.get("cost") else "—",
                    money(price), money(val), pl_s, plp_s], pl=pl)
                if it["id"] == sel:
                    target = item
                continue
            gid = f"g:{kind}:{code}"
            g = self._port_item(tree, gid, [
                KIND_NAMES[kind], f"{name}  ·  {len(lots)} alım", "Toplam", _qty(qty),
                f"ort. {_fmt(avg, 2)}" if avg else "—", money(price), money(val),
                pl_s, plp_s], "grp", pl)
            if gid == sel:
                target = g
            for it in lots:
                lq, _la, lval, lpl, lplp, _c = calc([it], price)
                li = self._port_item(g, it["id"], [
                    "", "alım", _fmt_date(it), _qty(lq),
                    _fmt(it["cost"], 2) if it.get("cost") else "—", money(price),
                    money(lval), _signed_tr(lpl) if lval is not None else "…",
                    (_pct(lplp) if lplp is not None else "—") if lval is not None else "…"],
                    "lot", lpl)
                if it["id"] == sel:
                    target = li
            g.setExpanded(self._port_open.get(gid, True))
        if target:
            tree.setCurrentItem(target)
        tree.setUpdatesEnabled(True)

        n = len(self._port)
        self._port_tot = (tv, tc, priced, n)
        if self._page == "home":
            self._upd_home_card("port")
        S = self._sum
        if not n:
            for key in S:
                S[key]["val"].setText("—")
                S[key]["val"].setStyleSheet("")
                S[key]["src"].setText("Portföy boş")
        else:
            pl = tv - tc
            nv = len({(x["kind"], x["code"]) for x in self._port})
            S["value"]["val"].setText(f"{_fmt(tv, 2)} ₺")
            S["value"]["src"].setText(f"{nv} varlık · {n} alım · {priced}/{n} fiyatlandı")
            S["cost"]["val"].setText(f"{_fmt(tc, 2)} ₺")
            S["cost"]["src"].setText("girilen alış fiyatlarıyla")
            S["pl"]["val"].setText(f"{_signed_tr(pl)} ₺")
            S["pl"]["val"].setStyleSheet(f"color: {T['up' if pl >= 0 else 'down']};")
            S["pl"]["src"].setText(f"{_pct(pl / tc * 100)} toplam getiri" if tc else " ")
        self._upd_stat()

    def _port_menu(self, pos):
        item = self.p_tree.itemAt(pos)
        if not item:
            return
        self.p_tree.setCurrentItem(item)
        code = item.data(0, Qt.UserRole)
        gpos = self.p_tree.viewport().mapToGlobal(pos)
        m = QMenu(self)
        if code.startswith("g:"):
            _g, gk, gc = code.split(":", 2)
            m.addAction(icon("plus"), "Bu varlıktan yeni alım ekle",
                        lambda: self._prefill_port(gk, gc))
            m.addAction(icon("chart"), "Grafikte göster", lambda: self.open_chart(gk, gc))
            m.addSeparator()
            m.addAction(icon("trash", "down"), "Tüm alımları sil",
                        lambda: self._port_del_selected(code))
        else:
            it = next((x for x in self._port if x["id"] == code), None)
            if not it:
                return
            pk, pc = it["kind"], it["code"]
            m.addAction(icon("edit"), "Düzenle (miktar, alış fiyatı, tarih)…",
                        lambda: self._port_edit(it["id"]))
            m.addAction(icon("plus"), "Bu varlıktan yeni alım ekle",
                        lambda: self._prefill_port(pk, pc))
            m.addAction(icon("chart"), "Grafikte göster", lambda: self.open_chart(pk, pc))
            m.addSeparator()
            m.addAction(icon("trash", "down"), "Bu alımı sil", lambda: self._port_del_selected(code))
        m.exec(gpos)

    def _prefill_port(self, kind, code):
        self.p_kind.blockSignals(True)
        self.p_kind.setCurrentText(KIND_NAMES[kind])
        self.p_kind.blockSignals(False)
        self._set_combo_values(self.p_code, self._chart_values(kind),
                               GOLD_SHORT.get(code, code) if kind == "gold" else code)
        self._show("port")
        self._port_autofill()
        self.p_qty.setFocus()


    # ═════════════════════════════════════════════════════════════════════════
    # Faiz (mevduat getirisi hesaplayıcı)
    # ═════════════════════════════════════════════════════════════════════════
    def _build_faiz(self, pg, lay):
        form = panel()
        fv = QVBoxLayout(form)
        fv.setContentsMargins(16, 12, 16, 12)
        fv.setSpacing(8)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(4)
        for i, t in enumerate(("Anapara (₺)", "Yıllık faiz oranı (%)", "Vade (gün)",
                               "Stopaj (%)")):
            grid.addWidget(label(t, "formLbl"), 0, i)
            grid.setColumnStretch(i, 1)
        st = self._settings.get("faiz_calc") or {}
        self.f_amt = line(None, "örn. 100.000", st.get("amt", "100.000"), name="bigInput")
        self.f_rate = line(None, "örn. 42,5", st.get("rate", ""), name="bigInput")
        self.f_days = combo([str(d) for d in FAIZ_TERMS], editable=True)
        self.f_days.setObjectName("bigInput")
        self.f_days.setCurrentText(str(st.get("days", 32)))
        self.f_stop = line(None, "otomatik", st.get("stop", ""), name="bigInput")
        self.f_stop.setToolTip("Boş bırakılırsa vadeye göre güncel TL mevduat stopajı kullanılır")
        for i, w in enumerate((self.f_amt, self.f_rate, self.f_days, self.f_stop)):
            grid.addWidget(w, 1, i)
        fv.addLayout(grid)
        fv.addWidget(label("Faiz oranını bankanızdan ya da bankanın sitesinden öğrenip yazın. "
                           "Stopaj kutusu boşsa vadeye göre TL mevduat stopajı "
                           "(6 aya kadar %17,5 · 1 yıla kadar %15 · daha uzun %10) uygulanır; "
                           "oranlar değişirse kutuya elle yazabilirsiniz.", "note", wrap=True))
        lay.addWidget(form)

        sums = QGridLayout()
        sums.setSpacing(14)
        self._fsum = {}
        for i, (key, title) in enumerate([("gross", "Brüt faiz"), ("tax", "Stopaj kesintisi"),
                                          ("net", "Net kazanç"), ("total", "Vade sonu tutar")]):
            card, lbls = self._stat_card(title, " ", compact=True)
            lbls["chg"].hide()
            lbls["sub"].hide()
            lbls["val"].setStyleSheet("font-size: 18px;")
            sums.addWidget(card, 0, i)
            sums.setColumnStretch(i, 1)
            self._fsum[key] = lbls
        lay.addLayout(sums)

        lay.addWidget(label("Aynı oranla farklı vadeler", "formLbl"))
        self.f_table = Table([("Vade", 110, "l", False), ("Stopaj", 90, "r", False),
                              ("Brüt faiz", 150, "r", True), ("Net kazanç", 150, "r", True),
                              ("Vade sonu", 160, "r", True),
                              ("Yıllık net getiri", 140, "r", False)], sortable=False)
        lay.addWidget(table_panel(self.f_table), 1)

        for w in (self.f_amt, self.f_rate, self.f_stop):
            w.textEdited.connect(lambda _t: self._upd_faiz_calc())
        self.f_days.currentTextChanged.connect(lambda _t: self._upd_faiz_calc())
        self._upd_faiz_calc()

    def _upd_faiz_calc(self):
        if not hasattr(self, "_fsum"):
            return
        amt = _parse_amount(self.f_amt.text())
        rate = _parse_amount(self.f_rate.text())
        raw = re.sub(r"\D", "", self.f_days.currentText())
        days = int(raw) if raw else 0
        stop_txt = self.f_stop.text().strip()
        stop = _num_tr(stop_txt) if stop_txt else None
        if stop_txt in ("0", "0,0", "0.0"):
            stop = 0.0
        self._settings["faiz_calc"] = {"amt": self.f_amt.text(), "rate": self.f_rate.text(),
                                       "days": days or 32, "stop": stop_txt}

        def put(key, val, sub, color=None):
            L = self._fsum[key]
            L["val"].setText(val)
            L["val"].setStyleSheet(f"font-size: 18px; color: {T[color or 'txt']};")
            L["src"].setText(sub)

        if not amt or not rate or not (1 <= days <= 3650):
            for k in self._fsum:
                put(k, "—", "anapara, oran ve vade girin" if k == "gross" else " ")
            self.f_table.set_rows([])
            return
        c = _deposit_calc(amt, rate, days, stop)
        put("gross", f"{_fmt(c['gross'], 2)} ₺", f"%{_fmt(rate, 2)} · {days} gün")
        put("tax", f"{_fmt(c['tax'], 2)} ₺", f"stopaj %{_fmt(c['stopaj'], 1)}"
            + ("" if stop is not None else " (otomatik)"), "down")
        put("net", f"{_fmt(c['net'], 2)} ₺", f"aylık ortalama {_fmt(c['net'] / days * 30, 2)} ₺",
            "up")
        put("total", f"{_fmt(c['total'], 2)} ₺", f"{_fmt(amt, 0)} ₺ anapara")
        rows = []
        for d in sorted(set(FAIZ_TERMS + [days])):
            x = _deposit_calc(amt, rate, d, stop)
            rows.append({"id": str(d), "cells": [
                f"{d} gün", f"%{_fmt(x['stopaj'], 1)}", f"{_fmt(x['gross'], 2)} ₺",
                f"{_fmt(x['net'], 2)} ₺", f"{_fmt(x['total'], 2)} ₺",
                f"%{_fmt(x['net'] / amt * 36500 / d, 2)}"],
                "bold": d == days, "bg": "primary_lt" if d == days else None,
                "fg": {3: "up"}})
        self.f_table.set_rows(rows)

    # ═════════════════════════════════════════════════════════════════════════
    # Kaynaklar: doğrulama + kullanıcı kaynaklarını yönetme
    # ═════════════════════════════════════════════════════════════════════════
    def _build_src(self, pg, lay):
        bar, row = toolbar()
        self.v_btn = button("Şimdi kontrol et", "primary", "src")
        self.v_btn.clicked.connect(lambda: self._run_verify(manual=True))
        row.addWidget(self.v_btn)
        row.addSpacing(8)
        self.v_sum = label("Henüz kontrol edilmedi", "formLbl")
        self.v_sum.setStyleSheet("font-size: 13px;")
        row.addWidget(self.v_sum)
        row.addStretch(1)
        row.addWidget(label("Açılışta ve 30 dakikada bir otomatik", "note"))
        lay.addWidget(bar)
        self.v_table = Table([("Kaynak", 190, "l", False), ("Durum", 120, "l", False),
                              ("Güncelleme zamanı", 150, "l", False),
                              ("Okunan değer", 220, "l", True), ("Açıklama", 330, "l", True),
                              ("Süre", 70, "r", False)], sortable=False)
        self.v_card = table_panel(self.v_table)
        lay.addWidget(self.v_card, 3)

        bar2, row2 = toolbar()
        row2.addWidget(label("Eklediğim kaynaklar", "formLbl"))
        row2.addStretch(1)
        add = button("Linkten kaynak ekle", "primary", "plus")
        add.clicked.connect(lambda: self._add_link_dialog())
        row2.addWidget(add)
        op = button("Eklenti klasörünü aç", None, "port")
        op.setToolTip(PLUGIN_DIRS[0])
        op.clicked.connect(self._open_plugin_dir)
        row2.addWidget(op)
        rl = button("Yeniden yükle", None, "refresh")
        rl.setToolTip("Eklenti klasöründeki değişiklikleri uygula")
        rl.clicked.connect(lambda: self._reload_sources())
        row2.addWidget(rl)
        lay.addWidget(bar2)
        self.u_table = Table([("Ad", 210, "l", False), ("Tür", 80, "l", False),
                              ("Biçim", 80, "l", False), ("Adres / dosya", 420, "l", True)],
                             sortable=False)
        self.u_table.on_menu = self._usrc_menu
        self.u_table.on_activate = lambda iid: self._usrc_menu(iid, None)
        lay.addWidget(table_panel(self.u_table), 2)
        lay.addWidget(label("Yerleşik kaynaklar resmi/açık API'lerdir. Kendi eklediğiniz "
                            "kaynaklarda, verisini kullandığınız sitenin kullanım koşullarına "
                            "uymak sizin sorumluluğunuzdadır. Sağ tıkla silebilir ya da "
                            "klasörde gösterebilirsiniz.", "note", wrap=True))
        self._render_user_sources()
        self._render_verify()

    def _verify_list(self):
        out = list(VERIFY_BUILTIN)
        for s in self._usrc:
            out.append((s.name, f"{KIND_LABEL[s.kind]} · {'eklenti' if s.origin == 'plugin' else 'link'}",
                        (lambda now, s=s: self._check_user(s))))
        return out

    def _check_user(self, s):
        data = s.fetch()
        if s.kind == "borsa":
            sample = f"{len(data)} hisse · {data[0]['code']} {_fmt(data[0]['last'], 2)}"
            return OK, "—", f"{len(data)} hisse okundu", {}, sample
        keys = [k for k in data if k != "TRY"]
        first = keys[0]
        name = GOLD_SHORT.get(first, first)
        vals = {"usd": sum(data["USD"]) / 2} if "USD" in data else {}
        sample = f"{len(keys)} kalem · {name} {_fmt(data[first][1], 2)} ₺"
        return OK, "—", f"{len(keys)} fiyat okundu (site zaman bilgisi vermiyor)", vals, sample

    def _run_verify(self, manual=False):
        if self._verifying:
            return
        self._verifying = True
        self._vres = {}
        self._vlist = self._verify_list()
        self.v_btn.setEnabled(False)
        self.v_btn.setText("Kontrol ediliyor…")
        self.v_sum.setText("Kaynaklar kontrol ediliyor…")
        self.v_sum.setStyleSheet("font-size: 13px;")
        self._req["verify"] = self._req.get("verify", 0) + 1
        rid = self._req["verify"]
        self._vleft = len(self._vlist)
        self._render_verify()

        def one(name, fn):
            t0 = time.time()
            try:
                st, when, msg, vals, sample = fn(dt.datetime.now())
                res = {"st": st, "when": when, "msg": msg, "vals": vals, "sample": sample}
            except Exception as e:
                _write_log(f"Kaynak kontrolü — {name}: {type(e).__name__}: {e}")
                res = {"st": FAIL, "when": "—", "msg": _friendly_err(e),
                       "vals": {}, "sample": ""}
            res["sec"] = time.time() - t0
            self._ui(lambda: self._got_verify(rid, name, res))

        for name, _use, fn in self._vlist:
            threading.Thread(target=one, args=(name, fn), daemon=True).start()
        QTimer.singleShot(VERIFY_TIMEOUT_S * 1000, lambda: self._verify_timeout(rid))
        self._schedule("src", VERIFY_AUTO_MS, self._run_verify)

    def _verify_timeout(self, rid):
        if rid != self._req.get("verify"):
            return
        for name, _use, _fn in self._vlist:
            if name not in self._vres:
                self._got_verify(rid, name, {
                    "st": FAIL, "when": "—", "vals": {}, "sample": "",
                    "msg": f"{VERIFY_TIMEOUT_S} sn içinde yanıt gelmedi; yanıt sonradan "
                           f"gelirse satır güncellenir",
                    "sec": float(VERIFY_TIMEOUT_S), "timeout": True})

    def _got_verify(self, rid, name, res):
        if rid != self._req.get("verify"):
            return
        prev = self._vres.get(name)
        if prev is not None and not prev.get("timeout"):
            return
        self._vres[name] = res
        if prev is not None:
            self._render_verify()
            return
        self._vleft -= 1
        if self._vleft <= 0:
            self._verifying = False
            self._vts = time.strftime("%H:%M")
            self.v_btn.setEnabled(True)
            self.v_btn.setText("Şimdi kontrol et")
        self._render_verify()

    def _render_verify(self):
        vlist = getattr(self, "_vlist", None) or self._verify_list()
        cross = _cross_check(self._vres) if self._vleft <= 0 else {}
        text = {OK: "●  Doğrulandı", WARN: "●  Uyarı", FAIL: "●  Başarısız"}
        color = {OK: "up", WARN: "warn", FAIL: "down"}
        n_ok = n_warn = n_fail = 0
        rows = []
        for name, use, _fn in vlist:
            r = self._vres.get(name)
            if not r:
                rows.append({"id": name, "cells": [name, "bekleniyor…" if self._verifying
                                                   else "—", "", "", use, ""],
                             "fg": {1: "lo"}, "bold_cols": (0,)})
                continue
            st, msg = r["st"], r["msg"]
            if name in cross:
                msg = "; ".join(cross[name]) + "  ·  " + msg
                if st == OK:
                    st = WARN
            n_ok += st == OK
            n_warn += st == WARN
            n_fail += st == FAIL
            rows.append({"id": name, "cells": [name, text[st], r["when"], r["sample"],
                                               f"{use} · {msg}", f"{r['sec']:.1f} sn"],
                         "fg": {1: color[st]}, "bold_cols": (0, 1),
                         "bg": {WARN: "warn_lt", FAIL: "fail_lt"}.get(st)})
        self.v_table.set_rows(rows)
        total = len(vlist)
        if self._vleft > 0:
            prog = f"Kontrol ediliyor… {total - self._vleft}/{total}"
            self.v_sum.setText(prog)
            self._vbadge.setText(prog)
            return
        if not self._vres:
            return
        col = "up" if n_fail == 0 and n_warn == 0 else ("down" if n_fail else "warn")
        txt = f"{n_ok}/{total} kaynak doğrulandı"
        if n_warn:
            txt += f"  ·  {n_warn} uyarı"
        if n_fail:
            txt += f"  ·  {n_fail} başarısız"
        self.v_sum.setText(f"{txt}  ·  {self._vts}")
        self.v_sum.setStyleSheet(f"font-size: 13px; color: {T[col]};")
        self._vbadge.setText(f"{n_ok}/{total} kaynak doğrulandı"
                             + (f" · {n_fail} sorunlu" if n_fail else ""))
        self._upd_stat()

    # ── Kullanıcı kaynakları listesi ──
    def _render_user_sources(self):
        if not hasattr(self, "u_table"):
            return
        rows = []
        for s in self._usrc:
            rows.append({"id": s.id, "cells": [s.name, KIND_LABEL[s.kind],
                                               "Eklenti" if s.origin == "plugin" else "Link",
                                               s.info], "bold_cols": (0,)})
        for fn, path, err in self._plugin_errs:
            rows.append({"id": f"err:{path}", "cells": [fn, "—", "Eklenti",
                                                        f"⚠ yüklenemedi: {err}"],
                         "fg_all": "down", "bg": "fail_lt"})
        if not rows:
            rows.append({"id": "none", "cells": ["Henüz kaynak eklenmedi", "", "",
                                                 "“Linkten kaynak ekle” ile başlayın"],
                         "fg_all": "lo"})
        self.u_table.set_rows(rows)

    def _usrc_menu(self, iid, gpos):
        if not iid or iid == "none":
            return
        src = next((s for s in self._usrc if s.id == iid), None)
        path = iid[4:] if iid.startswith("err:") else (src.info if src and
                                                        src.origin == "plugin" else None)
        m = QMenu(self)
        if src and src.origin == "link":
            m.addAction(icon("trash", "down"), "Bu kaynağı sil", lambda: self._del_link(src))
        if path:
            m.addAction(icon("port"), "Klasörde göster",
                        lambda: self._open_path(os.path.dirname(path)))
            m.addAction(icon("x"), "Eklentiyi kapat (adını .kapali yapar)",
                        lambda: self._disable_plugin(path))
        if m.isEmpty():
            return
        m.exec(gpos or self.cursor().pos())

    def _del_link(self, src):
        if QMessageBox.question(self, "Kaynaklar", f"“{src.name}” silinsin mi?") \
                != QMessageBox.Yes:
            return
        lid = src.id.split(":", 1)[1]
        links = [c for c in _load_json(LINKS_FILE, []) if isinstance(c, dict)
                 and c.get("id") != lid]
        _save_json(LINKS_FILE, links)
        self._reload_sources()

    def _disable_plugin(self, path):
        if QMessageBox.question(self, "Kaynaklar", f"{os.path.basename(path)} kapatılsın mı?\n"
                                "Dosya silinmez, adı “.kapali” ile biter.") != QMessageBox.Yes:
            return
        try:
            os.replace(path, path + ".kapali")
        except Exception as e:
            QMessageBox.warning(self, "Kaynaklar", f"Dosyanın adı değiştirilemedi:\n{e}")
            return
        self._reload_sources()

    @staticmethod
    def _open_path(path):
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def _open_plugin_dir(self):
        self._open_path(_ensure_plugin_dir())

    # ── Linkten kaynak ekleme penceresi ──
    def _add_link_dialog(self, kind=None):
        dlg = QDialog(self)
        dlg.setWindowTitle("Linkten kaynak ekle")
        dlg.resize(900, 640)
        v = QVBoxLayout(dlg)
        v.setContentsMargins(20, 16, 20, 14)
        v.setSpacing(10)
        v.addWidget(label("Fiyatların tablo halinde göründüğü bir sayfanın linkini yapıştırın. "
                          "Uygulama sayfadaki tabloları bulur; hangi sütunun ad, alış ve satış "
                          "olduğunu bir kez seçersiniz.", "hint", wrap=True))
        r1 = hbox()
        url = line(None, "https://…")
        kcb = combo(list(KIND_LABEL.values()), 100)
        kcb.setCurrentText(KIND_LABEL.get(kind or "gold", "Altın"))
        go = button("Sayfayı oku", "primary", "search")
        r1.addWidget(label("Link", "fieldLbl"))
        r1.addWidget(url, 1)
        r1.addWidget(label("Tür", "fieldLbl"))
        r1.addWidget(kcb)
        r1.addWidget(go)
        v.addLayout(r1)
        status = label("", "hint", wrap=True)
        v.addWidget(status)

        r2 = hbox()
        tcb = combo([], 330)
        r2.addWidget(label("Tablo", "fieldLbl"))
        r2.addWidget(tcb)
        r2.addStretch(1)
        v.addLayout(r2)
        from PySide6.QtWidgets import QTableWidget, QTableWidgetItem
        prev = QTableWidget()
        prev.setEditTriggers(QAbstractItemView.NoEditTriggers)
        prev.verticalHeader().setDefaultSectionSize(28)
        prev.setAlternatingRowColors(True)
        v.addWidget(prev, 1)

        r3 = hbox()
        c_name, c_v1, c_v2 = combo([], 170), combo([], 170), combo([], 170)
        l_name, l_v1, l_v2 = label("", "fieldLbl"), label("", "fieldLbl"), label("", "fieldLbl")
        ccb = combo(["TRY", "USD", "EUR"], 80)
        l_cur = label("Para birimi", "fieldLbl")
        for w in (l_name, c_name, l_v1, c_v1, l_v2, c_v2, l_cur, ccb):
            r3.addWidget(w)
        r3.addStretch(1)
        v.addLayout(r3)
        r4 = hbox()
        nm = line(260, "Kaynağın adı (örn. Kuyumcum)")
        r4.addWidget(label("Ad", "fieldLbl"))
        r4.addWidget(nm)
        r4.addStretch(1)
        v.addLayout(r4)
        result = label("", "hint", wrap=True)
        v.addWidget(result)
        v.addWidget(label("Not: Fiyatları sonradan JavaScript ile yükleyen sayfalarda tablo "
                          "bulunamayabilir; bunlar için eklenti yazmak gerekir. Sitenin kullanım "
                          "koşullarına uymak sizin sorumluluğunuzdadır.", "note", wrap=True))
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        save = bb.button(QDialogButtonBox.Save)
        save.setText("Kaydet")
        save.setObjectName("primary")
        save.setEnabled(False)
        bb.button(QDialogButtonBox.Cancel).setText("İptal")
        v.addWidget(bb)
        S = {"tables": [], "data": None}

        def kind_now():
            return KIND_BY_LABEL[kcb.currentText()]

        def col_items(rows):
            head = rows[0]
            width = max(len(r) for r in rows)
            out = []
            for i in range(width):
                h = head[i] if i < len(head) and _num_tr(head[i]) is None and head[i] else ""
                out.append(f"{i + 1}. sütun" + (f" · {h[:22]}" if h else ""))
            return out

        def labels():
            b = kind_now() == "borsa"
            l_name.setText("Kod sütunu" if b else "Ad sütunu")
            l_v1.setText("Son fiyat" if b else "Alış")
            l_v2.setText("Değişim %" if b else "Satış")
            l_cur.setVisible(b)
            ccb.setVisible(b)

        def show_table():
            i = tcb.currentIndex()
            if i < 0 or i >= len(S["tables"]):
                return
            rows = S["tables"][i]
            width = max(len(r) for r in rows)
            prev.clear()
            prev.setColumnCount(width)
            prev.setRowCount(min(len(rows), 200))
            prev.setHorizontalHeaderLabels([f"{c + 1}" for c in range(width)])
            for ri, r in enumerate(rows[:200]):
                for ci, t in enumerate(r):
                    prev.setItem(ri, ci, QTableWidgetItem(t))
            prev.resizeColumnsToContents()
            items = col_items(rows)
            nums = _numeric_cols(rows)
            text_c = next((c for c in range(width) if c not in nums), 0)
            opt = ["— yok —"] + items
            for cb, guess in ((c_name, text_c), (c_v1, nums[0] if nums else 0),
                              (c_v2, nums[1] if len(nums) > 1 else None)):
                cb.blockSignals(True)
                cb.clear()
                cb.addItems(opt if cb is c_v2 else items)
                if cb is c_v2:
                    cb.setCurrentIndex(0 if guess is None else guess + 1)
                else:
                    cb.setCurrentIndex(guess)
                cb.blockSignals(False)
            evaluate()

        def cols():
            v2 = c_v2.currentIndex() - 1
            if kind_now() == "borsa":
                return {"name": c_name.currentIndex(), "buy": c_v1.currentIndex(),
                        "chg": v2 if v2 >= 0 else None}
            return {"name": c_name.currentIndex(), "buy": c_v1.currentIndex(),
                    "sell": v2 if v2 >= 0 else None}

        def evaluate():
            labels()
            i = tcb.currentIndex()
            if i < 0 or i >= len(S["tables"]):
                save.setEnabled(False)
                return
            k = kind_now()
            data = _extract(k, S["tables"][i], cols())
            S["data"] = data
            if not data:
                result.setText("⚠ Bu seçimle hiçbir fiyat eşleşmedi. Ad sütununda "
                               + ("hisse kodları" if k == "borsa" else
                                  "döviz adları (Dolar, Euro… ya da USD, EUR…)" if k == "fx"
                                  else "altın adları (Gram, Çeyrek, Yarım…)")
                               + " olan sütunu seçin.")
                result.setStyleSheet(f"color: {T['down']};")
                save.setEnabled(False)
                return
            if k == "borsa":
                txt = ", ".join(f"{r['code']} {_fmt(r['last'], 2)}" for r in data[:6])
                more = f" … (+{len(data) - 6})" if len(data) > 6 else ""
                result.setText(f"✓ {len(data)} hisse bulundu: {txt}{more}")
            else:
                nmf = (lambda x: GOLD_SHORT.get(x, x)) if k == "gold" else (lambda x: x)
                txt = " · ".join(f"{nmf(x)} {_fmt(b, 2)} / {_fmt(s, 2)}"
                                 for x, (b, s) in list(data.items())[:6])
                result.setText(f"✓ {len(data)} fiyat bulundu (alış / satış): {txt}")
            result.setStyleSheet(f"color: {T['up']};")
            save.setEnabled(True)

        def fetch():
            u = url.text().strip()
            if not re.match(r"https?://", u):
                status.setText("⚠ Link http:// ya da https:// ile başlamalı")
                return
            go.setEnabled(False)
            status.setText("Sayfa okunuyor…")

            def work():
                try:
                    tabs = _useful_tables(_fetch_page(u))
                    err = "" if tabs else ("Sayfada sayı içeren bir tablo bulunamadı (fiyatlar "
                                           "JavaScript ile yükleniyor olabilir)")
                except Exception as e:
                    tabs, err = [], _friendly_err(e)
                self._ui(lambda: done(tabs, err))

            self._bg(work)

        def done(tabs, err):
            if not dlg.isVisible():
                return
            go.setEnabled(True)
            S["tables"] = tabs
            tcb.blockSignals(True)
            tcb.clear()
            for i, t in enumerate(tabs):
                tcb.addItem(f"Tablo {i + 1}  ·  {len(t)} satır  ·  {t[0][0][:30] if t[0] else ''}")
            tcb.blockSignals(False)
            if err:
                status.setText(f"⚠ {err}")
                prev.clear()
                prev.setRowCount(0)
                save.setEnabled(False)
                return
            status.setText(f"{len(tabs)} tablo bulundu. Doğru tabloyu ve sütunları seçin.")
            if not nm.text().strip():
                host = re.sub(r"^https?://(www\.)?", "", url.text().strip()).split("/")[0]
                nm.setText(host)
            # İçinde en çok eşleşme olan tabloyu öne al
            k = kind_now()
            best = max(range(len(tabs)), key=lambda i: len(_extract(
                k, tabs[i], {"name": next((c for c in range(max(len(r) for r in tabs[i]))
                                           if c not in _numeric_cols(tabs[i])), 0),
                             "buy": (_numeric_cols(tabs[i]) or [0])[0], "sell": None})))
            tcb.setCurrentIndex(best)
            show_table()

        def do_save():
            i = tcb.currentIndex()
            rows = S["tables"][i]
            cfg = {"id": uuid.uuid4().hex[:10], "name": nm.text().strip() or url.text().strip(),
                   "kind": kind_now(), "url": url.text().strip(), "table": i,
                   "signature": _table_signature(rows), "cols": cols()}
            if cfg["kind"] == "borsa":
                cfg["curr"] = ccb.currentText()
            links = [c for c in _load_json(LINKS_FILE, []) if isinstance(c, dict)]
            links.append(cfg)
            _save_json(LINKS_FILE, links)
            dlg.accept()
            self._reload_sources()
            target = {"fx": self.fx_src, "gold": self.g_src, "borsa": self.b_src}[cfg["kind"]]
            new = next((s for s in self._usrc if s.id == f"link:{cfg['id']}"), None)
            if new:
                target.setCurrentText(new.label)

        go.clicked.connect(fetch)
        url.returnPressed.connect(fetch)
        tcb.currentIndexChanged.connect(lambda _i: show_table())
        kcb.currentTextChanged.connect(lambda _t: evaluate())
        for cb in (c_name, c_v1, c_v2):
            cb.currentIndexChanged.connect(lambda _i: evaluate())
        bb.accepted.connect(do_save)
        bb.rejected.connect(dlg.reject)
        labels()
        self._link_dlg = dlg
        dlg.open()
        url.setFocus()

    # ═════════════════════════════════════════════════════════════════════════
    # Sağ tık menüsü ve favoriler
    # ═════════════════════════════════════════════════════════════════════════
    def _ctx(self, kind, code, gpos):
        m = QMenu(self)
        fav = f"{kind}:{code}" in self._favs
        m.addAction(icon("star", "gold" if not fav else "mid"),
                    "Favorilerden çıkar" if fav else "Favorilere ekle",
                    lambda: self._toggle_fav(kind, code))
        if not (kind == "fx" and code == "TRY"):
            if kind in CH_LABELS:
                m.addAction(icon("chart"), "Grafikte göster", lambda: self.open_chart(kind, code))
            m.addAction(icon("port"), "Portföye ekle…", lambda: self._prefill_port(kind, code))
        if kind == "fx" and code != self.fx_base.currentText():
            m.addSeparator()
            m.addAction(icon("fx"), "Baz para birimi yap",
                        lambda: self.fx_base.setCurrentText(code))
        m.exec(gpos)

    def _toggle_fav(self, kind, code):
        key = f"{kind}:{code}"
        self._favs.symmetric_difference_update({key})
        _save_json(FAVS_FILE, sorted(self._favs))
        {"fx": self._upd_fx_table, "gold": self._upd_gold_table,
         "borsa": self._upd_borsa_table,
         "crypto": self._upd_crypto_table}.get(kind, lambda: None)()
        self._render_favs_btn()

    def _render_favs_btn(self):
        n = len(self._favs)
        txt = f"Favoriler ({n})"
        if self._favs_btn.text() != txt:
            self._favs_btn.setText(txt)
        if self._page == "favs":
            self._render_favs_page()
            self._upd_pill()

    FAV_GROUPS = [("fx", "Döviz"), ("gold", "Altın"), ("borsa", "Borsa"), ("crypto", "Kripto")]

    def _build_favs(self, pg, lay):
        bar, row = toolbar()
        row.addWidget(label("Tablolarda bir satıra çift tıklayarak ya da sağ tık → “Favorilere "
                            "ekle” ile favori ekleyebilirsiniz.", "hint"))
        row.addStretch(1)
        clr = button("Tümünü temizle", "danger", "trash", "down")
        clr.clicked.connect(self._clear_favs)
        row.addWidget(clr)
        lay.addWidget(bar)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        body.setObjectName("root")
        self._favs_grid = QGridLayout(body)
        self._favs_grid.setContentsMargins(0, 0, 4, 0)
        self._favs_grid.setSpacing(14)
        self._favs_grid.setAlignment(Qt.AlignTop)
        for c in range(4):
            self._favs_grid.setColumnStretch(c, 1)
        sc.setWidget(body)
        lay.addWidget(sc, 1)

    def _fav_data(self, key):
        kind, code = key.split(":", 1)
        return self._fav_values.get(key) or {"title": code, "subtitle": "", "icon": "•",
                                             "main": "…", "detail": "yükleniyor", "trend": None}

    @staticmethod
    def _fav_sub(key, d):
        kind = key.split(":", 1)[0]
        cat = {"fx": "Döviz", "gold": "Altın", "crypto": "Kripto"}.get(kind)
        sub = d.get("subtitle") or ""
        if not cat:                       # borsa: alt başlık zaten BIST / ABD / Global
            return sub or "Borsa"
        return f"{cat} · {sub}" if sub and sub != cat else cat

    def _fav_chart_kind(self, key):
        return key.split(":", 1)[0]

    def _render_favs_page(self):
        keys = tuple(sorted(self._favs))
        if keys != self._fav_keys:
            self._fav_keys = keys
            self._build_fav_cards()
        for key, L in self._fav_cards.items():
            d = self._fav_data(key)
            col = {"up": "up", "down": "down"}.get(d.get("trend"), "txt")
            state = (d.get("main", ""), d.get("detail") or "", col, self._fav_sub(key, d))
            if L["_last"] != state:
                L["_last"] = state
                L["val"].setText(state[0])
                L["val"].setStyleSheet(f"color: {T[col]};")
                L["chg"].setText(state[1])
                L["sub"].setText(state[3])
        self._upd_stat()

    def _build_fav_cards(self):
        g = self._favs_grid
        while g.count():
            w = g.takeAt(0).widget()
            if w:
                w.deleteLater()
        self._fav_cards = {}
        if not self._favs:
            box = QWidget()
            bl = QVBoxLayout(box)
            bl.setContentsMargins(0, 60, 0, 0)
            t = label("Henüz favori yok", "emptyTitle")
            t.setAlignment(Qt.AlignCenter)
            e = label("Döviz, Altın, Borsa veya Kripto tablosunda bir satıra çift tıklayın; "
                      "burada kartlar halinde görünür.", "empty")
            e.setAlignment(Qt.AlignCenter)
            bl.addWidget(t)
            bl.addWidget(e)
            g.addWidget(box, 0, 0, 1, 4)
            return
        order = [k for kind, _t in self.FAV_GROUPS
                 for k in sorted(x for x in self._favs if x.startswith(kind + ":"))]
        for i, key in enumerate(order):
            r, c = divmod(i, 4)
            g.addWidget(self._fav_card(key), r, c)

    def _fav_card(self, key):
        kind, code = key.split(":", 1)
        d = self._fav_data(key)

        def open_():
            if not (kind == "fx" and code == "TRY"):
                self.open_chart(self._fav_chart_kind(key), code)

        card, L = self._stat_card(d["title"], self._fav_sub(key, d), open_)
        # Başlık satırına "favorilerden çıkar" düğmesi
        rm = QToolButton()
        rm.setObjectName("iconBtn")
        rm.setIcon(icon("x", "lo", 14))
        rm.setToolTip("Favorilerden çıkar")
        rm.setCursor(Qt.PointingHandCursor)
        rm.setFixedSize(22, 22)
        rm.clicked.connect(lambda: self._toggle_fav(kind, code))
        inner = card.layout().itemAt(1).layout()
        title = inner.takeAt(0).widget()
        inner.insertLayout(0, hbox(title, None, rm))
        L["val"].setStyleSheet("")
        L["chg"].setStyleSheet(f"color: {T['mid']}; font-weight: 400;")
        L["_last"] = None
        self._fav_cards[key] = L
        return card

    def _clear_favs(self):
        if self._favs and QMessageBox.question(
                self, "Favoriler", "Tüm favoriler silinsin mi?") == QMessageBox.Yes:
            self._favs.clear()
            _save_json(FAVS_FILE, [])
            self._upd_fx_table()
            self._upd_gold_table()
            self._upd_borsa_table()
            self._upd_crypto_table()
            self._render_favs_btn()

    # ═════════════════════════════════════════════════════════════════════════
    # Güncelleme kontrolü
    # ═════════════════════════════════════════════════════════════════════════
    def _check_updates(self, manual=False):
        """Açılıştan kısa süre sonra (günde en fazla bir kez) ya da elle çağrılır."""
        if not GITHUB_REPO:
            if manual:
                self._set_upd_status("Bu kopyada GitHub deposu tanımlı değil; güncelleme "
                                     "kontrolü kapalı.", "mid")
            return
        if not manual:
            if not self._settings.get("auto_update", True):
                return
            if time.time() - float(self._settings.get("update_checked", 0)) < UPDATE_EVERY_S:
                cached = self._settings.get("update_info")
                if isinstance(cached, dict):
                    self._got_update(cached, "", manual)
                return
        self._set_upd_status("Güncelleme kontrol ediliyor…", "mid")

        def work():
            try:
                info, err = _fetch_latest_release(), ""
            except Exception as e:
                info, err = None, _friendly_err(e)
            self._ui(lambda: self._got_update(info, err, manual, fresh=True))

        self._bg(work)

    def _got_update(self, info, err, manual, fresh=False):
        if fresh and not err:
            self._settings["update_checked"] = time.time()
            self._settings["update_info"] = info
            _save_json(SETTINGS_FILE, self._settings)
        if err:
            self._set_upd_status(f"⚠ Kontrol edilemedi: {err}", "down")
            return
        newer = bool(info and info.get("version")
                     and _ver_tuple(info["version"]) > _ver_tuple(VERSION))
        self._update = info if newer else None
        skipped = newer and self._settings.get("skip_version") == info["version"] and not manual
        self._upd_btn.setVisible(newer and not skipped)
        if newer:
            self._upd_btn.setText(f"Yeni sürüm {info['version']}")
            self._set_upd_status(f"Yeni sürüm var: {info['version']}"
                                 + (f" ({info['date']})" if info.get("date") else ""), "up")
            if manual:
                self._show_update()
        else:
            when = time.strftime("%H:%M")
            self._set_upd_status(f"En güncel sürümü kullanıyorsunuz ({VERSION}) · "
                                 f"kontrol: {when}" if info else
                                 "GitHub'da henüz yayınlanmış bir sürüm yok", "mid")

    def _set_upd_status(self, text, color):
        lb = getattr(self, "s_upd_lbl", None)
        if lb is not None:
            lb.setText(text)
            lb.setStyleSheet(f"color: {T[color]};")

    def _show_update(self):
        info = self._update
        if not info:
            return
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        box = QMessageBox(self)
        box.setWindowTitle("Güncelleme")
        box.setText(f"<b>{BRAND} {info['version']}</b> yayınlandı "
                    f"(sizdeki sürüm {VERSION}).")
        notes = info.get("notes") or "Sürüm notu yok."
        box.setInformativeText(notes[:900] + ("…" if len(notes) > 900 else ""))
        dl = box.addButton("İndir", QMessageBox.AcceptRole)
        dl.setObjectName("primary")
        skip = box.addButton("Bu sürümü atla", QMessageBox.RejectRole)
        box.addButton("Sonra", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is dl:
            QDesktopServices.openUrl(QUrl(info.get("exe") or info.get("url") or REPO_URL))
        elif box.clickedButton() is skip:
            self._settings["skip_version"] = info["version"]
            _save_json(SETTINGS_FILE, self._settings)
            self._upd_btn.hide()

    # ═════════════════════════════════════════════════════════════════════════
    # Ayarlar
    # ═════════════════════════════════════════════════════════════════════════
    def _set_section(self, parent_lay, title, sub=None):
        box = panel()
        v = QVBoxLayout(box)
        v.setContentsMargins(20, 16, 20, 14)
        v.setSpacing(4)
        v.addWidget(label(title, "setTitle"))
        if sub:
            v.addWidget(label(sub, "note", wrap=True))
        v.addSpacing(6)
        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(12)
        grid.setColumnStretch(0, 1)
        v.addLayout(grid)
        parent_lay.addWidget(box)
        return grid, v

    @staticmethod
    def _set_row(grid, title, hint, widget):
        r = grid.rowCount()
        t = QVBoxLayout()
        t.setSpacing(1)
        t.addWidget(label(title, "setRowTitle"))
        if hint:
            t.addWidget(label(hint, "note", wrap=True))
        grid.addLayout(t, r, 0)
        if isinstance(widget, QWidget):
            grid.addWidget(widget, r, 1, Qt.AlignRight | Qt.AlignVCenter)
        else:
            grid.addLayout(widget, r, 1, Qt.AlignRight | Qt.AlignVCenter)

    def _onoff(self, key, default, on_change=None):
        seg = Segmented(["Açık", "Kapalı"], "Açık" if self._settings.get(key, default)
                        else "Kapalı")

        def changed(v):
            self._settings[key] = v == "Açık"
            _save_json(SETTINGS_FILE, self._settings)
            if on_change:
                on_change(v == "Açık")
        seg.changed.connect(changed)
        return seg

    def _build_settings(self, pg, lay):
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        body.setObjectName("root")
        bl = QVBoxLayout(body)
        bl.setContentsMargins(0, 0, 6, 0)
        bl.setSpacing(14)
        sc.setWidget(body)
        lay.addWidget(sc, 1)

        # ── Görünüm ──
        g, _v = self._set_section(bl, "Görünüm")
        self.s_theme = Segmented(["Koyu", "Açık"], "Koyu" if self._theme == "dark" else "Açık")
        self.s_theme.changed.connect(
            lambda v: self._toggle_theme() if (v == "Koyu") != (self._theme == "dark") else None)
        self._set_row(g, "Tema", "Üst şeritteki ay / güneş düğmesiyle de değiştirebilirsiniz.",
                      self.s_theme)
        names = [n for _k, n in NAV]
        cur = dict(NAV).get(self._settings.get("start_page", "home"), "Özet")
        self.s_start = combo(names, 180)
        self.s_start.setCurrentText(cur)
        self.s_start.currentTextChanged.connect(self._set_start_page)
        self._set_row(g, "Açılış sayfası", "Uygulama açıldığında gösterilecek sayfa.",
                      self.s_start)

        # ── Veriler ve yenileme ──
        g, _v = self._set_section(bl, "Veriler ve yenileme")
        self.s_refresh = combo([n for n, _ms in REFRESH_OPTS], 180)
        self.s_refresh.setCurrentText(next((n for n, ms in REFRESH_OPTS if ms == self._auto_ms),
                                           "1 dakika"))
        self.s_refresh.currentTextChanged.connect(self._set_refresh)
        self._set_row(g, "Otomatik yenileme", "Döviz, altın, borsa ve özet sayfası bu sıklıkla "
                      "güncellenir. Kripto en sık 30 saniyede bir yenilenir. F5 her zaman "
                      "elle yeniler.", self.s_refresh)
        self._set_row(g, "İnternet yokken son fiyatları göster",
                      "Bağlantı koptuğunda boş ekran yerine en son kaydedilen fiyatlar, "
                      "kaydedildiği saatle birlikte gösterilir.",
                      self._onoff("offline_cache", True))
        clr = button("Kayıtlı fiyatları sil", None, "trash")
        clr.clicked.connect(self._clear_cache)
        opn = button("Veri klasörünü aç", None, "port")
        opn.setToolTip(DATA_DIR)
        opn.clicked.connect(lambda: self._open_path(DATA_DIR))
        self._set_row(g, "Veri klasörü", "Favoriler, portföy, eklediğiniz kaynaklar, ayarlar ve "
                      "son kayıtlı fiyatlar yalnızca bu bilgisayarda tutulur.",
                      hbox(opn, clr))

        # ── Başlangıç ──
        g, _v = self._set_section(bl, "Başlangıç")
        self.s_auto = Segmented(["Açık", "Kapalı"], "Açık" if _autostart_get() else "Kapalı")
        self.s_auto.changed.connect(self._set_autostart)
        if sys.platform != "win32" or _STORE_PY:
            self.s_auto.setEnabled(False)
        self._set_row(g, "Windows açılınca başlat", "Bilgisayar açıldığında uygulama "
                      "kendiliğinden açılır." + (" Microsoft Store'dan kurulan Python ile "
                      "çalışırken kullanılamaz; exe sürümünde çalışır." if _STORE_PY else ""),
                      self.s_auto)
        tour = button("Tanıtımı göster", None, "home")
        tour.clicked.connect(lambda: self._show_onboarding(force=True))
        self._set_row(g, "İlk açılış tanıtımı", "Uygulamayı ilk açtığınızda gösterilen kısa "
                      "tanıtım.", tour)

        # ── Güncellemeler ──
        g, _v = self._set_section(bl, "Güncellemeler")
        self._set_row(g, "Güncellemeleri otomatik kontrol et",
                      "Günde en fazla bir kez GitHub'daki son sürüme bakılır; yeni sürüm varsa "
                      "üst şeritte bir düğme belirir. Hiçbir şey kendiliğinden indirilmez.",
                      self._onoff("auto_update", True))
        chk = button("Şimdi kontrol et", "primary", "refresh")
        chk.clicked.connect(lambda: self._check_updates(manual=True))
        self.s_upd_lbl = label(f"Kullandığınız sürüm: {VERSION}" if GITHUB_REPO else
                               "Bu kopyada GitHub deposu tanımlı değil; güncelleme kontrolü "
                               "kapalı.", "hint", wrap=True)
        self._set_row(g, f"Sürüm {VERSION}", None, chk)
        g.addWidget(self.s_upd_lbl, g.rowCount(), 0, 1, 2)

        # ── Hakkında ──
        _g, v = self._set_section(bl, "Hakkında")
        repo = (f' · <a href="{REPO_URL}" style="color:{T["primary"]}">{REPO_URL}</a>'
                if REPO_URL else "")
        about = label(f"<b>{BRAND} {VERSION}</b> — açık kaynaklı, MIT lisanslı masaüstü piyasa "
                      f"takip uygulaması{repo}<br><br>"
                      "Yerleşik veri kaynakları: TCMB gösterge kurları, Frankfurter (Avrupa Merkez "
                      "Bankası referans kurları), BtcTurk herkese açık API'si. Altın ve borsa "
                      "fiyatları kullanıcının eklediği kaynaklardan gelir.<br><br>"
                      "Uygulama hesap ya da kişisel bilgi istemez ve hiçbir kullanıcı verisini "
                      "dışarı göndermez. Bilgi amaçlıdır; <b>yatırım tavsiyesi değildir.</b> "
                      "Fiyatlar gecikmeli ya da hatalı olabilir.", "hint", wrap=True)
        about.setTextFormat(Qt.RichText)
        about.setOpenExternalLinks(True)
        v.addWidget(about)
        bl.addStretch(1)

    def _set_start_page(self, name):
        key = next((k for k, n in NAV if n == name), "home")
        self._settings["start_page"] = key
        _save_json(SETTINGS_FILE, self._settings)

    def _set_refresh(self, name):
        self._auto_ms = dict(REFRESH_OPTS).get(name, 60_000)
        self._settings["refresh_ms"] = self._auto_ms
        _save_json(SETTINGS_FILE, self._settings)
        # Zamanlayıcıları yeni süreyle kur (kapalıysa durur)
        self._schedule("fx", self._auto_ms, lambda: self._refresh_fx(force=True))
        self._schedule("gold", self._auto_ms, lambda: self._refresh_gold(force=True))
        self._schedule("borsa", self._auto_ms, self._auto_borsa)
        self._schedule("home", self._auto_ms, self._auto_home)
        self._schedule("crypto", self._auto_on and CRYPTO_AUTO_MS, self._auto_crypto)
        self._schedule("port", self._auto_on and PORT_AUTO_MS, self._auto_port)
        self._set_stat("set", f"Otomatik yenileme: {name}")

    def _set_autostart(self, v):
        try:
            _autostart_set(v == "Açık")
            self._set_stat("set", "Windows açılınca başlatılacak" if v == "Açık"
                           else "Windows açılınca başlatılmayacak")
        except Exception as e:
            QMessageBox.warning(self, "Ayarlar", f"Ayar değiştirilemedi:\n{e}")
            self.s_auto.set("Açık" if _autostart_get() else "Kapalı")

    def _clear_cache(self):
        with self._last_lock:
            self._last = {}
        try:
            os.remove(CACHE_FILE)
        except OSError:
            pass
        self._set_stat("set", "Kayıtlı fiyatlar silindi")

    # ═════════════════════════════════════════════════════════════════════════
    # İlk açılış tanıtımı
    # ═════════════════════════════════════════════════════════════════════════
    def _show_onboarding(self, force=False):
        if self._settings.get("onboarded") and not force:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle(f"{BRAND}'ya hoş geldiniz")
        dlg.setFixedSize(640, 470)
        v = QVBoxLayout(dlg)
        v.setContentsMargins(32, 26, 32, 20)
        v.setSpacing(12)
        stack = QStackedWidget()
        v.addWidget(stack, 1)
        want_link = {"on": False}

        def page(title, text, top=None):
            w = QWidget()
            pl = QVBoxLayout(w)
            pl.setContentsMargins(0, 0, 0, 0)
            pl.setSpacing(12)
            if top is not None:
                pl.addWidget(top, 0, Qt.AlignHCenter)
            t = label(title, "obTitle", wrap=True)
            pl.addWidget(t)
            if text:
                pl.addWidget(label(text, "obText", wrap=True))
            stack.addWidget(w)
            return pl

        # 1 — Hoş geldiniz
        logo = QLabel()
        logo.setPixmap(logo_pixmap(84))
        p1 = page(f"{BRAND}'ya hoş geldiniz",
                  "Döviz, altın, borsa ve kripto fiyatlarını tek ekranda takip edin; "
                  "portföyünüzün kâr / zararını görün, mevduat getirisini hesaplayın.", logo)
        for ic, txt in (("fx", "Döviz: TCMB ve Avrupa Merkez Bankası kurları"),
                        ("crypto", "Kripto: BtcTurk'ün anlık TL fiyatları"),
                        ("gold", "Altın ve borsa: sizin eklediğiniz kaynaktan"),
                        ("src", "Hesap gerekmez, verileriniz bilgisayarınızda kalır")):
            row = QLabel()
            row.setPixmap(icon(ic, "primary", 18).pixmap(18, 18))
            p1.addLayout(hbox(row, label(txt, "obText"), None, spacing=10))
        p1.addStretch(1)

        # 2 — Tema
        p2 = page("Görünümü seçin", "Bunu daha sonra üst şeritteki ay / güneş düğmesiyle ya da "
                  "Ayarlar'dan değiştirebilirsiniz.")
        grp = QButtonGroup(dlg)
        cards = hbox(spacing=18)
        for mode, name, bg, bar, txt in (("dark", "Koyu", "#0B0E13", "#05080D", "#E6EAF0"),
                                         ("light", "Açık", "#F2F4F7", "#0B2E59", "#1B2533")):
            b = QPushButton()
            b.setObjectName("themeCard")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedSize(250, 170)
            pm = QPixmap(230, 150)
            pm.fill(Qt.transparent)
            pp = QPainter(pm)
            pp.setRenderHint(QPainter.Antialiasing)
            card = "#12161D" if mode == "dark" else "#FFFFFF"
            pp.fillRect(0, 0, 230, 118, QColor(bg))
            pp.fillRect(0, 0, 230, 20, QColor(bar))
            for x in (12, 122):
                pp.fillRect(x, 32, 96, 34, QColor(card))
                pp.fillRect(x, 32, 96, 3, QColor("#3B8BEB"))
            pp.fillRect(12, 76, 206, 30, QColor(card))
            f = pp.font()
            f.setPointSizeF(7)
            pp.setFont(f)
            pp.setPen(QColor("#FFFFFF"))
            pp.drawText(8, 14, "İSKAMBİL Studio")
            f.setPointSizeF(11)
            f.setBold(True)
            pp.setFont(f)
            pp.setPen(QColor(T["txt"]))
            pp.drawText(QRect(0, 122, 230, 28), Qt.AlignCenter, name)
            pp.end()
            b.setIcon(QIcon(pm))
            b.setIconSize(QSize(230, 150))
            b.setChecked(self._theme == mode)
            b.clicked.connect(lambda _c=False, m=mode: self._theme != m and self._toggle_theme())
            grp.addButton(b)
            cards.addWidget(b)
        cards.addStretch(1)
        p2.addLayout(cards)
        p2.addStretch(1)

        # 3 — Kaynak ve ipuçları
        p3 = page("Altın ve borsa için kaynak ekleyin",
                  "Döviz ve kripto hemen çalışır. Altın ve hisse fiyatları için Türkiye'de açık "
                  "ve resmi bir kaynak olmadığından bunları siz eklersiniz: fiyatların tablo "
                  "halinde durduğu bir sayfanın linkini yapıştırmanız yeterli.")
        addb = button("Bitirince link ekleme penceresini aç", None, "plus")
        addb.setCheckable(True)
        addb.toggled.connect(lambda on: want_link.__setitem__("on", on))
        p3.addLayout(hbox(addb, None))
        p3.addSpacing(6)
        p3.addWidget(label("Birkaç ipucu", "setRowTitle"))
        for t in ("Tablolarda bir satıra çift tıklayınca favorilere eklenir.",
                  "Sağ tıkla grafik ve “Portföye ekle” seçenekleri açılır.",
                  "F5 sayfayı yeniler · Ctrl+1…9 sayfalar arasında geçer · Ctrl+, ayarlar.",
                  "Ayarlar'dan yenileme sıklığını ve açılış sayfasını seçebilirsiniz."):
            p3.addWidget(label(f"•  {t}", "obText", wrap=True))
        p3.addStretch(1)

        # Alt çubuk
        dots = label("", "obDots")
        skip = button("Geç")
        back = button("Geri")
        nxt = button("İleri", "primary")
        nxt.setMinimumWidth(110)
        v.addLayout(hbox(skip, None, dots, None, back, nxt))

        def sync():
            i, n = stack.currentIndex(), stack.count()
            dots.setText(" ".join("●" if k == i else "○" for k in range(n)))
            back.setEnabled(i > 0)
            nxt.setText("Başla" if i == n - 1 else "İleri")
            skip.setVisible(i < n - 1)

        def go(d):
            i = stack.currentIndex() + d
            if i >= stack.count():
                dlg.accept()
                return
            stack.setCurrentIndex(max(0, i))
            sync()

        def finished(_r=None):
            self._settings["onboarded"] = True
            _save_json(SETTINGS_FILE, self._settings)
            if hasattr(self, "s_theme"):
                self.s_theme.set("Koyu" if self._theme == "dark" else "Açık")
            if want_link["on"]:
                QTimer.singleShot(150, lambda: self._add_link_dialog("gold"))

        nxt.clicked.connect(lambda: go(1))
        back.clicked.connect(lambda: go(-1))
        skip.clicked.connect(dlg.accept)
        dlg.finished.connect(finished)
        sync()
        self._ob_dlg, self._ob_stack = dlg, stack
        dlg.open()

    def closeEvent(self, e):
        self._settings["geometry"] = bytes(self.saveGeometry().toBase64()).decode()
        _save_json(SETTINGS_FILE, self._settings)
        _save_json(FAVS_FILE, sorted(self._favs))
        _save_json(PORT_FILE, self._port)
        if self._settings.get("offline_cache", True):
            with self._last_lock:
                _save_json(CACHE_FILE, dict(self._last))
        super().closeEvent(e)


# ── Donma teşhisi ─────────────────────────────────────────────────────────────
def _install_lag_watch(app, threshold=0.5, max_logs=15):
    """Arayüz `threshold` sn'den uzun yanıt vermezse, ana iş parçacığının o anda
    ne yaptığını hata.log'a yazar."""
    main_id = threading.main_thread().ident
    beat = {"t": time.monotonic()}
    t = QTimer(app)
    t.timeout.connect(lambda: beat.__setitem__("t", time.monotonic()))
    t.start(100)
    app._lag_timer = t

    def watch():
        logged, stack, worst = 0, None, 0.0
        while logged < max_logs:
            time.sleep(0.1)
            lag = time.monotonic() - beat["t"]
            if lag > threshold:
                worst = max(worst, lag)
                if stack is None:
                    frame = sys._current_frames().get(main_id)
                    stack = "".join(traceback.format_stack(frame)[-14:]) if frame else "?"
            elif stack is not None:
                _write_log(f"YAVAŞLAMA: arayüz {worst:.1f} sn yanıt vermedi. "
                           f"Ana iş parçacığı o sırada:\n{stack}")
                logged += 1
                stack, worst = None, 0.0
    threading.Thread(target=watch, daemon=True).start()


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


def _win_titlebar(win, dark):
    """Windows 10/11: pencerenin başlık çubuğunu da koyu/açık yap."""
    if sys.platform != "win32":
        return
    try:
        hwnd = int(win.winId())
        val = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):          # DWMWA_USE_IMMERSIVE_DARK_MODE (yeni / eski Windows)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, attr, ctypes.byref(val), ctypes.sizeof(val)) == 0:
                break
        # Başlık çubuğu hemen yeniden çizilsin (SWP_NOSIZE|NOMOVE|NOZORDER|FRAMECHANGED)
        ctypes.windll.user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x27)
    except Exception:
        pass


def _logo_ico_file():
    """Logoyu çok boyutlu .ico dosyası olarak yazar (görev çubuğu için)."""
    from PySide6.QtCore import QBuffer, QIODevice
    path = os.path.join(DATA_DIR, "iskambil_logo.ico")
    sizes = (16, 20, 24, 32, 40, 48, 64, 128, 256)
    imgs = []
    for s in sizes:
        buf = QBuffer()
        buf.open(QIODevice.WriteOnly)
        logo_pixmap(s, 1).toImage().save(buf, "PNG")
        imgs.append((s, bytes(buf.data())))
    import struct
    head = struct.pack("<HHH", 0, 1, len(imgs))
    off = 6 + 16 * len(imgs)
    ent, body = b"", b""
    for s, data in imgs:
        d = 0 if s >= 256 else s
        ent += struct.pack("<BBBBHHII", d, d, 0, 0, 1, 32, len(data), off + len(body))
        body += data
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(path, "wb") as f:
        f.write(head + ent + body)
    return path


def _win_taskbar_identity(win):
    """Microsoft Store Python'da görev çubuğu, pencerenin simgesi yerine Python paketinin
    simgesini gösterir. Pencereye kendi uygulama kimliğini (AppUserModelID) ve simge
    dosyasını vererek görev çubuğunda Lira Ası logosunun görünmesini sağlar."""
    if sys.platform != "win32" or getattr(sys, "frozen", False):
        return
    try:
        from ctypes import wintypes
        ico = _logo_ico_file()

        class GUID(ctypes.Structure):
            _fields_ = [("b", ctypes.c_ubyte * 16)]

        def guid(s):
            g = GUID()
            ctypes.memmove(ctypes.byref(g), uuid.UUID(s).bytes_le, 16)
            return g

        class PKEY(ctypes.Structure):
            _fields_ = [("fmtid", GUID), ("pid", wintypes.DWORD)]

        class PROPVARIANT(ctypes.Structure):
            _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort),
                        ("r2", ctypes.c_ushort), ("r3", ctypes.c_ushort),
                        ("val", ctypes.c_wchar_p), ("pad", ctypes.c_void_p)]

        fmt = "9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"   # PKEY_AppUserModel_*
        store = ctypes.c_void_p()
        hr = ctypes.windll.shell32.SHGetPropertyStoreForWindow(
            wintypes.HWND(int(win.winId())),
            ctypes.byref(guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")), ctypes.byref(store))
        if hr != 0 or not store:
            return
        vtbl = ctypes.cast(store, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        SetValue = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(PKEY),
                                      ctypes.POINTER(PROPVARIANT))(vtbl[6])
        Commit = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vtbl[7])
        Release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])
        script = os.path.abspath(sys.argv[0]) if sys.argv and sys.argv[0] else ""
        exe = sys.executable.replace("python.exe", "pythonw.exe")
        vals = [(5, APP_ID),                                 # ID
                (2, f'"{exe}" "{script}"'),                   # RelaunchCommand
                (3, f"{ico},0"),                              # RelaunchIconResource
                (4, BRAND)]                                   # RelaunchDisplayNameResource
        keep = []
        for pid, text in vals:
            pv = PROPVARIANT(31, 0, 0, 0, text, None)        # VT_LPWSTR
            keep.append(pv)
            SetValue(store, ctypes.byref(PKEY(guid(fmt), pid)), ctypes.byref(pv))
        Commit(store)
        Release(store)
        # Büyük/küçük simgeyi .ico dosyasından da ver (WM_SETICON)
        u32 = ctypes.windll.user32
        u32.LoadImageW.restype = wintypes.HANDLE
        u32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                                     wintypes.LPARAM]
        hwnd = int(win.winId())
        for kind, sz in ((1, 48), (0, 16)):                   # ICON_BIG, ICON_SMALL
            h = u32.LoadImageW(None, ico, 1, sz, sz, 0x10)     # IMAGE_ICON, LR_LOADFROMFILE
            if h:
                u32.SendMessageW(hwnd, 0x0080, kind, h)        # WM_SETICON
    except Exception:
        _write_log("Görev çubuğu simgesi ayarlanamadı:\n" + traceback.format_exc())


def make_app():
    """QApplication + tema (testler de bunu kullanır)."""
    qapp = QApplication.instance() or QApplication(sys.argv)
    qapp.setStyle("Fusion")
    f = QFont(FONT)
    f.setPointSizeF(9.75)
    f.setHintingPreference(QFont.PreferNoHinting)
    qapp.setFont(f)
    qapp.setWindowIcon(logo_icon())
    st = _load_json(SETTINGS_FILE, {})
    set_theme(st.get("qt_theme", "dark") if isinstance(st, dict) else "dark")
    return qapp


def main():
    sys.setswitchinterval(0.001)   # arka plan işleri sürerken arayüz daha sık sıra alsın
    if DEMO:
        _install_demo()
    try:
        qapp = make_app()
        win = App()
    except Exception:
        _show_fatal("İSKAMBİL Studio açılamadı", traceback.format_exc())
        sys.exit(1)

    # Çalışırken bir düğme vb. hata verirse uygulama kapanmasın; kaydet ve göster.
    def on_error(exc, val, tb):
        _write_log("".join(traceback.format_exception(exc, val, tb)))
        try:
            win._stat.setText(f"⚠ Beklenmeyen hata: {val}  ·  ayrıntı: hata.log")
        except Exception:
            pass
    sys.excepthook = on_error
    _install_lag_watch(win)
    _win_titlebar(win, T.get("_mode") == "dark")
    _win_taskbar_identity(win)
    win.show()
    sys.exit(qapp.exec())


if __name__ == "__main__":
    main()
