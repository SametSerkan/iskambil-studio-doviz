"""Kripto sayfası."""
import time

from iskambil.arayuz.bilesenler import Table, label, search_box, table_panel, toolbar
from iskambil.veri.kripto import CRYPTO_AUTO_MS, _cfmt, _compact
from iskambil.yardimci import _friendly_err, _pct


class KriptoSayfasi:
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
        if (self._page != "crypto" or self._idle()) and self._cdata \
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
