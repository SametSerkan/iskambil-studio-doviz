"""Sağ tık menüsü ve Favoriler sayfası."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QMenu, QMessageBox, QScrollArea, QToolButton, QVBoxLayout, QWidget)

from iskambil.arayuz.bilesenler import button, hbox, label, toolbar
from iskambil.arayuz.tema import T, icon
from iskambil.sabitler import CH_LABELS, FAVS_FILE
from iskambil.yardimci import _save_json


class FavorilerSayfasi:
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
            on_home = f"{kind}:{code}" in self._extra_keys()
            m.addAction(icon("home"), "Özetten çıkar" if on_home else "Özete ekle",
                        lambda: self._toggle_home_extra(f"{kind}:{code}"))
            if kind in CH_LABELS:
                m.addAction(icon("chart"), "Grafikte göster", lambda: self.open_chart(kind, code))
            m.addAction(icon("port"), "Portföye ekle…", lambda: self._prefill_port(kind, code))
            m.addAction(icon("bell"), "Alarm kur…", lambda: self._prefill_alarm(kind, code))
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
        self._upd_extra_cards()          # tablolar yenilenince özetteki ek kartlar da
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
