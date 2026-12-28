"""Fiyat alarmları sayfası ve arka planda alarm kontrolü."""
import time

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QApplication, QDialog, QMenu, QMessageBox, QSystemTrayIcon, QVBoxLayout)

from iskambil.arayuz.bilesenler import (
    Segmented, Table, button, combo, hbox, label, line, table_panel, toolbar)
from iskambil.arayuz.tema import icon
from iskambil.sabitler import ALARMS_FILE, BRAND, CH_LABELS, GOLD_SHORT, KIND_NAMES, PORT_KINDS
from iskambil.veri.alarm import (
    CHECK_MS, OPS, OP_BY_TEXT, clean, distance_pct, edit_alarm, evaluate, new_alarm, set_active)
from iskambil.yardimci import _ago, _fmt, _load_json, _parse_amount, _pct, _save_json

REPEAT_ONCE, REPEAT_ALWAYS = "Bir kez", "Her seferinde"


def _money(v):
    if v is None:
        return "—"
    return _fmt(v, 4 if v < 10 else 2) + " ₺"


class AlarmlarSayfasi:

    def _load_alarms(self):
        self._alarms = clean(_load_json(ALARMS_FILE, []))
        self._alarm_busy = False
        self._alarm_err = ""

    def _save_alarms(self):
        _save_json(ALARMS_FILE, self._alarms)

    # ── Sayfa ──
    def _build_alarm(self, pg, lay):
        bar, row = toolbar()
        row.addWidget(label("Tür", "fieldLbl"))
        self.a_kind = combo(list(PORT_KINDS), 100)
        row.addWidget(self.a_kind)
        row.addSpacing(8)
        row.addWidget(label("Varlık", "fieldLbl"))
        self.a_code = combo([], 130, editable=True)
        row.addWidget(self.a_code)
        row.addSpacing(8)
        self.a_op = Segmented(list(OPS.values()))
        row.addWidget(self.a_op)
        row.addSpacing(8)
        self.a_val = line(110, "hedef ₺", "", "c")
        row.addWidget(self.a_val)
        row.addSpacing(8)
        self.a_rep = Segmented([REPEAT_ONCE, REPEAT_ALWAYS])
        self.a_rep.setToolTip("Bir kez: çaldıktan sonra kapanır · Her seferinde: fiyat eşiği "
                              "her geçtiğinde yeniden çalar")
        row.addWidget(self.a_rep)
        row.addSpacing(8)
        add = button("Alarm kur", "primary", "bell")
        add.clicked.connect(self._alarm_add)
        row.addWidget(add)
        row.addStretch(1)
        lay.addWidget(bar)
        self.a_hint = label("", "hint")
        lay.addWidget(self.a_hint)

        self.a_table = Table([("Varlık", 220, "l", False), ("Koşul", 130, "l", False),
                              ("Hedef", 140, "r", False), ("Güncel", 140, "r", False),
                              ("Kalan", 90, "r", False), ("Tekrar", 125, "l", False),
                              ("Durum", 220, "l", True)], sortable=False)
        self.a_table.on_activate = self._alarm_toggle
        self.a_table.on_menu = self._alarm_menu
        lay.addWidget(table_panel(self.a_table), 1)
        lay.addWidget(label("Alarmlar uygulama açıkken dakikada bir kontrol edilir; pencereyi "
                            "kapattığınızda uygulama saatin yanındaki simgede çalışmaya devam "
                            "eder. Döviz ve altında satış fiyatı, kriptoda en iyi satış fiyatı, "
                            "hisselerde son fiyat (₺) kullanılır. Çift tıklayınca alarm "
                            "açılır / kapanır; sağ tıkla düzenleyebilir ya da silebilirsiniz.", "note", wrap=True))
        self.a_kind.currentTextChanged.connect(lambda _t: self._on_alarm_kind())
        self.a_code.activated.connect(lambda _i: self._alarm_hint())
        self.a_code.lineEdit().editingFinished.connect(self._alarm_hint)
        self._on_alarm_kind()
        self._upd_alarm_table()

        self._alarm_timer = QTimer(self)
        self._alarm_timer.timeout.connect(self._check_alarms)
        self._alarm_timer.start(CHECK_MS)
        QTimer.singleShot(6000, self._check_alarms)

    def _on_alarm_kind(self):
        kind = PORT_KINDS[self.a_kind.currentText()]
        self._set_combo_values(self.a_code, self._chart_values(kind),
                               {"fx": "USD", "gold": "Gram", "borsa": "",
                                "crypto": "BTC"}[kind])
        self._alarm_hint()

    def _alarm_hint(self):
        kind = PORT_KINDS[self.a_kind.currentText()]
        code = self._port_code(kind, self.a_code.currentText())
        self._req["ahint"] = self._req.get("ahint", 0) + 1
        rid = self._req["ahint"]
        if not code:
            self.a_hint.setText("")
            return
        self.a_hint.setText("Güncel fiyat alınıyor…")

        def work():
            try:
                px, err = self._buy_price_try(kind, code), ""
            except Exception as e:
                px, err = None, str(e)
            self._ui(lambda: rid == self._req["ahint"] and self.a_hint.setText(
                f"{self._port_name({'kind': kind, 'code': code})} şu an {_money(px)}"
                if px else f"⚠ Güncel fiyat alınamadı: {err}"))

        self._bg(work)

    def _alarm_add(self):
        kind = PORT_KINDS[self.a_kind.currentText()]
        code = self._port_code(kind, self.a_code.currentText())
        if not code:
            QMessageBox.warning(self, "Alarm", "Geçerli bir varlık seçin ya da yazın.")
            return
        val = _parse_amount(self.a_val.text())
        if not val:
            QMessageBox.warning(self, "Alarm", "Hedef fiyatı yazın (örn. 52 ya da 6.000).")
            self.a_val.setFocus()
            return
        op = OP_BY_TEXT[self.a_op.value()]
        rep = self.a_rep.value() == REPEAT_ALWAYS

        def work():
            try:
                px = self._buy_price_try(kind, code)
            except Exception:
                px = None
            self._ui(lambda: done(px))

        def done(px):
            a = new_alarm(kind, code, op, val, rep, px)
            self._alarms.append(a)
            self._save_alarms()
            self.a_val.setText("")
            self._upd_alarm_table()
            name = self._port_name(a)
            if px is not None and not a["armed"]:
                self.a_hint.setText(f"✓ Alarm kuruldu. {name} şu an zaten hedefin "
                                    f"{'üstünde' if op == 'ust' else 'altında'} ({_money(px)}); "
                                    "fiyat hedefi bir kez geri geçip yeniden geçtiğinde çalacak.")
            else:
                self.a_hint.setText(f"✓ Alarm kuruldu: {name} {_money(val)} {OPS[op]}")
            self._upd_stat()
            self._upd_tray()

        self._bg(work)

    def _prefill_alarm(self, kind, code):
        self.a_kind.blockSignals(True)
        self.a_kind.setCurrentText(KIND_NAMES[kind])
        self.a_kind.blockSignals(False)
        self._set_combo_values(self.a_code, self._chart_values(kind),
                               GOLD_SHORT.get(code, code) if kind == "gold" else code)
        self._show("alarm")
        self._alarm_hint()
        self.a_val.setFocus()

    def _alarm_by_id(self, aid):
        return next((a for a in self._alarms if a["id"] == aid), None)

    def _alarm_toggle(self, aid):
        a = self._alarm_by_id(aid)
        if a:
            set_active(a, not a.get("active"))
            self._save_alarms()
            self._upd_alarm_table()
            self._upd_tray()

    def _alarm_edit_dialog(self, a):
        """Düzenleme penceresi ve alanları: (pencere, koşul, hedef, tekrar)."""
        d = QDialog(self)
        d.setWindowTitle("Alarmı düzenle")
        lay = QVBoxLayout(d)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)
        now = a.get("last_price")
        lay.addWidget(label(self._port_name(a) + (f"  ·  şu an {_money(now)}" if now else ""),
                            "emptyTitle"))
        op = Segmented(list(OPS.values()))
        op.set(OPS[a["op"]])
        v = a["value"]
        val = line(160, "hedef ₺", _fmt(v, 4 if v < 10 else 2), "c")
        rep = Segmented([REPEAT_ONCE, REPEAT_ALWAYS])
        rep.set(REPEAT_ALWAYS if a.get("repeat") else REPEAT_ONCE)
        lay.addLayout(hbox(label("Koşul", "fieldLbl"), op, None))
        lay.addLayout(hbox(label("Hedef ₺", "fieldLbl"), val, None))
        lay.addLayout(hbox(label("Tekrar", "fieldLbl"), rep, None))
        ok, no = button("Kaydet", "primary"), button("Vazgeç")
        ok.setDefault(True)
        ok.clicked.connect(d.accept)
        no.clicked.connect(d.reject)
        lay.addLayout(hbox(None, no, ok))
        return d, op, val, rep

    def _alarm_edit(self, aid):
        a = self._alarm_by_id(aid)
        if not a:
            return
        d, op, val, rep = self._alarm_edit_dialog(a)
        while d.exec() == QDialog.Accepted:
            new = _parse_amount(val.text())
            if new and new > 0:
                self._alarm_apply(aid, OP_BY_TEXT[op.value()], new, rep.value() == REPEAT_ALWAYS)
                return
            QMessageBox.warning(self, "Alarm", "Hedef fiyatı yazın (örn. 52 ya da 6.000).")

    def _alarm_apply(self, aid, op, value, repeat):
        a = self._alarm_by_id(aid)         # pencere açıkken silinmiş olabilir
        if not a:
            return
        edit_alarm(a, op, value, repeat)
        self._save_alarms()
        self._upd_alarm_table()
        self._upd_stat()
        self._upd_tray()
        msg = f"✓ Alarm güncellendi: {self._port_name(a)} {_money(a['value'])} {OPS[op]}"
        if not a["armed"]:
            msg += " · hedef şu an zaten geçilmiş, fiyat geri dönüp yeniden geçince çalacak"
        self.a_hint.setText(msg)

    def _alarm_menu(self, aid, gpos):
        a = self._alarm_by_id(aid)
        if not a:
            return
        m = QMenu(self)
        m.addAction(icon("edit"), "Düzenle…", lambda: self._alarm_edit(aid))
        m.addAction(icon("bell"), "Kapat" if a.get("active") else "Aç",
                    lambda: self._alarm_toggle(aid))
        if a["kind"] in CH_LABELS:
            m.addAction(icon("chart"), "Grafikte göster",
                        lambda: self.open_chart(a["kind"], a["code"]))
        m.addSeparator()
        m.addAction(icon("trash", "down"), "Sil", lambda: self._alarm_delete(aid))
        m.exec(gpos)

    def _alarm_delete(self, aid):
        self._alarms = [a for a in self._alarms if a["id"] != aid]
        self._save_alarms()
        self._upd_alarm_table()
        self._upd_tray()

    def _upd_alarm_table(self):
        rows = []
        for a in self._alarms:
            px = a.get("last_price")
            dist = distance_pct(a, px)
            if not a.get("active"):
                st, col = ("Çaldı · " + _ago(a["fired_at"]) if a.get("fired_at")
                           else "Kapalı"), "lo"
            elif a.get("fired_at") and a.get("repeat"):
                st, col = f"Bekliyor · son çalma {_ago(a['fired_at'])}", "up"
            elif not a.get("armed"):
                st, col = "Hedef zaten geçilmiş · geri dönüş bekleniyor", "warn"
            else:
                st, col = "Bekliyor", "up"
            rows.append({"id": a["id"], "cells": [
                self._port_name(a), OPS[a["op"]], _money(a["value"]), _money(px),
                ("—" if dist is None or not a.get("active") else
                 "geçildi" if dist <= 0 else _pct(dist).replace("+", "")),
                REPEAT_ALWAYS if a.get("repeat") else REPEAT_ONCE, st],
                "fg": {6: col}, "fg_all": None if a.get("active") else "lo",
                "bold_cols": (0,)})
        if not rows:
            rows = [{"id": "", "cells": ["Henüz alarm yok", "", "", "", "", "",
                                         "Yukarıdan ilk alarmınızı kurun"], "fg_all": "lo"}]
        self.a_table.set_rows(rows)
        self._upd_subnav()          # sekme adındaki etkin alarm sayısı
        self._mark_port_alarms()    # portföydeki zil simgeleri

    # ── Arka planda kontrol ──
    def _check_alarms(self):
        if self._alarm_busy:
            return
        active = [a for a in self._alarms if a.get("active")]
        want_tray = getattr(self, "_tray", None) is not None
        if not active and not want_tray:
            return
        self._alarm_busy = True
        keys = {(a["kind"], a["code"]) for a in active}
        if want_tray:
            keys |= {("fx", "USD"), ("fx", "EUR"), ("crypto", "BTC")}
            if self._srcs("gold"):
                keys.add(("gold", "gram"))

        def work():
            prices, errs = {}, []
            for k in sorted(keys):
                try:
                    prices[k] = self._buy_price_try(*k)
                except Exception as e:
                    errs.append(f"{k[1]}: {e}")
            self._ui(lambda: self._got_alarm_prices(prices, errs))

        self._bg(work)

    def _got_alarm_prices(self, prices, errs):
        self._alarm_busy = False
        self._alarm_ts = time.time()
        need = {(a["kind"], a["code"]) for a in self._alarms if a.get("active")}
        self._alarm_err = "; ".join(e for e in errs if tuple(e.split(":")[:1]) and any(
            e.startswith(f"{c}:") for _k, c in need))[:160]
        fired = []
        for a in self._alarms:
            px = prices.get((a["kind"], a["code"]))
            if px is not None and evaluate(a, px):
                fired.append(a)
        if fired or prices:
            self._save_alarms()
        self._upd_alarm_table()
        self._upd_stat()
        self._tray_prices = prices
        self._upd_tray()
        for a in fired:
            self._notify_alarm(a)

    def _notify_alarm(self, a):
        name = self._port_name(a)
        title = f"🔔 {name} {_money(a['value'])} {OPS[a['op']]}"
        msg = (f"Güncel fiyat: {_money(a.get('last_price'))}\n"
               + ("Alarm her geçişte yeniden çalacak." if a.get("repeat")
                  else "Bu alarm kapandı; Portföy → Alarmlar sekmesinden yeniden açabilirsiniz."))
        tray = getattr(self, "_tray", None)
        if tray is not None and tray.isVisible() and QSystemTrayIcon.supportsMessages():
            tray.showMessage(title, msg, QSystemTrayIcon.Information, 15000)
        else:
            box = QMessageBox(QMessageBox.Information, f"{BRAND} — alarm", f"{title}\n\n{msg}",
                              QMessageBox.Ok, self)
            box.setWindowModality(Qt.NonModal)
            box.show()
        QApplication.alert(self, 0)
        QApplication.beep()
        self._last_alarm_ts = time.time()
