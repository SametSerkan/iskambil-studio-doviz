"""Altın sayfası."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QVBoxLayout

from iskambil.arayuz.bilesenler import (
    Table, button, combo, hbox, label, line, panel, table_panel, toolbar)
from iskambil.sabitler import (
    BRAND, GOLD_BY_SHORT, GOLD_GRAM, GOLD_ITEMS, GOLD_KEYS, GOLD_SHORT, NO_SRC)
from iskambil.yardimci import _fmt, _friendly_err, _parse_amount


class AltinSayfasi:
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
        more = button("Kaynakları aç", None, "src")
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
        self._note_gold(src, self._gold_unit_prices(data))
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
