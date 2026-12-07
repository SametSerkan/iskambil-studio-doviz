"""Sistem tepsisi (saatin yanındaki simge): pencere kapanınca arka planda çalışma,
fiyat özeti ipucu ve alarm bildirimleri."""
import time

from PySide6.QtCore import QTimer
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from iskambil.arayuz.tema import icon, logo_icon
from iskambil.sabitler import BRAND, SETTINGS_FILE
from iskambil.veri.kripto import _compact
from iskambil.yardimci import _fmt, _save_json


class TepsiOzelligi:

    def _tray_on(self):
        return bool(self._settings.get("tray", True)) and QSystemTrayIcon.isSystemTrayAvailable()

    def _setup_tray(self):
        self._tray = None
        self._tray_prices = {}
        self._quitting = False
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        tray = QSystemTrayIcon(logo_icon(), self)
        tray.setToolTip(BRAND)
        m = QMenu(self)
        show = QAction(f"{BRAND}'yu göster", m)
        f = show.font()
        f.setBold(True)
        show.setFont(f)
        show.triggered.connect(self._tray_show)
        m.addAction(show)
        m.addSeparator()
        m.addAction(icon("bell"), "Alarmlar", lambda: self._tray_show("alarm"))
        m.addAction(icon("set"), "Ayarlar", lambda: self._tray_show("set"))
        m.addSeparator()
        m.addAction(icon("x"), "Çıkış", self._quit_app)
        tray.setContextMenu(m)
        tray.activated.connect(self._tray_clicked)
        tray.messageClicked.connect(lambda: self._tray_show("alarm"))
        self._tray_menu = m
        self._tray = tray
        tray.setVisible(self._tray_on())

    def _tray_clicked(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            if self.isVisible() and not self.isMinimized() and self.isActiveWindow():
                self.hide()
            else:
                self._tray_show()

    def _tray_show(self, page=None):
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()
        if page:
            self._show(page)
        elif time.time() - self._home_ts > 30 and self._page == "home":
            self._refresh_home()

    def _quit_app(self):
        self._quitting = True
        self.close()
        QApplication.instance().quit()

    def _set_tray_enabled(self, on):
        self._settings["tray"] = bool(on)
        _save_json(SETTINGS_FILE, self._settings)
        if self._tray is not None:
            self._tray.setVisible(self._tray_on())
            if on:
                QTimer.singleShot(200, self._check_alarms)

    def _upd_tray(self):
        tray = getattr(self, "_tray", None)
        if tray is None:
            return
        p = self._tray_prices

        def m(k, d=2):
            v = p.get(k)
            return "—" if v is None else _fmt(v, d)
        lines = [BRAND, f"Dolar {m(('fx', 'USD'))} ₺ · Euro {m(('fx', 'EUR'))} ₺"]
        extra = []
        if ("gold", "gram") in p:
            extra.append(f"Gram {m(('gold', 'gram'), 0)} ₺")
        if p.get(("crypto", "BTC")):
            extra.append(f"BTC {_compact(p[('crypto', 'BTC')])} ₺")
        if extra:
            lines.append(" · ".join(extra))
        n = sum(1 for a in getattr(self, "_alarms", []) if a.get("active"))
        if n:
            lines.append(f"{n} alarm etkin")
        tray.setToolTip("\n".join(lines)[:127])     # Windows ipucu sınırı 128 karakter

    def _tray_close_event(self, e):
        """Pencere kapatılırken: tepsi açıksa gizle (uygulama çalışmaya devam eder).
        True dönerse kapanış iptal edilmiştir."""
        if self._quitting or not self._tray_on() or self._tray is None:
            return False
        e.ignore()
        self.hide()
        if not self._settings.get("tray_hint_shown"):
            self._settings["tray_hint_shown"] = True
            _save_json(SETTINGS_FILE, self._settings)
            self._tray.showMessage(
                f"{BRAND} çalışmaya devam ediyor",
                "Fiyatlar ve alarmlar arka planda izleniyor. Tamamen kapatmak için bu simgeye "
                "sağ tıklayıp “Çıkış”ı seçin. (Ayarlar'dan kapatılabilir.)",
                QSystemTrayIcon.Information, 12000)
        return True

