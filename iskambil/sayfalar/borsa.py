"""Borsa sayfası."""

from iskambil.arayuz.bilesenler import Table, combo, label, search_box, table_panel, toolbar
from iskambil.sabitler import NO_SRC
from iskambil.yardimci import _fmt, _friendly_err, _pct


class BorsaSayfasi:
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
        if (self._page != "borsa" or self._idle()) and self._bdata:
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
