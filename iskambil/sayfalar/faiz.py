"""Faiz hesaplayıcı."""
import re
from PySide6.QtWidgets import QGridLayout, QVBoxLayout

from iskambil.arayuz.bilesenler import Table, combo, label, line, panel, table_panel
from iskambil.arayuz.tema import T
from iskambil.veri.faiz import FAIZ_TERMS, _deposit_calc
from iskambil.yardimci import _fmt, _num_tr, _parse_amount


class FaizSayfasi:
    # ═════════════════════════════════════════════════════════════════════════
    # Faiz (mevduat getirisi hesaplayıcı)
    # ═════════════════════════════════════════════════════════════════════════
    def _build_faiz(self, pg, lay):
        form = panel()
        fv = QVBoxLayout(form)
        fv.setContentsMargins(16, 12, 16, 12)
        fv.setSpacing(8)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(4)
        for i, t in enumerate(("Anapara (₺)", "Yıllık faiz oranı (%)", "Vade (gün)",
                               "Stopaj (%)")):
            grid.addWidget(label(t, "formLbl"), 0, i)
            grid.setColumnStretch(i, 1)
        st = self._settings.get("faiz_calc") or {}
        self.f_amt = line(None, "örn. 100.000", st.get("amt", "100.000"), name="bigInput")
        self.f_rate = line(None, "örn. 42,5", st.get("rate", ""), name="bigInput")
        self.f_days = combo([str(d) for d in FAIZ_TERMS], editable=True)
        self.f_days.setObjectName("bigInput")
        self.f_days.setCurrentText(str(st.get("days", 32)))
        self.f_stop = line(None, "otomatik", st.get("stop", ""), name="bigInput")
        self.f_stop.setToolTip("Boş bırakılırsa vadeye göre güncel TL mevduat stopajı kullanılır")
        for i, w in enumerate((self.f_amt, self.f_rate, self.f_days, self.f_stop)):
            grid.addWidget(w, 1, i)
        fv.addLayout(grid)
        fv.addWidget(label("Faiz oranını bankanızdan ya da bankanın sitesinden öğrenip yazın. "
                           "Stopaj kutusu boşsa vadeye göre TL mevduat stopajı "
                           "(6 aya kadar %17,5 · 1 yıla kadar %15 · daha uzun %10) uygulanır; "
                           "oranlar değişirse kutuya elle yazabilirsiniz.", "note", wrap=True))
        lay.addWidget(form)

        sums = QGridLayout()
        sums.setSpacing(14)
        self._fsum = {}
        for i, (key, title) in enumerate([("gross", "Brüt faiz"), ("tax", "Stopaj kesintisi"),
                                          ("net", "Net kazanç"), ("total", "Vade sonu tutar")]):
            card, lbls = self._stat_card(title, " ", compact=True)
            lbls["chg"].hide()
            lbls["sub"].hide()
            lbls["val"].setStyleSheet("font-size: 18px;")
            sums.addWidget(card, 0, i)
            sums.setColumnStretch(i, 1)
            self._fsum[key] = lbls
        lay.addLayout(sums)

        lay.addWidget(label("Aynı oranla farklı vadeler", "formLbl"))
        self.f_table = Table([("Vade", 110, "l", False), ("Stopaj", 90, "r", False),
                              ("Brüt faiz", 150, "r", True), ("Net kazanç", 150, "r", True),
                              ("Vade sonu", 160, "r", True),
                              ("Yıllık net getiri", 140, "r", False)], sortable=False)
        lay.addWidget(table_panel(self.f_table), 1)

        for w in (self.f_amt, self.f_rate, self.f_stop):
            w.textEdited.connect(lambda _t: self._upd_faiz_calc())
        self.f_days.currentTextChanged.connect(lambda _t: self._upd_faiz_calc())
        self._upd_faiz_calc()

    def _faiz_refresh(self):
        self._upd_faiz_calc()

    def _faiz_stat(self):
        return "Faiz oranını bankanızdan öğrenip yazın; net getiri stopaj düşülerek hesaplanır"

    def _upd_faiz_calc(self):
        if not hasattr(self, "_fsum"):
            return
        amt = _parse_amount(self.f_amt.text())
        rate = _parse_amount(self.f_rate.text())
        raw = re.sub(r"\D", "", self.f_days.currentText())
        days = int(raw) if raw else 0
        stop_txt = self.f_stop.text().strip()
        stop = _num_tr(stop_txt) if stop_txt else None
        if stop_txt in ("0", "0,0", "0.0"):
            stop = 0.0
        self._settings["faiz_calc"] = {"amt": self.f_amt.text(), "rate": self.f_rate.text(),
                                       "days": days or 32, "stop": stop_txt}

        def put(key, val, sub, color=None):
            L = self._fsum[key]
            L["val"].setText(val)
            L["val"].setStyleSheet(f"font-size: 18px; color: {T[color or 'txt']};")
            L["src"].setText(sub)

        if not amt or not rate or not (1 <= days <= 3650):
            for k in self._fsum:
                put(k, "—", "anapara, oran ve vade girin" if k == "gross" else " ")
            self.f_table.set_rows([])
            return
        c = _deposit_calc(amt, rate, days, stop)
        put("gross", f"{_fmt(c['gross'], 2)} ₺", f"%{_fmt(rate, 2)} · {days} gün")
        put("tax", f"{_fmt(c['tax'], 2)} ₺", f"stopaj %{_fmt(c['stopaj'], 1)}"
            + ("" if stop is not None else " (otomatik)"), "down")
        put("net", f"{_fmt(c['net'], 2)} ₺", f"aylık ortalama {_fmt(c['net'] / days * 30, 2)} ₺",
            "up")
        put("total", f"{_fmt(c['total'], 2)} ₺", f"{_fmt(amt, 0)} ₺ anapara")
        rows = []
        for d in sorted(set(FAIZ_TERMS + [days])):
            x = _deposit_calc(amt, rate, d, stop)
            rows.append({"id": str(d), "cells": [
                f"{d} gün", f"%{_fmt(x['stopaj'], 1)}", f"{_fmt(x['gross'], 2)} ₺",
                f"{_fmt(x['net'], 2)} ₺", f"{_fmt(x['total'], 2)} ₺",
                f"%{_fmt(x['net'] / amt * 36500 / d, 2)}"],
                "bold": d == days, "bg": "primary_lt" if d == days else None,
                "fg": {3: "up"}})
        self.f_table.set_rows(rows)
