"""Uygulama kimliği, dosya yolları ve sabit veriler."""
import ctypes
import os
import sys


BRAND     = "İSKAMBİL Studio"
VERSION   = "1.4.0"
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
    b = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(b, p)


def _app_dir():
    """Uygulamanın bulunduğu klasör (exe ise exe'nin yanı)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # iskambil/ klasörünün üstü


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
ALARMS_FILE   = os.path.join(DATA_DIR, "alarmlar.json")
SALES_FILE    = os.path.join(DATA_DIR, "satislar.json")
HISTORY_FILE  = os.path.join(DATA_DIR, "portfoy_gecmisi.json")
GOLD_HISTORY_FILE = os.path.join(DATA_DIR, "altin_gecmisi.json")
GOAL_FILE     = os.path.join(DATA_DIR, "birikim.json")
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
# Kullanıcının silebildiği yerleşik kaynaklar: {kimlik: Kaynaklar sayfasındaki ad}
BUILTIN_SOURCES = {"tcmb": "TCMB", "ecb": "Frankfurter (ECB)", "btcturk": "BtcTurk",
                   "binance": "Binance"}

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


# ── Menü ve sayfalar ──
NAV = [("home", "Özet"), ("fx", "Döviz"), ("gold", "Altın"), ("borsa", "Borsa"),
       ("crypto", "Kripto"), ("faiz", "Mevduat"), ("chart", "Grafik"), ("port", "Portföy"),
       ("set", "Ayarlar")]
# Menüdeki bir sayfanın içindeki alt sekmeler; ilk sekme menü sayfasının kendisidir
SUB_TABS = {"port": [("port", "Varlıklarım"), ("birikim", "Birikim"), ("analiz", "Dağılım ve geçmiş"),
                     ("satis", "Satışlar"), ("alarm", "Alarmlar")],
            "set": [("set", "Genel"), ("src", "Kaynaklar")]}
SUB_PARENT = {key: parent for parent, tabs in SUB_TABS.items() for key, _name in tabs}
PAGE_NAME = dict(NAV, faiz="Mevduat Hesaplama", favs="Favoriler", alarm="Alarmlar", src="Kaynaklar",
                 analiz="Dağılım ve geçmiş", satis="Satışlar", birikim="Birikim")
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
    "analiz": "Paranızın nerede durduğu ve portföyünüzün günden güne değeri",
    "satis": "Sattıklarınız ve gerçekleşen kâr / zarar",
    "birikim": "Birikim hedefiniz ve ne kadar yaklaştığınız",
    "faiz": "Mevduat getirisi hesaplayıcı: brüt faiz, stopaj, net kazanç",
    "alarm": "Fiyat hedefe ulaşınca Windows bildirimiyle haber verir",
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
