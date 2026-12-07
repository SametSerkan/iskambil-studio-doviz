"""Döviz sayfası."""

from iskambil.arayuz.bilesenler import (
    Segmented, Table, combo, label, line, search_box, table_panel, toolbar)
from iskambil.sabitler import CODES, FXV_CONV, FXV_UNIT, FX_BUILTIN, META, SETTINGS_FILE
from iskambil.veri.doviz import _conv_tcmb
from iskambil.yardimci import _dec, _fmt, _friendly_err, _parse_amount, _save_json


class DovizSayfasi:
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
