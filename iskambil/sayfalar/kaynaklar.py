"""Kaynaklar sayfası: doğrulama ve kullanıcı kaynakları."""
import datetime as dt
import os
import re
import threading
import time
import uuid
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QDialogButtonBox, QMenu, QMessageBox, QVBoxLayout)

from iskambil.arayuz.bilesenler import (
    Table, button, combo, hbox, label, line, table_panel, toolbar)
from iskambil.arayuz.tema import T, icon
from iskambil.gunluk import _write_log
from iskambil.sabitler import BUILTIN_SOURCES, GOLD_SHORT, LINKS_FILE, PLUGIN_DIRS
from iskambil.veri.dogrulama import (
    FAIL, OK, VERIFY_AUTO_MS, VERIFY_BUILTIN, VERIFY_TIMEOUT_S, WARN, _cross_check)
from iskambil.veri.kaynaklar import (
    KIND_BY_LABEL, KIND_LABEL, _ensure_plugin_dir, _extract, _fetch_page, _numeric_cols,
    _table_signature, _useful_tables)
from iskambil.yardimci import _fmt, _friendly_err, _load_json, _num_tr, _save_json


class KaynaklarSayfasi:
    # ═════════════════════════════════════════════════════════════════════════
    # Kaynaklar: doğrulama + kullanıcı kaynaklarını yönetme
    # ═════════════════════════════════════════════════════════════════════════
    def _build_src(self, pg, lay):
        bar, row = toolbar()
        self.v_btn = button("Şimdi kontrol et", "primary", "src")
        self.v_btn.clicked.connect(lambda: self._run_verify(manual=True))
        row.addWidget(self.v_btn)
        row.addSpacing(8)
        self.v_sum = label("Henüz kontrol edilmedi", "formLbl")
        self.v_sum.setStyleSheet("font-size: 13px;")
        row.addWidget(self.v_sum)
        row.addStretch(1)
        row.addWidget(label("Açılışta ve 30 dakikada bir otomatik", "note"))
        row.addSpacing(8)
        self.v_del = button("Seçileni sil", None, "trash")
        self.v_del.clicked.connect(lambda: self._del_source(self.v_table.current_id()))
        row.addWidget(self.v_del)
        self.v_restore = button("Silinenleri geri getir", None, "refresh")
        self.v_restore.clicked.connect(lambda: self._set_removed(set()))
        row.addWidget(self.v_restore)
        lay.addWidget(bar)
        self.v_table = Table([("Kaynak", 190, "l", False), ("Durum", 120, "l", False),
                              ("Güncelleme zamanı", 150, "l", False),
                              ("Okunan değer", 220, "l", True), ("Açıklama", 330, "l", True),
                              ("Süre", 70, "r", False)], sortable=False)
        self.v_table.on_menu = self._vsrc_menu
        self.v_card = table_panel(self.v_table)
        lay.addWidget(self.v_card, 3)

        bar2, row2 = toolbar()
        row2.addWidget(label("Eklediğim kaynaklar", "formLbl"))
        row2.addStretch(1)
        add = button("Linkten kaynak ekle", "primary", "plus")
        add.clicked.connect(lambda: self._add_link_dialog())
        row2.addWidget(add)
        op = button("Eklenti klasörünü aç", None, "port")
        op.setToolTip(PLUGIN_DIRS[0])
        op.clicked.connect(self._open_plugin_dir)
        row2.addWidget(op)
        rl = button("Yeniden yükle", None, "refresh")
        rl.setToolTip("Eklenti klasöründeki değişiklikleri uygula")
        rl.clicked.connect(lambda: self._reload_sources())
        row2.addWidget(rl)
        lay.addWidget(bar2)
        self.u_table = Table([("Ad", 210, "l", False), ("Tür", 80, "l", False),
                              ("Biçim", 80, "l", False), ("Adres / dosya", 420, "l", True)],
                             sortable=False)
        self.u_table.on_menu = self._usrc_menu
        self.u_table.on_activate = lambda iid: self._usrc_menu(iid, None)
        lay.addWidget(table_panel(self.u_table), 2)
        lay.addWidget(label("Yerleşik kaynaklar resmi/açık API'lerdir; silerseniz istediğiniz "
                            "zaman geri getirebilirsiniz. Kendi eklediğiniz kaynaklarda, "
                            "verisini kullandığınız sitenin kullanım koşullarına uymak sizin "
                            "sorumluluğunuzdadır. Silmek için sağ tıklayın.", "note", wrap=True))
        self._render_user_sources()
        self._render_verify()

    def _verify_list(self):
        gone = {BUILTIN_SOURCES[sid] for sid in self._removed}
        out = [v for v in VERIFY_BUILTIN if v[0] not in gone]
        for s in self._usrc:
            out.append((s.name, f"{KIND_LABEL[s.kind]} · {'eklenti' if s.origin == 'plugin' else 'link'}",
                        (lambda now, s=s: self._check_user(s))))
        return out

    def _check_user(self, s):
        data = s.fetch()
        if s.kind == "borsa":
            sample = f"{len(data)} hisse · {data[0]['code']} {_fmt(data[0]['last'], 2)}"
            return OK, "—", f"{len(data)} hisse okundu", {}, sample
        keys = [k for k in data if k != "TRY"]
        first = keys[0]
        name = GOLD_SHORT.get(first, first)
        vals = {"usd": sum(data["USD"]) / 2} if "USD" in data else {}
        sample = f"{len(keys)} kalem · {name} {_fmt(data[first][1], 2)} ₺"
        return OK, "—", f"{len(keys)} fiyat okundu (site zaman bilgisi vermiyor)", vals, sample

    def _run_verify(self, manual=False):
        if self._verifying:
            return
        self._verifying = True
        self._vres = {}
        self._vlist = self._verify_list()
        self.v_btn.setEnabled(False)
        self.v_btn.setText("Kontrol ediliyor…")
        self.v_sum.setText("Kaynaklar kontrol ediliyor…")
        self.v_sum.setStyleSheet("font-size: 13px;")
        self._req["verify"] = self._req.get("verify", 0) + 1
        rid = self._req["verify"]
        self._vleft = len(self._vlist)
        self._render_verify()
        if not self._vlist:                 # bütün kaynaklar silinmiş
            self._verifying = False
            self.v_btn.setEnabled(True)
            self.v_btn.setText("Şimdi kontrol et")
            self.v_sum.setText("Kontrol edilecek kaynak yok")
            self._vbadge.setText("Kaynak yok")
            self._upd_stat()
            return

        def one(name, fn):
            t0 = time.time()
            try:
                st, when, msg, vals, sample = fn(dt.datetime.now())
                res = {"st": st, "when": when, "msg": msg, "vals": vals, "sample": sample}
            except Exception as e:
                _write_log(f"Kaynak kontrolü — {name}: {type(e).__name__}: {e}")
                res = {"st": FAIL, "when": "—", "msg": _friendly_err(e),
                       "vals": {}, "sample": ""}
            res["sec"] = time.time() - t0
            self._ui(lambda: self._got_verify(rid, name, res))

        for name, _use, fn in self._vlist:
            threading.Thread(target=one, args=(name, fn), daemon=True).start()
        QTimer.singleShot(VERIFY_TIMEOUT_S * 1000, lambda: self._verify_timeout(rid))
        self._schedule("src", VERIFY_AUTO_MS, self._run_verify)

    def _verify_timeout(self, rid):
        if rid != self._req.get("verify"):
            return
        for name, _use, _fn in self._vlist:
            if name not in self._vres:
                self._got_verify(rid, name, {
                    "st": FAIL, "when": "—", "vals": {}, "sample": "",
                    "msg": f"{VERIFY_TIMEOUT_S} sn içinde yanıt gelmedi; yanıt sonradan "
                           f"gelirse satır güncellenir",
                    "sec": float(VERIFY_TIMEOUT_S), "timeout": True})

    def _got_verify(self, rid, name, res):
        if rid != self._req.get("verify"):
            return
        prev = self._vres.get(name)
        if prev is not None and not prev.get("timeout"):
            return
        self._vres[name] = res
        if prev is not None:
            self._render_verify()
            return
        self._vleft -= 1
        if self._vleft <= 0:
            self._verifying = False
            self._vts = time.strftime("%H:%M")
            self.v_btn.setEnabled(True)
            self.v_btn.setText("Şimdi kontrol et")
        self._render_verify()

    def _render_verify(self):
        vlist = getattr(self, "_vlist", None) or self._verify_list()
        cross = _cross_check(self._vres) if self._vleft <= 0 else {}
        text = {OK: "●  Doğrulandı", WARN: "●  Uyarı", FAIL: "●  Başarısız"}
        color = {OK: "up", WARN: "warn", FAIL: "down"}
        n_ok = n_warn = n_fail = 0
        rows = []
        for name, use, _fn in vlist:
            r = self._vres.get(name)
            if not r:
                rows.append({"id": name, "cells": [name, "bekleniyor…" if self._verifying
                                                   else "—", "", "", use, ""],
                             "fg": {1: "lo"}, "bold_cols": (0,)})
                continue
            st, msg = r["st"], r["msg"]
            if name in cross:
                msg = "; ".join(cross[name]) + "  ·  " + msg
                if st == OK:
                    st = WARN
            n_ok += st == OK
            n_warn += st == WARN
            n_fail += st == FAIL
            rows.append({"id": name, "cells": [name, text[st], r["when"], r["sample"],
                                               f"{use} · {msg}", f"{r['sec']:.1f} sn"],
                         "fg": {1: color[st]}, "bold_cols": (0, 1),
                         "bg": {WARN: "warn_lt", FAIL: "fail_lt"}.get(st)})
        if not rows:
            rows = [{"id": "", "cells": ["Kaynak yok", "", "", "",
                                         "Kaynak ekleyin ya da silinenleri geri getirin", ""],
                     "fg_all": "lo"}]
        self.v_table.set_rows(rows)
        self.v_restore.setVisible(bool(self._removed))
        total = len(vlist)
        if self._vleft > 0:
            prog = f"Kontrol ediliyor… {total - self._vleft}/{total}"
            self.v_sum.setText(prog)
            self._vbadge.setText(prog)
            return
        if not self._vres:
            return
        col = "up" if n_fail == 0 and n_warn == 0 else ("down" if n_fail else "warn")
        txt = f"{n_ok}/{total} kaynak doğrulandı"
        if n_warn:
            txt += f"  ·  {n_warn} uyarı"
        if n_fail:
            txt += f"  ·  {n_fail} başarısız"
        self.v_sum.setText(f"{txt}  ·  {self._vts}")
        self.v_sum.setStyleSheet(f"font-size: 13px; color: {T[col]};")
        self._vbadge.setText(f"{n_ok}/{total} kaynak doğrulandı"
                             + (f" · {n_fail} sorunlu" if n_fail else ""))
        self._upd_stat()

    # ── Kaynak silme (üst tablo) ──
    def _vsrc_menu(self, iid, gpos):
        if not iid:
            return
        m = QMenu(self)
        m.addAction(icon("trash", "down"), "Bu kaynağı sil", lambda: self._del_source(iid))
        m.exec(gpos)

    def _del_source(self, name):
        """Üst tablodaki satır: yerleşik kaynak, link ya da eklenti."""
        if not name:
            QMessageBox.information(self, "Kaynaklar", "Önce listeden bir kaynak seçin.")
            return
        sid = next((k for k, n in BUILTIN_SOURCES.items() if n == name), None)
        if sid is None:
            src = next((s for s in self._usrc if s.name == name), None)
            if src is None:
                return
            if src.origin == "link":
                self._del_link(src)
            else:
                self._disable_plugin(src.info)
            return
        if QMessageBox.question(self, "Kaynaklar", f"“{name}” silinsin mi?\n"
                                "İstediğiniz zaman geri getirebilirsiniz.") != QMessageBox.Yes:
            return
        self._set_removed(self._removed | {sid})

    # ── Kullanıcı kaynakları listesi ──
    def _render_user_sources(self):
        if not hasattr(self, "u_table"):
            return
        rows = []
        for s in self._usrc:
            rows.append({"id": s.id, "cells": [s.name, KIND_LABEL[s.kind],
                                               "Eklenti" if s.origin == "plugin" else "Link",
                                               s.info], "bold_cols": (0,)})
        for fn, path, err in self._plugin_errs:
            rows.append({"id": f"err:{path}", "cells": [fn, "—", "Eklenti",
                                                        f"⚠ yüklenemedi: {err}"],
                         "fg_all": "down", "bg": "fail_lt"})
        if not rows:
            rows.append({"id": "none", "cells": ["Henüz kaynak eklenmedi", "", "",
                                                 "“Linkten kaynak ekle” ile başlayın"],
                         "fg_all": "lo"})
        self.u_table.set_rows(rows)

    def _usrc_menu(self, iid, gpos):
        if not iid or iid == "none":
            return
        src = next((s for s in self._usrc if s.id == iid), None)
        path = iid[4:] if iid.startswith("err:") else (src.info if src and
                                                        src.origin == "plugin" else None)
        m = QMenu(self)
        if src and src.origin == "link":
            m.addAction(icon("trash", "down"), "Bu kaynağı sil", lambda: self._del_link(src))
        if path:
            m.addAction(icon("port"), "Klasörde göster",
                        lambda: self._open_path(os.path.dirname(path)))
            m.addAction(icon("x"), "Eklentiyi kapat (adını .kapali yapar)",
                        lambda: self._disable_plugin(path))
        if m.isEmpty():
            return
        m.exec(gpos or self.cursor().pos())

    def _del_link(self, src):
        if QMessageBox.question(self, "Kaynaklar", f"“{src.name}” silinsin mi?") \
                != QMessageBox.Yes:
            return
        lid = src.id.split(":", 1)[1]
        links = [c for c in _load_json(LINKS_FILE, []) if isinstance(c, dict)
                 and c.get("id") != lid]
        _save_json(LINKS_FILE, links)
        self._reload_sources()

    def _disable_plugin(self, path):
        if QMessageBox.question(self, "Kaynaklar", f"{os.path.basename(path)} kapatılsın mı?\n"
                                "Dosya silinmez, adı “.kapali” ile biter.") != QMessageBox.Yes:
            return
        try:
            os.replace(path, path + ".kapali")
        except Exception as e:
            QMessageBox.warning(self, "Kaynaklar", f"Dosyanın adı değiştirilemedi:\n{e}")
            return
        self._reload_sources()

    @staticmethod
    def _open_path(path):
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def _open_plugin_dir(self):
        self._open_path(_ensure_plugin_dir())

    # ── Linkten kaynak ekleme penceresi ──
    def _add_link_dialog(self, kind=None):
        dlg = QDialog(self)
        dlg.setWindowTitle("Linkten kaynak ekle")
        dlg.resize(900, 640)
        v = QVBoxLayout(dlg)
        v.setContentsMargins(20, 16, 20, 14)
        v.setSpacing(10)
        v.addWidget(label("Fiyatların tablo halinde göründüğü bir sayfanın linkini yapıştırın. "
                          "Uygulama sayfadaki tabloları bulur; hangi sütunun ad, alış ve satış "
                          "olduğunu bir kez seçersiniz.", "hint", wrap=True))
        r1 = hbox()
        url = line(None, "https://…")
        kcb = combo(list(KIND_LABEL.values()), 100)
        kcb.setCurrentText(KIND_LABEL.get(kind or "gold", "Altın"))
        go = button("Sayfayı oku", "primary", "search")
        r1.addWidget(label("Link", "fieldLbl"))
        r1.addWidget(url, 1)
        r1.addWidget(label("Tür", "fieldLbl"))
        r1.addWidget(kcb)
        r1.addWidget(go)
        v.addLayout(r1)
        status = label("", "hint", wrap=True)
        v.addWidget(status)

        r2 = hbox()
        tcb = combo([], 330)
        r2.addWidget(label("Tablo", "fieldLbl"))
        r2.addWidget(tcb)
        r2.addStretch(1)
        v.addLayout(r2)
        from PySide6.QtWidgets import QTableWidget, QTableWidgetItem
        prev = QTableWidget()
        prev.setEditTriggers(QAbstractItemView.NoEditTriggers)
        prev.verticalHeader().setDefaultSectionSize(28)
        prev.setAlternatingRowColors(True)
        v.addWidget(prev, 1)

        r3 = hbox()
        c_name, c_v1, c_v2 = combo([], 170), combo([], 170), combo([], 170)
        l_name, l_v1, l_v2 = label("", "fieldLbl"), label("", "fieldLbl"), label("", "fieldLbl")
        ccb = combo(["TRY", "USD", "EUR"], 80)
        l_cur = label("Para birimi", "fieldLbl")
        for w in (l_name, c_name, l_v1, c_v1, l_v2, c_v2, l_cur, ccb):
            r3.addWidget(w)
        r3.addStretch(1)
        v.addLayout(r3)
        r4 = hbox()
        nm = line(260, "Kaynağın adı (örn. Kuyumcum)")
        r4.addWidget(label("Ad", "fieldLbl"))
        r4.addWidget(nm)
        r4.addStretch(1)
        v.addLayout(r4)
        result = label("", "hint", wrap=True)
        v.addWidget(result)
        v.addWidget(label("Not: Fiyatları sonradan JavaScript ile yükleyen sayfalarda tablo "
                          "bulunamayabilir; bunlar için eklenti yazmak gerekir. Sitenin kullanım "
                          "koşullarına uymak sizin sorumluluğunuzdadır.", "note", wrap=True))
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        save = bb.button(QDialogButtonBox.Save)
        save.setText("Kaydet")
        save.setObjectName("primary")
        save.setEnabled(False)
        bb.button(QDialogButtonBox.Cancel).setText("İptal")
        v.addWidget(bb)
        S = {"tables": [], "data": None}

        def kind_now():
            return KIND_BY_LABEL[kcb.currentText()]

        def col_items(rows):
            head = rows[0]
            width = max(len(r) for r in rows)
            out = []
            for i in range(width):
                h = head[i] if i < len(head) and _num_tr(head[i]) is None and head[i] else ""
                out.append(f"{i + 1}. sütun" + (f" · {h[:22]}" if h else ""))
            return out

        def labels():
            b = kind_now() == "borsa"
            l_name.setText("Kod sütunu" if b else "Ad sütunu")
            l_v1.setText("Son fiyat" if b else "Alış")
            l_v2.setText("Değişim %" if b else "Satış")
            l_cur.setVisible(b)
            ccb.setVisible(b)

        def show_table():
            i = tcb.currentIndex()
            if i < 0 or i >= len(S["tables"]):
                return
            rows = S["tables"][i]
            width = max(len(r) for r in rows)
            prev.clear()
            prev.setColumnCount(width)
            prev.setRowCount(min(len(rows), 200))
            prev.setHorizontalHeaderLabels([f"{c + 1}" for c in range(width)])
            for ri, r in enumerate(rows[:200]):
                for ci, t in enumerate(r):
                    prev.setItem(ri, ci, QTableWidgetItem(t))
            prev.resizeColumnsToContents()
            items = col_items(rows)
            nums = _numeric_cols(rows)
            text_c = next((c for c in range(width) if c not in nums), 0)
            opt = ["— yok —"] + items
            for cb, guess in ((c_name, text_c), (c_v1, nums[0] if nums else 0),
                              (c_v2, nums[1] if len(nums) > 1 else None)):
                cb.blockSignals(True)
                cb.clear()
                cb.addItems(opt if cb is c_v2 else items)
                if cb is c_v2:
                    cb.setCurrentIndex(0 if guess is None else guess + 1)
                else:
                    cb.setCurrentIndex(guess)
                cb.blockSignals(False)
            evaluate()

        def cols():
            v2 = c_v2.currentIndex() - 1
            if kind_now() == "borsa":
                return {"name": c_name.currentIndex(), "buy": c_v1.currentIndex(),
                        "chg": v2 if v2 >= 0 else None}
            return {"name": c_name.currentIndex(), "buy": c_v1.currentIndex(),
                    "sell": v2 if v2 >= 0 else None}

        def evaluate():
            labels()
            i = tcb.currentIndex()
            if i < 0 or i >= len(S["tables"]):
                save.setEnabled(False)
                return
            k = kind_now()
            data = _extract(k, S["tables"][i], cols())
            S["data"] = data
            if not data:
                result.setText("⚠ Bu seçimle hiçbir fiyat eşleşmedi. Ad sütununda "
                               + ("hisse kodları" if k == "borsa" else
                                  "döviz adları (Dolar, Euro… ya da USD, EUR…)" if k == "fx"
                                  else "altın adları (Gram, Çeyrek, Yarım…)")
                               + " olan sütunu seçin.")
                result.setStyleSheet(f"color: {T['down']};")
                save.setEnabled(False)
                return
            if k == "borsa":
                txt = ", ".join(f"{r['code']} {_fmt(r['last'], 2)}" for r in data[:6])
                more = f" … (+{len(data) - 6})" if len(data) > 6 else ""
                result.setText(f"✓ {len(data)} hisse bulundu: {txt}{more}")
            else:
                nmf = (lambda x: GOLD_SHORT.get(x, x)) if k == "gold" else (lambda x: x)
                txt = " · ".join(f"{nmf(x)} {_fmt(b, 2)} / {_fmt(s, 2)}"
                                 for x, (b, s) in list(data.items())[:6])
                result.setText(f"✓ {len(data)} fiyat bulundu (alış / satış): {txt}")
            result.setStyleSheet(f"color: {T['up']};")
            save.setEnabled(True)

        def fetch():
            u = url.text().strip()
            if not re.match(r"https?://", u):
                status.setText("⚠ Link http:// ya da https:// ile başlamalı")
                return
            go.setEnabled(False)
            status.setText("Sayfa okunuyor…")

            def work():
                try:
                    tabs = _useful_tables(_fetch_page(u))
                    err = "" if tabs else ("Sayfada sayı içeren bir tablo bulunamadı (fiyatlar "
                                           "JavaScript ile yükleniyor olabilir)")
                except Exception as e:
                    tabs, err = [], _friendly_err(e)
                self._ui(lambda: done(tabs, err))

            self._bg(work)

        def done(tabs, err):
            if not dlg.isVisible():
                return
            go.setEnabled(True)
            S["tables"] = tabs
            tcb.blockSignals(True)
            tcb.clear()
            for i, t in enumerate(tabs):
                tcb.addItem(f"Tablo {i + 1}  ·  {len(t)} satır  ·  {t[0][0][:30] if t[0] else ''}")
            tcb.blockSignals(False)
            if err:
                status.setText(f"⚠ {err}")
                prev.clear()
                prev.setRowCount(0)
                save.setEnabled(False)
                return
            status.setText(f"{len(tabs)} tablo bulundu. Doğru tabloyu ve sütunları seçin.")
            if not nm.text().strip():
                host = re.sub(r"^https?://(www\.)?", "", url.text().strip()).split("/")[0]
                nm.setText(host)
            # İçinde en çok eşleşme olan tabloyu öne al
            k = kind_now()
            best = max(range(len(tabs)), key=lambda i: len(_extract(
                k, tabs[i], {"name": next((c for c in range(max(len(r) for r in tabs[i]))
                                           if c not in _numeric_cols(tabs[i])), 0),
                             "buy": (_numeric_cols(tabs[i]) or [0])[0], "sell": None})))
            tcb.setCurrentIndex(best)
            show_table()

        def do_save():
            i = tcb.currentIndex()
            rows = S["tables"][i]
            cfg = {"id": uuid.uuid4().hex[:10], "name": nm.text().strip() or url.text().strip(),
                   "kind": kind_now(), "url": url.text().strip(), "table": i,
                   "signature": _table_signature(rows), "cols": cols()}
            if cfg["kind"] == "borsa":
                cfg["curr"] = ccb.currentText()
            links = [c for c in _load_json(LINKS_FILE, []) if isinstance(c, dict)]
            links.append(cfg)
            _save_json(LINKS_FILE, links)
            dlg.accept()
            self._reload_sources()
            target = {"fx": self.fx_src, "gold": self.g_src, "borsa": self.b_src}[cfg["kind"]]
            new = next((s for s in self._usrc if s.id == f"link:{cfg['id']}"), None)
            if new:
                target.setCurrentText(new.label)

        go.clicked.connect(fetch)
        url.returnPressed.connect(fetch)
        tcb.currentIndexChanged.connect(lambda _i: show_table())
        kcb.currentTextChanged.connect(lambda _t: evaluate())
        for cb in (c_name, c_v1, c_v2):
            cb.currentIndexChanged.connect(lambda _i: evaluate())
        bb.accepted.connect(do_save)
        bb.rejected.connect(dlg.reject)
        labels()
        self._link_dlg = dlg
        dlg.open()
        url.setFocus()
