"""Portföy → Birikim: hedefler ve Özet'teki hedef kartları."""
import datetime as dt
import time
import uuid

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QFormLayout, QFrame, QMenu, QMessageBox,
    QProgressBar, QScrollArea, QSystemTrayIcon, QVBoxLayout, QWidget)

from iskambil.arayuz.bilesenler import button, combo, hbox, label, line, panel
from iskambil.arayuz.tema import T, icon
from iskambil.sabitler import BRAND, GOAL_FILE, GOLD_SHORT, PORT_KINDS
from iskambil.veri.birikim import clean_list, goal_key, held, monthly_needed
from iskambil.yardimci import _fmt, _load_json, _parse_amount, _parse_date, _qty, _save_json

TL_GOAL = "TL (tüm portföy)"


def _tl(v):
    return f"{_fmt(v, 0)} ₺"


def _amount(kind, code, qty):
    """'10 çeyrek altın', '5.000 EUR', '20 adet VOO'; tür yoksa '500.000 ₺'"""
    if not kind:
        return _tl(qty)
    if kind == "gold":
        name = "gram" if code == "gram" else GOLD_SHORT.get(code, code).lower()
        return f"{_qty(qty)} {name} altın"
    return f"{_qty(qty)} adet {code}" if kind == "borsa" else f"{_qty(qty)} {code}"


def _bar():
    bar = QProgressBar()
    bar.setRange(0, 1000)
    bar.setTextVisible(False)
    bar.setFixedHeight(10)
    return bar


def _fill(bar, ratio, done):
    bar.setStyleSheet(f"QProgressBar {{ background: {T['border']}; border: none; "
                      f"border-radius: 5px; }} QProgressBar::chunk {{ background: "
                      f"{T['up' if done else 'primary']}; border-radius: 5px; }}")
    bar.setValue(int(max(0.0, min(1.0, ratio)) * 1000))


class BirikimSayfasi:
    _goal_px_busy = frozenset()

    def _load_goal(self):
        self._goals = clean_list(_load_json(GOAL_FILE, {}))
        self._goal_px = {}              # varlık → (1 birimin ₺ fiyatı, alındığı an)

    def _save_goal(self):
        _save_json(GOAL_FILE, {"hedefler": self._goals})

    def _find_goal(self, gid):
        return next((g for g in self._goals if g["id"] == gid), None)

    # ── Sayfa ────────────────────────────────────────────────────────────────
    def _build_birikim(self, pg, lay):
        row = hbox()
        new = button("Yeni hedef", "primary", "plus")
        new.clicked.connect(lambda _c=False: self._goal_dialog())
        row.addWidget(new)
        row.addStretch(1)
        lay.addLayout(row)
        body = QWidget()
        body.setObjectName("root")
        self._goal_box = QVBoxLayout(body)
        self._goal_box.setContentsMargins(0, 0, 0, 0)
        self._goal_box.setSpacing(12)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setWidget(body)
        lay.addWidget(sc, 1)
        self._goal_rows = {}
        self._build_goal_rows()

    def _build_goal_rows(self):
        while self._goal_box.count():
            w = self._goal_box.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        self._goal_rows = {}
        for g in self._goals:
            gid = g["id"]
            card = panel()
            cl = QVBoxLayout(card)
            cl.setContentsMargins(20, 14, 20, 14)
            cl.setSpacing(8)
            row = {"name": label("", "fieldLbl"), "head": label("", "chartTitle"), "bar": _bar(),
                   "note": label("", "hint", wrap=True)}
            for w in row.values():
                cl.addWidget(w)
            tools = hbox()
            edit = button("Düzenle")
            edit.clicked.connect(lambda _c=False, i=gid: self._goal_dialog(i))
            tools.addWidget(edit)
            rm = button("Sil", "danger", "trash", "down")
            rm.clicked.connect(lambda _c=False, i=gid: self._delete_goal(i))
            tools.addWidget(rm)
            tools.addStretch(1)
            cl.addLayout(tools)
            card.setContextMenuPolicy(Qt.CustomContextMenu)
            card.customContextMenuRequested.connect(
                lambda pos, c=card, i=gid: self._goal_menu(i, c.mapToGlobal(pos)))
            self._goal_box.addWidget(card)
            self._goal_rows[gid] = row
        if not self._goals:
            self._goal_box.addWidget(label(
                "Henüz hedef yok. “Yeni hedef” ile TL, döviz, altın, hisse ya da kripto "
                "biriktirmeye başlayın; birden fazla hedef koyabilirsiniz.", "hint", wrap=True))
        self._goal_box.addStretch(1)
        self._upd_birikim()

    def _goal_menu(self, gid, gpos):
        g = self._find_goal(gid)
        if not g:
            return
        m = QMenu(self)
        m.addAction("Hedefi düzenle…", lambda: self._goal_dialog(gid))
        if not g.get("ozette", True):
            m.addAction(icon("plus"), "Özete ekle", lambda: self._show_goal_card(gid, True))
        m.addAction(icon("trash", "down"), "Hedefi sil", lambda: self._delete_goal(gid))
        m.exec(gpos)

    def _delete_goal(self, gid, ask=True):
        if ask and QMessageBox.question(
                self, "Birikim", "Hedef silinsin mi? Varlıklarınıza dokunulmaz.") != QMessageBox.Yes:
            return
        self._goals = [g for g in self._goals if g["id"] != gid]
        self._goals_changed()

    def _goals_changed(self):
        self._save_goal()
        self._sync_goal_cards()
        self._build_goal_rows()

    # ── Özet kartları ────────────────────────────────────────────────────────
    def _goal_card_keys(self):
        return ["g:" + g["id"] for g in self._goals if g.get("ozette", True)]

    def _make_goal_card(self, hkey):
        card, lbls = self._stat_card("Hedef", " ", lambda: self._show("birikim"))
        self._badge(lbls, "goal")
        bar = _bar()
        inner = card.layout().itemAt(1).layout()
        inner.insertWidget(inner.indexOf(lbls["val"]) + 1, bar)
        lbls["bar"] = bar
        card.drag_key = hkey
        card.setAcceptDrops(True)
        card.moved.connect(self._move_home_card)
        card.setToolTip("Sağ tık: hedefi düzenle / özetten kaldır")
        card.setContextMenuPolicy(Qt.CustomContextMenu)
        card.customContextMenuRequested.connect(
            lambda pos, c=card, i=hkey[2:]: self._goal_card_menu(i, c.mapToGlobal(pos)))
        self._home_cards[hkey] = card
        self._home_lbl[hkey] = lbls

    def _goal_card_menu(self, gid, gpos):
        m = QMenu(self)
        m.addAction("Hedefi düzenle…", lambda: self._goal_dialog(gid))
        m.addSeparator()
        m.addAction(icon("x"), "Özetten kaldır", lambda: self._show_goal_card(gid, False))
        m.exec(gpos)

    def _show_goal_card(self, gid, show):
        g = self._find_goal(gid)
        if not g:
            return
        if show:
            g.pop("ozette", None)
        else:
            g["ozette"] = False
        self._save_goal()
        self._sync_goal_cards()
        self._upd_birikim()

    def _sync_goal_cards(self):
        """Özet'teki hedef kartlarını hedef listesiyle eşitler."""
        wanted = self._goal_card_keys()
        for hkey in [k for k in self._home_cards if k.startswith("g:") and k not in wanted]:
            card = self._home_cards.pop(hkey)
            self._home_lbl.pop(hkey)
            self._home_grid.removeWidget(card)
            card.hide()
            card.deleteLater()
        for hkey in wanted:
            if hkey not in self._home_cards:
                self._make_goal_card(hkey)
        self._place_home_cards(self._home_order())
        self._upd_restore_btn()

    # ── Durum hesabı ─────────────────────────────────────────────────────────
    def _goal_state(self, goal):
        today = dt.date.today()
        kind, code, target = goal.get("tur"), goal.get("kod"), goal["hedef"]
        price, partial, sure = None, "", True
        if kind:
            have = held(self._port, kind, code)
            price = self._goal_price(kind, code)
        else:                           # ₺ hedefi: tüm portföyün değeri
            tv, _tc, priced, _n = self._port_tot or (0.0, 0.0, 0, len(self._port))
            missing = len(self._port) - priced
            if self._port and not priced:
                return {"have": None, "ratio": 0.0, "done": False, "left": "Fiyatlar bekleniyor…",
                        "note": "Fiyatlar bekleniyor…", "extra": " ", "sure": False}
            have = tv
            sure = not missing and not self._stale     # eksik fiyatla bildirim yok
            if missing:
                partial = f"\n{missing} alımın fiyatı alınamadı, hesaba katılmadı"
        done = have >= target - 1e-9
        left = max(0.0, target - have)
        extra = " "
        note = f"Elinde {_amount(kind, code, have)}"
        if done:
            short = "🎉 Hedefe ulaştın"
            note = f"{short} · elinde {_amount(kind, code, have)} var"
        else:
            short = f"{_amount(kind, code, left)} kaldı"
            note += f" · {short}"
            if price:
                extra = f"bugünkü fiyatla ≈ {_tl(left * price)}"
                note += f" (bugünkü fiyatla yaklaşık {_tl(left * price)})"
            if goal.get("tarih"):
                end = dt.date.fromisoformat(goal["tarih"])
                need = monthly_needed(left, today, end)
                if need:
                    if kind:
                        need = round(need, 4 if need < 1 else 2)
                    note += (f"\n{end:%d.%m.%Y} tarihine yetişmek için ayda yaklaşık "
                             f"{_amount(kind, code, need)} {'almalısın' if kind else 'eklemelisin'}")
                    if price:
                        note += f" (≈ {_tl(need * price)})"
                    elif not kind:
                        note += " (fiyat artışı hesaba katılmaz)"
                else:
                    note += f"\nBitiş tarihi ({end:%d.%m.%Y}) geçti"
        return {"have": have, "ratio": have / target, "done": done, "left": short,
                "note": note + partial, "extra": extra, "sure": sure and bool(self._port)}

    def _upd_birikim(self):
        if not hasattr(self, "_goal_rows"):
            return
        for goal in self._goals:
            kind, code = goal.get("tur"), goal.get("kod")
            st = self._goal_state(goal)
            amount = _amount(kind, code, goal["hedef"])
            pct = "…" if st["have"] is None else f"%{_fmt(min(st['ratio'], 1.0) * 100, 0 if st['done'] else 1)}"
            row = self._goal_rows.get(goal["id"])
            if row:
                row["name"].setText(goal.get("ad") or "Hedef")
                row["head"].setText(f"Hedef {amount}  ·  {pct}")
                _fill(row["bar"], st["ratio"], st["done"])
                row["note"].setText(st["note"])
            L = self._home_lbl.get("g:" + goal["id"])
            if L:
                L["title"].setText(goal.get("ad") or "Hedef")
                L["sub"].setText(f"Hedef: {amount}")
                L["val"].setText(pct)
                _fill(L["bar"], st["ratio"], st["done"])
                L["chg"].setText(st["left"])
                L["chg"].setStyleSheet(f"color: {T['up' if st['done'] else 'mid']};")
                L["src"].setText(st["extra"])
            if st["done"] and st["sure"] and not goal.get("ulasildi"):
                goal["ulasildi"] = True
                self._save_goal()
                self._notify_goal("🎉 Birikim hedefine ulaştın",
                                  f"{goal.get('ad') or 'Hedef'}: {amount}")

    def _goal_price(self, kind, code):
        """Varlığın bugünkü satış fiyatı ₺; eskiyse arka planda yenisi istenir."""
        key = f"{kind}:{code}"
        price, ts = self._goal_px.get(key, (None, 0.0))
        if time.time() - ts > (300 if price else 60) and key not in self._goal_px_busy:
            self._goal_px_busy = self._goal_px_busy | {key}

            def work():
                try:
                    px = self._buy_price_try(kind, code)
                except Exception:
                    px = None
                self._ui(lambda: self._got_goal_price(key, px))

            self._bg(work)
        return price

    def _got_goal_price(self, key, price):
        self._goal_px_busy = self._goal_px_busy - {key}
        self._goal_px[key] = (price, time.time())
        self._upd_birikim()

    def _notify_goal(self, title, msg):
        tray = getattr(self, "_tray", None)
        if tray is not None and tray.isVisible() and QSystemTrayIcon.supportsMessages():
            tray.showMessage(title, msg, QSystemTrayIcon.Information, 15000)
        else:
            self._stat.setText(f"{BRAND} — {title}: {msg}")
        QApplication.alert(self, 0)

    # ── Hedef penceresi ──────────────────────────────────────────────────────
    def _goal_dialog(self, gid=None):
        g = self._find_goal(gid) or {}
        dlg = QDialog(self)
        dlg.setWindowTitle("Hedefi düzenle" if g else "Yeni hedef")
        dlg.setMinimumWidth(420)
        v = QVBoxLayout(dlg)
        v.setContentsMargins(22, 18, 22, 16)
        v.setSpacing(12)
        v.addWidget(label("Ad ve bitiş tarihi isteğe bağlı.", "hint"))
        form = QFormLayout()
        form.setSpacing(10)
        kinds = {val: key for key, val in PORT_KINDS.items()}
        ne = line(None, "örn. Tatil", g.get("ad", ""))
        kc = combo([TL_GOAL] + list(PORT_KINDS), 200)
        cc = combo([], 200, editable=True)
        he = line(None, "", "")
        he_lbl = label("", "fieldLbl")
        cc_lbl = label("Varlık", "fieldLbl")
        de = line(None, "GG.AA.YYYY", dt.date.fromisoformat(g["tarih"]).strftime("%d.%m.%Y")
                  if g.get("tarih") else "")

        def on_kind():
            kind = PORT_KINDS.get(kc.currentText())
            cc.setVisible(bool(kind))
            cc_lbl.setVisible(bool(kind))
            he_lbl.setText("Hedef miktar" if kind else "Hedef tutar ₺")
            he.setPlaceholderText("örn. 100" if kind else "örn. 500.000")
            if kind:
                self._set_combo_values(cc, self._chart_values(kind),
                                       {"fx": "EUR", "gold": "Çeyrek", "borsa": "",
                                        "crypto": "ETH"}[kind])

        kc.currentTextChanged.connect(lambda _t: on_kind())
        kc.setCurrentText(kinds.get(g.get("tur"), TL_GOAL))
        on_kind()
        if g.get("tur"):
            cc.setCurrentText(GOLD_SHORT.get(g["kod"], g["kod"]) if g["tur"] == "gold"
                              else g["kod"])
        if g:
            he.setText(_qty(g["hedef"]) if g.get("tur") else _fmt(g["hedef"], 0))
        form.addRow(label("Ad", "fieldLbl"), ne)
        form.addRow(label("Ne biriktireceksin?", "fieldLbl"), kc)
        form.addRow(cc_lbl, cc)
        form.addRow(he_lbl, he)
        form.addRow(label("Bitiş tarihi", "fieldLbl"), de)
        v.addLayout(form)
        msg = label("", "hint", wrap=True)
        msg.setStyleSheet(f"color: {T['down']};")
        v.addWidget(msg)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Save).setText("Kaydet")
        bb.button(QDialogButtonBox.Save).setObjectName("primary")
        bb.button(QDialogButtonBox.Cancel).setText("İptal")
        v.addWidget(bb)

        def save():
            error = self._apply_goal(he.text(), de.text(), PORT_KINDS.get(kc.currentText()),
                                     cc.currentText(), ne.text(), gid)
            if error:
                msg.setText(error)
            else:
                dlg.accept()

        bb.accepted.connect(save)
        bb.rejected.connect(dlg.reject)
        dlg.setWindowModality(Qt.WindowModal)
        self._goal_win, self._goal_fields = dlg, (kc, cc, he, de, ne)
        dlg.open()

    def _apply_goal(self, target, date, kind=None, asset="", name="", gid=None):
        """Doğrular ve kaydeder; hata varsa açıklamasını döner. kind None ise hedef ₺
        (tüm portföy), değilse o varlığın miktarıdır. gid verilmezse yeni hedef eklenir."""
        old = self._find_goal(gid)
        new = {"id": old["id"] if old else uuid.uuid4().hex[:8]}
        if kind:
            code = self._port_code(kind, asset)
            if code is None:
                return "Listeden geçerli bir varlık seçin ya da kodunu yazın"
            new["tur"], new["kod"] = kind, code
        value = _parse_amount(target)
        if value is None or value <= 0:
            return "Hedef sıfırdan büyük bir sayı olmalı"
        new["hedef"] = value
        if date.strip():
            d = _parse_date(date)
            if d is None or d <= dt.date.today():
                return "Bitiş tarihi GG.AA.YYYY biçiminde ve ileri bir gün olmalı"
            new["tarih"] = d.isoformat()
        # Aynı varlık iki hedefte sayılmasın
        if any(goal_key(g) == goal_key(new) and g["id"] != new["id"] for g in self._goals):
            return "Bunun için zaten bir hedefiniz var; onu düzenleyebilirsiniz"
        if name.strip():
            new["ad"] = name.strip()[:40]
        if old:
            if old.get("ozette") is False:
                new["ozette"] = False
            if old.get("ulasildi") and goal_key(old) == goal_key(new) and old["hedef"] == value:
                new["ulasildi"] = True
            self._goals[self._goals.index(old)] = new
        else:
            self._goals.append(new)
        self._goals_changed()
        return None
