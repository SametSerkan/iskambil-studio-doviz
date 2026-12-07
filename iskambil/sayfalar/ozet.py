"""Özet (ana sayfa)."""
import datetime as dt
import time
from PySide6.QtWidgets import QGridLayout

from iskambil.arayuz.bilesenler import label
from iskambil.arayuz.tema import T
from iskambil.sabitler import DEMO
from iskambil.veri.doviz import _frank_get
from iskambil.veri.kripto import _cfmt
from iskambil.yardimci import _fmt, _pct, _signed_tr


class OzetSayfasi:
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
        if self._page == "home" and not self._idle():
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
