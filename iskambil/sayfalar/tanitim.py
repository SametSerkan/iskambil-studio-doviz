"""İlk açılış tanıtımı."""
from PySide6.QtCore import QRect, QSize, QTimer, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QDialog, QLabel, QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from iskambil.arayuz.tema import THEME_NAMES
from iskambil.arayuz.bilesenler import button, hbox, label
from iskambil.arayuz.tema import T, icon, logo_pixmap
from iskambil.sabitler import BRAND, SETTINGS_FILE
from iskambil.yardimci import _save_json


class Tanitim:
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
            b.clicked.connect(lambda _c=False, m=mode: self._theme != m and self._toggle_theme(m))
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
                  "Sağ tıkla grafik, “Portföye ekle” ve “Alarm kur” seçenekleri açılır.",
                  "Pencereyi kapatınca uygulama saatin yanındaki simgede çalışmaya ve "
                  "alarmları izlemeye devam eder.",
                  "F5 sayfayı yeniler · Ctrl+1…9 sayfalar arasında geçer · Ctrl+, ayarlar.",
                  ):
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
                self.s_theme.set(THEME_NAMES[self._theme])
            if want_link["on"]:
                QTimer.singleShot(150, lambda: self._add_link_dialog("gold"))

        nxt.clicked.connect(lambda: go(1))
        back.clicked.connect(lambda: go(-1))
        skip.clicked.connect(dlg.accept)
        dlg.finished.connect(finished)
        sync()
        self._ob_dlg, self._ob_stack = dlg, stack
        dlg.open()
