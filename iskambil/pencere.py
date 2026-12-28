"""Ana pencere: kurulum, üst şerit ve menü, sayfalar arası geçiş, paylaşılan veri.
Her sayfanın kodu iskambil/sayfalar/ içinde ayrı bir sınıftadır; App hepsini birleştirir."""
import sys
import threading
import time
import traceback
from PySide6.QtCore import QByteArray, QSize, QTimer, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QHBoxLayout,
    QApplication, QButtonGroup, QFrame, QLabel, QMainWindow, QPushButton, QStackedWidget, QStatusBar,
    QVBoxLayout, QWidget)

from iskambil.arayuz.bilesenler import Bridge, ClickFrame, button, hbox, label, panel
from iskambil.arayuz.tema import (
    T, _retheme_icons, icon, logo_icon, logo_pixmap, set_icon, set_theme, THEME_NAMES)
from iskambil.gunluk import _write_log
from iskambil.sabitler import (
    APP_TITLE, BRAND, CACHE_FILE, CODES, DATA_DIR, DEMO, FAVS_FILE, FRANK_TTL, FXV_UNIT,
    NAV, SUB_PARENT, SUB_TABS, NO_SRC, PAGE_NAME, PAGE_SUB, PORT_FILE, SETTINGS_FILE, SRC_FRANK,
    SRC_TCMB, SRC_TTL, TCMB_TTL, VERSION, BUILTIN_SOURCES)
from iskambil.sistem import _win_titlebar
from iskambil.veri.doviz import _fetch_frank, _fetch_tcmb
from iskambil.veri.guncelleme import _cleanup_old_exe
from iskambil.veri.kaynaklar import _ensure_plugin_dir, load_user_sources
from iskambil.veri.kripto import CRYPTO_TTL, SRC_BTCTURK, _fetch_binance, _fetch_binance_coin, _fetch_crypto
from iskambil.yardimci import _ago, _fmt, _load_json, _parse_amount, _save_json


from iskambil.sayfalar.ozet import OzetSayfasi
from iskambil.sayfalar.doviz import DovizSayfasi
from iskambil.sayfalar.altin import AltinSayfasi
from iskambil.sayfalar.borsa import BorsaSayfasi
from iskambil.sayfalar.kripto import KriptoSayfasi
from iskambil.sayfalar.grafik import GrafikSayfasi
from iskambil.sayfalar.portfoy import PortfoySayfasi
from iskambil.sayfalar.portfoy_ek import PortfoyEkSayfasi
from iskambil.sayfalar.faiz import FaizSayfasi
from iskambil.sayfalar.kaynaklar import KaynaklarSayfasi
from iskambil.sayfalar.favoriler import FavorilerSayfasi
from iskambil.sayfalar.ayarlar import AyarlarSayfasi
from iskambil.sayfalar.birikim import BirikimSayfasi
from iskambil.sayfalar.tanitim import Tanitim
from iskambil.sayfalar.alarmlar import AlarmlarSayfasi
from iskambil.tepsi import TepsiOzelligi


class App(QMainWindow, OzetSayfasi, DovizSayfasi, AltinSayfasi, BorsaSayfasi, KriptoSayfasi,
          GrafikSayfasi, PortfoySayfasi, PortfoyEkSayfasi, BirikimSayfasi, FaizSayfasi, AlarmlarSayfasi, KaynaklarSayfasi,
          FavorilerSayfasi, AyarlarSayfasi, Tanitim, TepsiOzelligi):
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

        # ── Silinen yerleşik kaynaklar ──
        removed = self._settings.get("removed_sources")
        self._removed = ({x for x in removed if x in BUILTIN_SOURCES}
                         if isinstance(removed, list) else set())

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

        self._load_alarms()
        self._load_port_extra()
        self._load_goal()
        self._setup_tray()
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
        if getattr(sys, "frozen", False):
            QTimer.singleShot(1500, self._cleanup_old)
        if not self._settings.get("onboarded") and not DEMO:
            QTimer.singleShot(700, self._show_onboarding)

    def _cleanup_old(self, tries=5):
        if not _cleanup_old_exe() and tries > 0:     # eski süreç kapanana kadar bekle
            QTimer.singleShot(2000, lambda: self._cleanup_old(tries - 1))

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
            return [src.id] if src else [k for k in ("tcmb", "ecb") if self._has(k)]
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

    # ── Yerleşik kaynaklar ───────────────────────────────────────────────────
    def _has(self, sid):
        """Yerleşik kaynak silinmemiş mi?"""
        return sid not in self._removed

    def _fx_builtin(self):
        return [n for sid, n in (("tcmb", SRC_TCMB), ("ecb", SRC_FRANK)) if self._has(sid)]

    def _need(self, sid):
        if not self._has(sid):
            raise ValueError(f"{BUILTIN_SOURCES[sid]} kaynağı silindi — Ayarlar → Kaynaklar'dan "
                             f"geri getirebilirsiniz")

    def _set_removed(self, removed):
        """Silinen yerleşik kaynakları kaydeder ve eski fiyatları ekrandan temizler."""
        self._removed = set(removed)
        self._settings["removed_sources"] = sorted(self._removed)
        _save_json(SETTINGS_FILE, self._settings)
        for key in ("tcmb", "ecb", "crypto", "binance"):
            self._stale.pop(key, None)
        self._upd_offline()
        self._buy, self._sell, self._fx_err = {}, {}, ""
        self._fx_src, self._fx_date, self._fx_fb = "", "", False
        self._cdata, self._csrc, self._cfb, self._cerr = [], "", False, ""
        self._ccache = {"ts": 0.0, "data": None, "src": "", "fb": False}
        self._fav_values, self._home, self._port_px = {}, {}, {}
        # Süren kaynak kontrolünü geçersiz kıl, yeni listeyle baştan başlat
        self._verifying, self._vres, self._vlist, self._vleft = False, {}, None, 0
        self._reload_sources(msg=False)
        self._upd_fx_table()
        self._upd_crypto_table()
        self._upd_port_table()
        self._refresh_crypto(force=True)
        self._refresh_port(force=True)
        self._refresh_home(force=True)
        self._chart.update({"pts": [], "err": ""})
        self._draw_chart()
        self._run_verify()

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
        for cb, kind, extra in ((self.fx_src, "fx", self._fx_builtin()), (self.g_src, "gold", []),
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
            b.setIcon(icon(key, "mid", 19))
            b.setIconSize(QSize(19, 19))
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
        banner = QFrame()
        banner.setObjectName("pageHead")
        head = hbox(spacing=14, margins=(16, 12, 16, 12))
        banner.setLayout(head)
        self._page_icon = label("", "pageIcon")
        self._page_icon.setFixedSize(46, 46)
        self._page_icon.setAlignment(Qt.AlignCenter)
        head.addWidget(self._page_icon)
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
        bl.addWidget(banner)

        # ── Alt sekmeler (Portföy ve Ayarlar) ──
        self._subbar = QFrame()
        self._subbar.setObjectName("subbar")
        sl = hbox(spacing=4, margins=(4, 4, 4, 4))
        self._subbar.setLayout(sl)
        self._sub = {}
        for tabs in SUB_TABS.values():
            for key, name in tabs:
                b = QPushButton(name)
                b.setObjectName("subtab")
                b.setCheckable(True)
                b.setCursor(Qt.PointingHandCursor)
                b.clicked.connect(lambda _c=False, k=key: self._show(k))
                sl.addWidget(b)
                self._sub[key] = b
        self._subbar.hide()
        bl.addWidget(self._subbar, 0, Qt.AlignLeft)      # şerit sekmeler kadar geniş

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
        self._err_btn = QPushButton("Hata bildir")
        self._err_btn.setObjectName("chip")
        self._err_btn.setCursor(Qt.PointingHandCursor)
        self._err_btn.setToolTip("Beklenmeyen bir hata oldu. GitHub'da hazır doldurulmuş bir "
                                 "hata bildirimi açar.")
        self._err_btn.clicked.connect(lambda: self._open_feedback("hata"))
        self._err_btn.hide()
        sb.addPermanentWidget(self._err_btn)
        sb.addPermanentWidget(QLabel(f"{BRAND} {VERSION}" + ("  ·  DEMO" if DEMO else "")))
        self.setStatusBar(sb)
        self._pages = {}
        for key, build in (("home", self._build_home), ("fx", self._build_fx),
                           ("gold", self._build_gold), ("borsa", self._build_borsa),
                           ("crypto", self._build_crypto), ("chart", self._build_chart),
                           ("port", self._build_port), ("faiz", self._build_faiz),
                           ("analiz", self._build_analiz), ("satis", self._build_satis),
                           ("birikim", self._build_birikim),
                           ("alarm", self._build_alarm),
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
        dark = self._theme != "light"
        self._theme_btn.setIcon(icon("sun" if dark else "moon", "#FFFFFF", 17))
        self._theme_btn.setToolTip("Açık temaya geç" if dark else "Koyu temaya geç")

    def _toggle_theme(self, target=None):
        """target verilmezse açık ↔ son kullanılan koyu tema arasında geçer."""
        if self._theme != "light":
            self._settings["qt_dark_theme"] = self._theme
        if not isinstance(target, str):           # düğme tıklaması bool gönderir
            last = self._settings.get("qt_dark_theme")
            target = ((last if last in THEME_NAMES else "dark") if self._theme == "light"
                      else "light")
        self._theme = target
        self._settings["qt_theme"] = self._theme
        _save_json(SETTINGS_FILE, self._settings)
        set_theme(self._theme)
        _win_titlebar(self, self._theme != "light")
        _retheme_icons()
        self._upd_theme_btn()
        if hasattr(self, "s_theme"):
            self.s_theme.set(THEME_NAMES[self._theme])
        for k, b in self._nav.items():
            b.setIcon(icon(k, "nav_on" if k == SUB_PARENT.get(self._page, self._page)
                           else "mid", 19))
        self._upd_subnav()
        # Satır içi renk verilen yerleri yeniden çiz
        for L in self._home_lbl.values():
            L["_last"] = None
            self._paint_badge(L["badge"])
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
        menu = SUB_PARENT.get(key, key)         # alt sekmede üst menüdeki sayfa işaretli kalır
        if menu in self._nav:
            self._nav[menu].setChecked(True)
        else:                           # menüde olmayan sayfa (Favoriler)
            self._nav_grp.setExclusive(False)
            for b in self._nav.values():
                b.setChecked(False)
            self._nav_grp.setExclusive(True)
        for k, b in self._nav.items():
            b.setIcon(icon(k, "nav_on" if k == menu else "mid", 19))
        self._upd_subnav()
        self._favs_btn.setChecked(key == "favs")
        self._title.setText(PAGE_NAME[menu])
        self._paint_page_icon()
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
        elif key == "birikim":
            self._upd_birikim()
            if time.time() - self._port_last > 30:
                self._refresh_port()
        elif key == "satis":
            self._upd_sales()
        elif key == "analiz":
            self._upd_analiz()
            if time.time() - self._port_last > 30:
                self._refresh_port()
        elif key == "port":
            if time.time() - self._port_last > 30:
                self._refresh_port()
            if not self.p_cost.text().strip():
                self._port_autofill()

    def _paint_page_icon(self):
        """Başlık şeridindeki sayfa simgesi."""
        menu = SUB_PARENT.get(self._page, self._page)
        name = "star" if menu == "favs" else menu
        self._page_icon.setPixmap(icon(name, "#FFFFFF", 28).pixmap(28, 28))

    def _upd_subnav(self):
        page = getattr(self, "_page", "home")
        keys = [k for k, _n in SUB_TABS.get(SUB_PARENT.get(page), [])]
        self._subbar.setVisible(bool(keys))
        for k, b in self._sub.items():
            b.setVisible(k in keys)
            b.setChecked(k == page)
        n = sum(1 for a in getattr(self, "_alarms", []) if a.get("active"))
        self._sub["alarm"].setText(f"Alarmlar ({n})" if n else "Alarmlar")

    def _clock_tick(self):
        if self._idle():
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
            src, fb = self._csrc or (SRC_BTCTURK if self._has("btcturk") else "kaynak yok"), self._cfb
        else:
            src, fb = {"home": "Canlı özet", "chart": self._chart.get("sym") or "Grafik",
                       "faiz": "Hesaplayıcı", "src": "Kaynak yönetimi",
                       "set": f"Sürüm {VERSION}", "alarm": "Fiyat alarmları",
                       "favs": f"{len(self._favs)} favori", "port": "Portföy"}.get(p, ""), False
        text = f"Kaynak: {src}" + ("  ·  yedek kaynak" if fb else "") \
            if p in ("fx", "gold", "borsa", "crypto") else src
        state = (text, fb)
        if getattr(self, "_pill_state", None) == state:
            return
        self._pill_state = state
        self._pill.setText(text)
        self._pill.setVisible(bool(text))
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
         "faiz": self._faiz_refresh,
         "src": lambda: self._run_verify(manual=True),
         "set": lambda: self._check_updates(manual=True),
         "port": lambda: self._refresh_port(force=True),
         "analiz": lambda: self._refresh_port(force=True),
         "satis": lambda: self._refresh_port(force=True),
         "birikim": lambda: self._refresh_port(force=True)}[p]()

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
                s("Altın kaynağı eklenmedi — Ayarlar → Kaynaklar'dan link ya da eklenti ekleyin")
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
                s("Borsa kaynağı eklenmedi — Ayarlar → Kaynaklar'dan link ya da eklenti ekleyin")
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
            s(self._faiz_stat())
        elif p == "alarm":
            n = sum(1 for a in self._alarms if a.get("active"))
            t = getattr(self, "_alarm_ts", 0)
            s(f"{n} alarm etkin · {len(self._alarms)} kayıtlı"
              + (f"  ·  son kontrol {time.strftime('%H:%M', time.localtime(t))}" if t else "")
              + ("  ·  fiyatlar dakikada bir kontrol edilir" if n else "")
              + (f"  ·  ⚠ {self._alarm_err}" if self._alarm_err else ""))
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
        names = QVBoxLayout()
        names.setSpacing(inner.spacing())
        names.addWidget(lbls["title"])
        names.addWidget(lbls["sub"])
        lbls["badge"] = QLabel()                  # türü belli olan kartlarda görünür
        lbls["badge"].setFixedSize(30, 30)
        lbls["badge"].setAlignment(Qt.AlignCenter)
        lbls["badge"].hide()
        top = QHBoxLayout()
        top.addLayout(names, 1)
        top.addWidget(lbls["badge"], 0, Qt.AlignTop)
        inner.addLayout(top)
        inner.addSpacing(2 if compact else 8)
        inner.addWidget(lbls["val"])
        inner.addWidget(lbls["chg"])
        inner.addSpacing(0 if compact else 4)
        inner.addWidget(lbls["src"])
        lay.addLayout(inner)
        lbls["_last"] = None
        return card, lbls

    BADGES = {"fx": ("fx", "#1E2E58", "#8FB0FF"), "gold": ("gold", "#3A3016", "#F5C451"),
              "crypto": ("crypto", "#3B2618", "#FFA45C"),
              "borsa": ("borsa", "#2C2550", "#B39DFF"), "port": ("port", "#17372F", "#4FD6A8"),
              "goal": ("goal", "#17372F", "#4FD6A8")}

    # Açık temada aynı türler açık zemin, koyu çizgiyle
    BADGES_LIGHT = {"fx": ("#E6EEFF", "#2456C7"), "gold": ("#FFF1CF", "#9A6700"),
                    "crypto": ("#FFE9D9", "#B4530A"), "borsa": ("#EFE9FF", "#5B3FC4"),
                    "port": ("#DDF5EA", "#0E7C55"), "goal": ("#DDF5EA", "#0E7C55")}

    def _badge(self, lbls, kind):
        lbls["badge"].setProperty("kind", kind)
        self._paint_badge(lbls["badge"])

    def _paint_badge(self, badge):
        """Kartın sağ üstündeki renkli tür simgesi."""
        spec = self.BADGES.get(badge.property("kind"))
        show = bool(spec)
        if show:
            name, bg, fg = spec
            if self._theme == "light":
                bg, fg = self.BADGES_LIGHT[badge.property("kind")]
            badge.setPixmap(icon(name, fg, 20).pixmap(20, 20))
            badge.setStyleSheet(f"background: {bg}; border-radius: 9px;")
        badge.setVisible(show)

    # ═════════════════════════════════════════════════════════════════════════
    # Paylaşılan veri (kilitli önbellek — farklı iş parçacıkları aynı anda
    # TCMB'yi/altını çekmesin)
    # ═════════════════════════════════════════════════════════════════════════
    def _get_tcmb(self, force=False):
        self._need("tcmb")          # önbellekten de dönmesin
        with self._tcmb_lock:
            now = time.time()
            if force or not self._tcmb["bid"] or now - self._tcmb["ts"] > TCMB_TTL:
                bid, ask, d = self._remember("tcmb", _fetch_tcmb)
                self._tcmb.update({"ts": now, "bid": bid, "ask": ask, "date": d})
            return dict(self._tcmb)

    def _get_frank_try(self, force=False):
        """ECB: {kod: (alış, satış)} — 1 birim kaç ₺ (orta kur ±%1 makas)."""
        self._need("ecb")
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
        tcmb_err = None
        if pairs is None and name != SRC_FRANK and self._has("tcmb"):
            try:
                t = self._get_tcmb(force)
                pairs = {k: (t["bid"][k], t["ask"][k]) for k in t["bid"]}
                used, date, fb = SRC_TCMB, f"bülten {t['date']}", name != SRC_TCMB
            except Exception as e:
                _write_log(f"TCMB alınamadı: {e}")
                tcmb_err = e
        if pairs is None and not self._has("ecb"):
            if tcmb_err is not None:
                raise tcmb_err
            raise ValueError("Döviz kaynağı yok — Ayarlar → Kaynaklar'dan ekleyin ya da "
                             "silinenleri geri getirin")
        if pairs is None:
            pairs, used, fb = self._get_frank_try(force), SRC_FRANK, name != SRC_FRANK
        return pairs, used, date, fb

    def _get_try_rates(self):
        """1 birim döviz kaç ₺ (bozdurma/alış), seçili döviz kaynağına göre."""
        pairs, *_ = self._fx_pairs(self.fx_src.currentText())
        return {k: v[0] for k, v in pairs.items()}

    def _get_crypto(self, force=False):
        """Kilitli önbellek: sayfa, portföy ve otomatik doldurma aynı veriyi paylaşır."""
        self._need("btcturk")
        with self._crypto_lock:
            c = self._ccache
            if force or c["data"] is None or time.time() - c["ts"] > CRYPTO_TTL:
                rows, src, fb = self._remember("crypto", _fetch_crypto)
                c.update({"ts": time.time(), "data": rows, "src": src, "fb": fb})
            return list(c["data"]), c["src"], c["fb"]

    def _get_binance(self):
        self._need("binance")
        return self._remember("binance", _fetch_binance)

    def _get_binance_coin(self, code):
        self._need("binance")
        return self._remember(f"binance:{code}", lambda: _fetch_binance_coin(code))

    def _debouncer(self, ms, fn):
        t = QTimer(self)
        t.setSingleShot(True)
        t.setInterval(ms)
        t.timeout.connect(fn)
        return t

    def _idle(self):
        """Pencere simge durumunda ya da tepside gizliyse: görünmeyen sayfa yenilenmez."""
        return self.isMinimized() or not self.isVisible()

    def closeEvent(self, e):
        if self._tray_close_event(e):
            _save_json(SETTINGS_FILE, self._settings)
            return
        if getattr(self, "_tray", None) is not None:
            self._tray.hide()
        self._settings["geometry"] = bytes(self.saveGeometry().toBase64()).decode()
        _save_json(SETTINGS_FILE, self._settings)
        _save_json(FAVS_FILE, sorted(self._favs))
        _save_json(PORT_FILE, self._port)
        if self._settings.get("offline_cache", True):
            with self._last_lock:
                _save_json(CACHE_FILE, dict(self._last))
        super().closeEvent(e)
        QApplication.instance().quit()
