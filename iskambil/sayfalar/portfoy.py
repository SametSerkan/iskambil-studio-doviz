"""Portföy sayfası."""
import datetime as dt
import re
import time
import uuid
from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QDialogButtonBox, QFormLayout, QGridLayout, QHeaderView,
    QMenu, QMessageBox, QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from iskambil.arayuz.bilesenler import button, combo, hbox, label, line, panel, table_panel
from iskambil.arayuz.tema import QC, T, icon
from iskambil.veri.alarm import OPS
from iskambil.sabitler import (
    CODES, GOLD_BY_SHORT, GOLD_GRAM, GOLD_SHORT, KIND_NAMES, META, PORT_AUTO_MS, PORT_FILE,
    PORT_KINDS)
from iskambil.veri.kripto import CRYPTO_NAMES
from iskambil.yardimci import (
    _ago, _fmt, _fmt_date, _friendly_err, _parse_amount, _parse_date, _pct, _qty, _save_json,
    _signed_tr)


class PortfoySayfasi:
    # ═════════════════════════════════════════════════════════════════════════
    # Portföy
    # ═════════════════════════════════════════════════════════════════════════
    PORT_COLS = [("Tür", 96, "l"), ("Varlık", 200, "l"), ("Alış tarihi", 100, "c"),
                 ("Miktar", 80, "r"), ("Alış fiyatı ₺", 140, "r"), ("Güncel ₺", 135, "r"),
                 ("Değer ₺", 140, "r"), ("Kâr / zarar ₺", 130, "r"), ("K/Z %", 80, "r")]

    def _build_port(self, pg, lay):
        sums = QGridLayout()
        sums.setSpacing(14)
        self._sum = {}
        for i, (key, title) in enumerate([("value", "Toplam değer"), ("cost", "Toplam maliyet"),
                                          ("pl", "Kâr / zarar")]):
            card, lbls = self._stat_card(title, " ")
            lbls["chg"].hide()
            sums.addWidget(card, 0, i)
            sums.setColumnStretch(i, 1)
            self._sum[key] = lbls
        lay.addLayout(sums)

        form = panel()
        fl = QVBoxLayout(form)
        fl.setContentsMargins(14, 10, 14, 10)
        fl.setSpacing(8)
        r1 = hbox()
        r1.addWidget(label("Tür", "fieldLbl"))
        self.p_kind = combo(list(PORT_KINDS), 100)
        r1.addWidget(self.p_kind)
        r1.addSpacing(10)
        r1.addWidget(label("Varlık", "fieldLbl"))
        self.p_code = combo(CODES[1:], 130, editable=True)
        self.p_code.setCurrentText("USD")
        r1.addWidget(self.p_code)
        r1.addSpacing(10)
        r1.addWidget(label("Miktar", "fieldLbl"))
        self.p_qty = line(100, "örn. 2,5")
        r1.addWidget(self.p_qty)
        r1.addSpacing(10)
        r1.addWidget(label("Alış fiyatı ₺ (birim)", "fieldLbl"))
        self.p_cost = line(120)
        r1.addWidget(self.p_cost)
        cur = button("Güncel fiyat", None, "refresh")
        cur.setToolTip("Bugünkü satış fiyatını yaz")
        cur.clicked.connect(lambda: self._port_autofill())
        r1.addWidget(cur)
        r1.addStretch(1)
        fl.addLayout(r1)
        r2 = hbox()
        r2.addWidget(label("Alış tarihi", "fieldLbl"))
        self.p_date = line(110, "GG.AA.YYYY", dt.date.today().strftime("%d.%m.%Y"), "c")
        r2.addWidget(self.p_date)
        r2.addSpacing(10)
        add = button("Alım ekle", "primary", "plus")
        add.clicked.connect(lambda: self._port_add())
        r2.addWidget(add)
        r2.addSpacing(8)
        self.p_cost_lbl = label("", "hint")
        r2.addWidget(self.p_cost_lbl)
        r2.addStretch(1)
        dl = button("Seçiliyi sil", "danger", "trash", "down")
        dl.clicked.connect(self._port_del_selected)
        r2.addWidget(dl)
        fl.addLayout(r2)
        lay.addWidget(form)

        tree = QTreeWidget()
        tree.setColumnCount(len(self.PORT_COLS))
        tree.setHeaderLabels([c[0] for c in self.PORT_COLS])
        tree.setRootIsDecorated(True)
        tree.setUniformRowHeights(True)
        tree.setAlternatingRowColors(True)
        tree.setSelectionMode(QAbstractItemView.SingleSelection)
        tree.setIndentation(16)
        hh = tree.header()
        hh.setStretchLastSection(False)
        hh.setFixedHeight(36)
        for i, (_h, w, a) in enumerate(self.PORT_COLS):
            tree.setColumnWidth(i, w)
            hh.setSectionResizeMode(i, QHeaderView.Stretch if i == 1 else QHeaderView.Interactive)
            tree.headerItem().setTextAlignment(
                i, (Qt.AlignRight if a == "r" else Qt.AlignHCenter if a == "c" else Qt.AlignLeft)
                | Qt.AlignVCenter)
        tree.setStyleSheet("QTreeWidget::item { min-height: 32px; }")
        tree.setContextMenuPolicy(Qt.CustomContextMenu)
        tree.customContextMenuRequested.connect(self._port_menu)
        tree.itemDoubleClicked.connect(self._port_dbl)
        tree.itemExpanded.connect(lambda it: self._port_open.__setitem__(it.data(0, Qt.UserRole), True))
        tree.itemCollapsed.connect(lambda it: self._port_open.__setitem__(it.data(0, Qt.UserRole), False))
        QShortcut(QKeySequence(Qt.Key_Delete), tree, activated=self._port_del_selected)
        self.p_tree = tree
        lay.addWidget(table_panel(tree), 1)
        lay.addLayout(self._port_tools())

        self._pfill_dbt = self._debouncer(600, self._port_autofill_now)
        self._pcost_dbt = self._debouncer(800, self._port_autofill_now)
        self.p_kind.currentTextChanged.connect(lambda _t: self._on_port_kind())
        self.p_code.activated.connect(lambda _i: self._port_autofill())
        self.p_code.lineEdit().textEdited.connect(lambda _t: self._port_autofill(delay=True))
        self.p_cost.textEdited.connect(lambda _t: self._on_pcost_typed())
        self._upd_port_table()

    @staticmethod
    def _pkey(it):
        return f"{it['kind']}:{it['code']}"

    def _port_name(self, it):
        k, c = it["kind"], it["code"]
        if k == "fx":
            return f"{c} · {META.get(c, {}).get('name', '')}"
        if k == "gold":
            return f"{GOLD_SHORT.get(c, c)} Altın"
        if k == "crypto":
            nm = CRYPTO_NAMES.get(c, "")
            return f"{c}" + (f" · {nm}" if nm else "")
        return f"{c} (hisse)"

    def _on_port_kind(self):
        kind = PORT_KINDS[self.p_kind.currentText()]
        self._set_combo_values(self.p_code, self._chart_values(kind),
                               {"fx": "USD", "gold": "Çeyrek", "borsa": "",
                                "crypto": "BTC"}[kind])
        self._port_autofill()

    def _stock_price_try(self, code, rates=None):
        """Hisse fiyatı (₺): önce seçili, sonra diğer borsa kaynaklarında aranır."""
        sel = self._src_by_label(self.b_src.currentText())
        order = ([sel] if sel else []) + [s for s in self._srcs("borsa") if s is not sel]
        if not order:
            raise ValueError("Borsa kaynağı eklenmedi (Ayarlar → Kaynaklar)")
        for s in order:
            try:
                r = next((x for x in self._get_src(s) if x["code"] == code), None)
            except Exception:
                continue
            if r:
                if s.curr == "TRY":
                    return r["last"]
                rates = rates or self._get_try_rates()
                if s.curr in rates:
                    return r["last"] * rates[s.curr]
        raise ValueError(f"{code} borsa kaynaklarında bulunamadı")

    def _buy_price_try(self, kind, code):
        """1 birimin bugün SATIN ALMA (satış) fiyatı, ₺ cinsinden."""
        if kind == "fx":
            pairs, *_ = self._fx_pairs(self.fx_src.currentText())
            if code not in pairs:
                raise ValueError(f"{code} kaynakta yok")
            return pairs[code][1]
        if kind == "gold":
            src = self._src_by_label(self.g_src.currentText())
            if src is None:
                raise ValueError("Altın kaynağı eklenmedi")
            return self._gold_unit_prices(self._get_src(src))[code][1]
        if kind == "crypto":
            r = next((x for x in self._get_crypto()[0] if x["code"] == code), None)
            if not r:
                raise ValueError(f"{code} BtcTurk'te TL ile işlem görmüyor")
            return r["ask"]
        return self._stock_price_try(code)

    @staticmethod
    def _port_code(kind, raw):
        """Formdaki varlık metnini kayıt koduna çevirir; geçersizse None."""
        raw = (raw or "").strip()
        if kind == "gold":
            code = GOLD_BY_SHORT.get(raw.capitalize(), GOLD_BY_SHORT.get(raw, raw.lower()))
            return code if code in GOLD_GRAM else None
        code = raw.upper()
        if kind == "fx":
            return code if code in CODES[1:] else None
        if kind == "crypto":
            return code if re.fullmatch(r"[A-Z0-9]{1,12}", code or "") else None
        return code if re.fullmatch(r"[A-Z0-9.\-^=]{1,15}", code or "") else None

    # ── Birim maliyeti otomatik doldurma ──
    def _on_pcost_typed(self):
        # Kutuyu elle değiştirdiyse dokunma; tamamen sildiyse yeniden doldur.
        if self.p_cost.text().strip():
            self._pcost_manual = True
            self._pfill_dbt.stop()
            self._pcost_dbt.stop()
            self._req["pfill"] = self._req.get("pfill", 0) + 1
            self.p_cost_lbl.setText("Yazdığınız alış fiyatı kullanılacak")
        else:
            self._pcost_manual = False
            self._pcost_dbt.start()

    def _port_autofill(self, delay=False):
        self._pcost_manual = False
        if delay:
            self._pfill_dbt.start()
        else:
            self._pfill_dbt.stop()
            QTimer.singleShot(50, self._port_autofill_now)

    def _port_autofill_now(self):
        kind = PORT_KINDS[self.p_kind.currentText()]
        code = self._port_code(kind, self.p_code.currentText())
        self._req["pfill"] = self._req.get("pfill", 0) + 1
        rid = self._req["pfill"]
        self.p_cost.setText("")
        if not code:
            self.p_cost_lbl.setText("")
            return
        self.p_cost_lbl.setText("Güncel fiyat alınıyor…")

        def work():
            try:
                px = self._buy_price_try(kind, code)
                self._ui(lambda: self._got_autofill(rid, px, ""))
            except Exception as e:
                err = str(e)
                self._ui(lambda: self._got_autofill(rid, None, err))

        self._bg(work)

    def _got_autofill(self, rid, px, err):
        if rid != self._req.get("pfill") or self._pcost_manual:
            return
        if px is None:
            self.p_cost_lbl.setText("⚠ Güncel fiyat alınamadı — alış fiyatını kendiniz yazın")
            return
        self.p_cost.setText(_fmt(px, 4 if px < 10 else 2))
        self.p_cost_lbl.setText("Bugünkü satış fiyatı yazıldı · aldığınız fiyatı yazabilirsiniz")

    def _warn(self, text):
        QMessageBox.warning(self, "Portföy", text)

    def _port_add(self):
        kind = PORT_KINDS[self.p_kind.currentText()]
        code = self._port_code(kind, self.p_code.currentText())
        if code is None:
            self._warn({"gold": "Geçerli bir altın türü seçin.",
                        "fx": "Listeden bir para birimi seçin.",
                        "crypto": "Coin kodunu yazın (örn. BTC, ETH)."}.get(
                kind, "Hisse kodunu yazın (örn. THYAO, AAPL)."))
            return
        qty = _parse_amount(self.p_qty.text())
        if qty is None:
            self._warn("Miktarı girin (örn. 2 veya 0,5).")
            return
        cost_txt = self.p_cost.text().strip()
        cost = _parse_amount(cost_txt) if cost_txt else None
        if cost_txt and cost is None:
            self._warn("Alış fiyatı geçerli bir sayı olmalı.")
            return
        bdate = _parse_date(self.p_date.text())
        if bdate is None:
            self._warn("Alış tarihini GG.AA.YYYY biçiminde yazın (örn. 15.11.2026).")
            return
        it = {"id": uuid.uuid4().hex[:10], "kind": kind, "code": code, "qty": qty,
              "cost": cost, "date": bdate.isoformat(), "added": dt.date.today().isoformat()}
        self._port.append(it)
        _save_json(PORT_FILE, self._port)
        self.p_qty.setText("")
        if not self.p_date.text().strip():
            self.p_date.setText(dt.date.today().strftime("%d.%m.%Y"))
        self._upd_port_table()
        self._refresh_port(force=True)
        self._port_autofill()        # aynı varlıktan bir daha eklemek için tazele

    def _port_selected(self):
        it = self.p_tree.currentItem()
        return it.data(0, Qt.UserRole) if it else None

    def _port_del_selected(self, sel=None):
        sel = sel or self._port_selected()
        if not sel:
            return
        ask = lambda t: QMessageBox.question(self, "Portföy", t) == QMessageBox.Yes  # noqa
        if sel.startswith("g:"):
            _g, kind, code = sel.split(":", 2)
            lots = [x for x in self._port if x["kind"] == kind and x["code"] == code]
            if lots and ask(f"{self._port_name(lots[0])} — {len(lots)} alımın hepsi silinsin mi?"):
                ids = {x["id"] for x in lots}
                self._port = [x for x in self._port if x["id"] not in ids]
                _save_json(PORT_FILE, self._port)
                self._upd_port_table()
            return
        it = next((x for x in self._port if x["id"] == sel), None)
        if it and ask(f"{self._port_name(it)} — {_fmt_date(it)} tarihli alım silinsin mi?"):
            self._port = [x for x in self._port if x["id"] != sel]
            _save_json(PORT_FILE, self._port)
            self._upd_port_table()

    def _port_dbl(self, item, _col):
        iid = item.data(0, Qt.UserRole)
        if iid and not iid.startswith("g:"):
            self._port_edit(iid)

    def _port_edit(self, lot_id):
        """Bir alımın miktarını, alış fiyatını ve tarihini düzenle."""
        it = next((x for x in self._port if x["id"] == lot_id), None)
        if not it:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Alımı düzenle")
        dlg.setMinimumWidth(380)
        v = QVBoxLayout(dlg)
        v.setContentsMargins(22, 18, 22, 16)
        v.setSpacing(12)
        v.addWidget(label(self._port_name(it), "chartTitle"))
        form = QFormLayout()
        form.setSpacing(10)
        cost = it.get("cost")
        qe = line(None, "", _qty(float(it.get("qty") or 0)))
        ce = line(None, "", _fmt(cost, 4 if cost < 10 else 2) if cost else "")
        de = line(None, "GG.AA.YYYY", _fmt_date(it))
        form.addRow(label("Miktar", "fieldLbl"), qe)
        form.addRow(label("Alış fiyatı ₺ (birim)", "fieldLbl"), ce)
        form.addRow(label("Alış tarihi", "fieldLbl"), de)
        v.addLayout(form)
        msg = label("", "hint")
        msg.setStyleSheet(f"color: {T['down']};")
        v.addWidget(msg)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Save).setText("Kaydet")
        bb.button(QDialogButtonBox.Save).setObjectName("primary")
        bb.button(QDialogButtonBox.Cancel).setText("İptal")
        v.addWidget(bb)

        def save():
            q = _parse_amount(qe.text())
            ctext = ce.text().strip()
            c = _parse_amount(ctext) if ctext else None
            d = _parse_date(de.text())
            if q is None:
                msg.setText("Miktar geçerli bir sayı olmalı")
                return
            if ctext and c is None:
                msg.setText("Alış fiyatı geçerli bir sayı olmalı")
                return
            if d is None:
                msg.setText("Tarih GG.AA.YYYY biçiminde olmalı")
                return
            it.update({"qty": q, "cost": c, "date": d.isoformat()})
            _save_json(PORT_FILE, self._port)
            dlg.accept()
            self._upd_port_table()
            if c is None:
                self._refresh_port(force=True)

        bb.accepted.connect(save)
        bb.rejected.connect(dlg.reject)
        ce.setFocus()
        self._port_edit_win = dlg
        dlg.open()

    def _refresh_port(self, force=False):
        items = list(self._port)
        self._port_last = time.time()
        self._schedule("port", self._auto_on and PORT_AUTO_MS, self._auto_port)
        if not items:
            self._upd_port_table()
            return
        self._req["port"] += 1
        rid = self._req["port"]
        gsrc = self._src_by_label(self.g_src.currentText())

        def work():
            px, errs = {}, []
            kinds = {it["kind"] for it in items}
            rates = gold = None
            if kinds & {"fx", "borsa"}:
                try:
                    rates = self._get_try_rates()
                except Exception as e:
                    errs.append(f"kur: {_friendly_err(e)}")
            if "gold" in kinds:
                if gsrc is None:
                    errs.append("altın kaynağı eklenmedi")
                else:
                    try:
                        gold = self._gold_unit_prices(self._get_src(gsrc))
                    except Exception as e:
                        errs.append(f"altın: {_friendly_err(e)}")
            crypto = {}
            if "crypto" in kinds:
                try:
                    crypto = {r["code"]: r["bid"] for r in self._get_crypto()[0]}
                except Exception as e:
                    errs.append(f"kripto: {_friendly_err(e)}")
            for it in items:
                k, c, key = it["kind"], it["code"], self._pkey(it)
                if key in px:
                    continue
                if k == "fx" and rates and c in rates:
                    px[key] = rates[c]
                elif k == "gold" and gold and c in gold:
                    px[key] = gold[c][0]
                elif k == "crypto" and c in crypto:
                    px[key] = crypto[c]
                elif k == "borsa":
                    try:
                        px[key] = self._stock_price_try(c, rates)
                    except Exception as e:
                        errs.append(str(e))
            err = "; ".join(dict.fromkeys(errs[:3]))
            self._ui(lambda: self._got_port(rid, px, err))

        self._bg(work)

    def _auto_port(self):
        # Tepside beklerken de günde bir kez fiyat alınır ki değer geçmişi boşluksuz olsun
        if ((self._page in ("port", "analiz", "birikim") and not self._idle())
                or dt.date.today().isoformat() not in self._history):
            self._refresh_port(force=True)
        else:
            self._schedule("port", self._auto_on and PORT_AUTO_MS, self._auto_port)

    def _got_port(self, rid, px, err):
        if rid != self._req["port"]:
            return
        self._port_px.update(px)
        self._port_err = err
        self._port_ts = time.strftime("%H:%M")
        changed = False
        for it in self._port:   # maliyeti boş bırakılan kayıt: ilk fiyatı maliyet say
            if it.get("cost") is None and self._pkey(it) in px:
                it["cost"] = px[self._pkey(it)]
                changed = True
        if changed:
            _save_json(PORT_FILE, self._port)
        self._record_history(px)
        self._upd_port_table()

    def _port_item(self, parent, iid, values, kind="row", pl=None):
        it = QTreeWidgetItem(values)
        it.setData(0, Qt.UserRole, iid)
        for i, (_h, _w, a) in enumerate(self.PORT_COLS):
            it.setTextAlignment(i, (Qt.AlignRight if a == "r" else Qt.AlignHCenter if a == "c"
                                    else Qt.AlignLeft) | Qt.AlignVCenter)
        if kind == "grp":
            f = it.font(0)
            f.setBold(True)
            for i in range(len(values)):
                it.setFont(i, f)
        elif kind == "lot":
            for i in range(len(values)):
                it.setForeground(i, QC("mid"))
        if pl:
            for i in (7, 8):
                it.setForeground(i, QC("up" if pl > 0 else "down"))
        (parent.addChild(it) if isinstance(parent, QTreeWidgetItem)
         else self.p_tree.addTopLevelItem(it))
        return it

    def _mark_port_alarms(self):
        """Varlığın adının yanına zil koyar: sarı = alarm bekliyor, yeşil = alarm çaldı.
        Üzerine gelince koşullar görünür."""
        alarms = {}
        for a in getattr(self, "_alarms", []):
            if a.get("active") or a.get("fired_at"):
                alarms.setdefault(f"{a['kind']}:{a['code']}", []).append(a)
        for i in range(self.p_tree.topLevelItemCount()):
            item = self.p_tree.topLevelItem(i)
            lines, fired = [], False
            for a in alarms.get(item.data(1, Qt.UserRole), []):
                v = a["value"]
                text = f"{_fmt(v, 4 if v < 10 else 2)} ₺ {OPS[a['op']]}"
                # "Bir kez" alarmı yeniden açılmışsa yine bekliyor sayılır
                if a.get("fired_at") and (a.get("repeat") or not a.get("active")):
                    fired = True
                    lines.append(f"Çaldı ({_ago(a['fired_at'])}): {text}")
                else:
                    lines.append(f"Alarm: {text}")
            item.setIcon(1, icon("bell", "up" if fired else "gold", 15) if lines else QIcon())
            item.setToolTip(1, "\n".join(lines))

    def _upd_port_table(self):
        """Aynı varlığın alımları tek bir TOPLAM satırının altında listelenir:
        toplam miktar, ortalama alış fiyatı, toplam değer ve kâr/zarar."""
        sel = self._port_selected()
        tree = self.p_tree
        tree.setUpdatesEnabled(False)
        tree.clear()
        tv = tc = 0.0
        priced = 0
        groups = {}
        for it in self._port:
            groups.setdefault((it["kind"], it["code"]), []).append(it)

        def calc(lots, price):
            qty = sum(float(x.get("qty") or 0) for x in lots)
            with_cost = [x for x in lots if x.get("cost")]
            cq = sum(float(x["qty"]) for x in with_cost)
            cst = sum(float(x["qty"]) * x["cost"] for x in with_cost) if with_cost else None
            avg = cst / cq if cq else None
            if price is None:
                return qty, avg, None, None, None, cst
            val = qty * price
            pl = (cq * price - cst) if cst is not None else None   # yalnız fiyatı bilinenler
            plp = pl / cst * 100 if cst else None
            return qty, avg, val, pl, plp, cst

        def money(v):
            return _fmt(v, 2) if v is not None else "…"

        target = None
        for (kind, code), lots in groups.items():
            lots.sort(key=lambda x: x.get("date") or x.get("added") or "")
            price = self._port_px.get(f"{kind}:{code}")
            qty, avg, val, pl, plp, cst = calc(lots, price)
            if val is not None:
                tv += val
                if cst is not None:
                    tc += cst
                priced += len(lots)
            name = self._port_name(lots[0])
            pl_s = _signed_tr(pl) if val is not None else "…"
            plp_s = (_pct(plp) if plp is not None else "—") if val is not None else "…"
            if len(lots) == 1:
                it = lots[0]
                item = self._port_item(tree, it["id"], [
                    KIND_NAMES[kind], name, _fmt_date(it), _qty(qty),
                    _fmt(it["cost"], 2) if it.get("cost") else "—",
                    money(price), money(val), pl_s, plp_s], pl=pl)
                item.setData(1, Qt.UserRole, f"{kind}:{code}")
                if it["id"] == sel:
                    target = item
                continue
            gid = f"g:{kind}:{code}"
            g = self._port_item(tree, gid, [
                KIND_NAMES[kind], f"{name}  ·  {len(lots)} alım", "Toplam", _qty(qty),
                f"ort. {_fmt(avg, 2)}" if avg else "—", money(price), money(val),
                pl_s, plp_s], "grp", pl)
            g.setData(1, Qt.UserRole, f"{kind}:{code}")
            if gid == sel:
                target = g
            for it in lots:
                lq, _la, lval, lpl, lplp, _c = calc([it], price)
                li = self._port_item(g, it["id"], [
                    "", "alım", _fmt_date(it), _qty(lq),
                    _fmt(it["cost"], 2) if it.get("cost") else "—", money(price),
                    money(lval), _signed_tr(lpl) if lval is not None else "…",
                    (_pct(lplp) if lplp is not None else "—") if lval is not None else "…"],
                    "lot", lpl)
                if it["id"] == sel:
                    target = li
            g.setExpanded(self._port_open.get(gid, True))
        self._mark_port_alarms()
        if target:
            tree.setCurrentItem(target)
        tree.setUpdatesEnabled(True)

        n = len(self._port)
        self._port_tot = (tv, tc, priced, n)
        self._upd_home_card("port")     # başka sayfadayken de güncel kalsın
        S = self._sum
        if not n:
            for key in S:
                S[key]["val"].setText("—")
                S[key]["val"].setStyleSheet("")
                S[key]["src"].setText("Portföy boş")
        elif not priced:                      # hiç fiyat yokken 0 ₺ yazma
            for key in S:
                S[key]["val"].setText("…")
                S[key]["val"].setStyleSheet("")
                S[key]["src"].setText("Fiyatlar bekleniyor")
        else:
            pl = tv - tc
            nv = len({(x["kind"], x["code"]) for x in self._port})
            S["value"]["val"].setText(f"{_fmt(tv, 2)} ₺")
            S["value"]["src"].setText(f"{nv} varlık · {n} alım · {priced}/{n} fiyatlandı")
            S["cost"]["val"].setText(f"{_fmt(tc, 2)} ₺")
            S["cost"]["src"].setText("girilen alış fiyatlarıyla")
            S["pl"]["val"].setText(f"{_signed_tr(pl)} ₺")
            S["pl"]["val"].setStyleSheet(f"color: {T['up' if pl >= 0 else 'down']};")
            S["pl"]["src"].setText(f"{_pct(pl / tc * 100)} toplam getiri" if tc else " ")
        if self._page == "analiz":
            self._upd_analiz()
        self._upd_birikim()     # sayfa açık olmasa da hedef bildirimi gelebilsin
        self._upd_stat()

    def _port_menu(self, pos):
        item = self.p_tree.itemAt(pos)
        if not item:
            return
        self.p_tree.setCurrentItem(item)
        code = item.data(0, Qt.UserRole)
        gpos = self.p_tree.viewport().mapToGlobal(pos)
        m = QMenu(self)
        if code.startswith("g:"):
            _g, gk, gc = code.split(":", 2)
            m.addAction(icon("plus"), "Bu varlıktan yeni alım ekle",
                        lambda: self._prefill_port(gk, gc))
            m.addAction(icon("chart"), "Grafikte göster", lambda: self.open_chart(gk, gc))
            m.addAction(icon("bell"), "Alarm kur…", lambda: self._prefill_alarm(gk, gc))
            m.addAction(icon("down"), "Sat…", lambda: self._sell_dialog(gk, gc))
            m.addSeparator()
            m.addAction(icon("trash", "down"), "Tüm alımları sil",
                        lambda: self._port_del_selected(code))
        else:
            it = next((x for x in self._port if x["id"] == code), None)
            if not it:
                return
            pk, pc = it["kind"], it["code"]
            m.addAction(icon("edit"), "Düzenle (miktar, alış fiyatı, tarih)…",
                        lambda: self._port_edit(it["id"]))
            m.addAction(icon("plus"), "Bu varlıktan yeni alım ekle",
                        lambda: self._prefill_port(pk, pc))
            m.addAction(icon("chart"), "Grafikte göster", lambda: self.open_chart(pk, pc))
            m.addAction(icon("bell"), "Alarm kur…", lambda: self._prefill_alarm(pk, pc))
            m.addAction(icon("down"), "Bu alımdan sat…",
                        lambda: self._sell_dialog(pk, pc, it["id"]))
            m.addSeparator()
            m.addAction(icon("trash", "down"), "Bu alımı sil", lambda: self._port_del_selected(code))
        m.exec(gpos)

    def _prefill_port(self, kind, code):
        self.p_kind.blockSignals(True)
        self.p_kind.setCurrentText(KIND_NAMES[kind])
        self.p_kind.blockSignals(False)
        self._set_combo_values(self.p_code, self._chart_values(kind),
                               GOLD_SHORT.get(code, code) if kind == "gold" else code)
        self._show("port")
        self._port_autofill()
        self.p_qty.setFocus()
