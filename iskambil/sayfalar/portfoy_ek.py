"""Portföyün ek bölümleri: dağılım ve geçmiş grafikleri, satışlar, Excel ve yedek."""
import datetime as dt
import json
import os

from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QMenu, QMessageBox, QVBoxLayout)

from iskambil.arayuz.bilesenler import (
    Segmented, Table, button, hbox, label, line, panel, table_panel)
from iskambil.arayuz.tema import T, icon
from iskambil.sabitler import (
    DATA_DIR, FAVS_FILE, GOLD_SHORT, HISTORY_FILE, KIND_NAMES, PORT_FILE, SALES_FILE)
from iskambil.sayfalar.grafik import _MPL
from iskambil.veri.alarm import clean
from iskambil.veri.birikim import clean_list
from iskambil.veri.portfoy import (
    available, clean_sales, distribution, export_csv, history_points, make_backup, read_backup,
    record_day, sell, undo_sale)
from iskambil.yardimci import (
    _fmt, _fmt_date, _load_json, _parse_amount, _parse_date, _pct, _qty, _save_json, _signed_tr)

if _MPL:
    import matplotlib.dates as mdates
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
    from matplotlib.figure import Figure
    from matplotlib.ticker import FuncFormatter

COLORS = ["#3B82F6", "#F59E0B", "#10B981", "#EF4444", "#8B5CF6", "#EC4899", "#14B8A6",
          "#94A3B8"]
BY_KIND, BY_ASSET = "Türe göre", "Varlığa göre"


class PortfoyEkSayfasi:

    def _load_port_extra(self):
        sales = _load_json(SALES_FILE, [])
        self._sales = clean_sales(sales) if isinstance(sales, list) else []
        hist = _load_json(HISTORY_FILE, {})
        self._history = hist if isinstance(hist, dict) else {}

    # ═════════════════════════════════════════════════════════════════════════
    # Dağılım ve değer geçmişi
    # ═════════════════════════════════════════════════════════════════════════
    def _chart_card(self, title, lay):
        card = panel()
        cl = QVBoxLayout(card)
        cl.setContentsMargins(18, 14, 18, 10)
        top = hbox(spacing=12)
        top.addWidget(label(title, "chartTitle"))
        top.addStretch(1)
        cl.addLayout(top)
        note = label("", "hint", wrap=True)
        fig = canvas = None
        if _MPL:
            fig = Figure(figsize=(4, 3), dpi=100)
            canvas = FigureCanvasQTAgg(fig)
            cl.addWidget(canvas, 1)
        else:
            note.setText("Grafikler için matplotlib gerekli: pip install matplotlib")
        cl.addWidget(note)
        lay.addWidget(card, 1)
        return top, fig, canvas, note

    def _build_analiz(self, pg, lay):
        row = hbox(spacing=12)
        top, self._dist_fig, self._dist_canvas, self.d_note = self._chart_card("Dağılım", row)
        self.d_by = Segmented([BY_KIND, BY_ASSET], BY_KIND)
        self.d_by.changed.connect(lambda _v: self._upd_analiz())
        top.addWidget(self.d_by)
        _t, self._hist_fig, self._hist_canvas, self.h_note = self._chart_card(
            "Değer geçmişi", row)
        lay.addLayout(row, 1)

    def _upd_analiz(self):
        if not _MPL:
            return
        self._draw_dist()
        self._draw_history()

    def _blank(self, fig, canvas, text):
        ax = fig.add_subplot(111)
        ax.axis("off")
        ax.text(0.5, 0.5, text, ha="center", va="center", color=T["mid"], fontsize=10,
                transform=ax.transAxes)
        canvas.draw_idle()

    def _draw_dist(self):
        fig = self._dist_fig
        fig.clear()
        fig.set_facecolor(T["surf"])
        by_kind = self.d_by.value() != BY_ASSET
        key = ((lambda it: it["kind"]) if by_kind
               else (lambda it: (it["kind"], it["code"])))
        rows = distribution(self._port, self._port_px, key)
        missing = sum(1 for it in self._port
                      if f"{it['kind']}:{it['code']}" not in self._port_px)
        self.d_note.setText(f"{missing} alımın fiyatı henüz alınamadı, grafikte yok"
                            if missing else "")
        if not rows:
            self._blank(fig, self._dist_canvas,
                        "Fiyatlar bekleniyor…" if self._port else "Portföy boş")
            return
        total = sum(v for _k, v in rows)

        def name(k):
            if k is None:
                return "Diğer"
            if by_kind:
                return KIND_NAMES[k]
            kind, code = k
            return f"{GOLD_SHORT.get(code, code)} Altın" if kind == "gold" else code

        ax = fig.add_subplot(111)
        wedges, _ = ax.pie([v for _k, v in rows], colors=COLORS[:len(rows)], startangle=90,
                           counterclock=False,
                           wedgeprops={"width": 0.38, "edgecolor": T["surf"], "linewidth": 2})
        ax.text(0, 0, f"{_fmt(total, 0)} ₺", ha="center", va="center", color=T["mid"],
                fontsize=10, fontweight="bold")
        leg = fig.legend(wedges, [f"{name(k)}   %{_fmt(v / total * 100, 1)}   {_fmt(v, 0)} ₺"
                                  for k, v in rows],
                         loc="lower center", frameon=False, fontsize=9)
        for t in leg.get_texts():
            t.set_color(T["mid"])
        fig.subplots_adjust(left=0.02, right=0.98, top=0.98,
                            bottom=min(0.55, 0.06 + 0.055 * len(rows)))
        self._dist_canvas.draw_idle()

    def _draw_history(self):
        fig = self._hist_fig
        fig.clear()
        fig.set_facecolor(T["surf"])
        pts = history_points(self._history)
        if not pts:
            self.h_note.setText("")
            self._blank(fig, self._hist_canvas, "Henüz kayıt yok")
            return
        xs = [p[0] for p in pts]
        ax = fig.add_subplot(111)
        ax.set_facecolor(T["surf"])
        mark = "o" if len(pts) < 15 else None
        ax.plot(xs, [p[1] for p in pts], color=T["primary"], lw=1.8, marker=mark, ms=4,
                label="Değer")
        ax.plot(xs, [p[2] for p in pts], color=T["mid"], lw=1.2, ls="--", marker=mark, ms=3,
                label="Maliyet")
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
        ax.spines["bottom"].set_color(T["border"])
        ax.tick_params(colors=T["mid"], labelsize=8, length=0, pad=6)
        ax.grid(True, axis="y", color=T["grid"], lw=0.8)
        ax.yaxis.tick_right()
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _p: _fmt(v, 0)))
        if len(pts) == 1:
            ax.set_xlim(xs[0] - dt.timedelta(days=3), xs[0] + dt.timedelta(days=3))
        ax.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=3, maxticks=6))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m"))
        leg = ax.legend(frameon=False, fontsize=9, loc="lower left", bbox_to_anchor=(0, 1.0),
                        ncol=2)
        for t in leg.get_texts():
            t.set_color(T["mid"])
        fig.subplots_adjust(left=0.02, right=0.85, top=0.90, bottom=0.09)
        self.h_note.setText(
            f"{xs[0].strftime('%d.%m.%Y')} tarihinden beri · uygulamanın fiyat alabildiği "
            f"her gün için bir nokta")
        self._hist_canvas.draw_idle()

    def _record_history(self, px):
        """Bütün varlıkların fiyatı taze alındıysa bugünün değerini saklar."""
        if not self._port or self._stale:
            return
        if any(f"{it['kind']}:{it['code']}" not in px for it in self._port):
            return
        value = sum(float(it["qty"]) * px[f"{it['kind']}:{it['code']}"] for it in self._port)
        cost = sum(float(it["qty"]) * it["cost"] for it in self._port if it.get("cost"))
        if record_day(self._history, dt.date.today().isoformat(), value, cost):
            _save_json(HISTORY_FILE, self._history)

    # ═════════════════════════════════════════════════════════════════════════
    # Satışlar
    # ═════════════════════════════════════════════════════════════════════════
    def _build_satis(self, pg, lay):
        self.sat_sum = label("", "chartTitle")
        lay.addWidget(self.sat_sum)
        self.sat_table = Table([("Varlık", 200, "l", True), ("Satış tarihi", 110, "c", False),
                                ("Miktar", 90, "r", False), ("Satış fiyatı ₺", 130, "r", False),
                                ("Maliyet ₺", 130, "r", False), ("Tutar ₺", 130, "r", False),
                                ("Kâr / zarar ₺", 130, "r", False), ("K/Z %", 90, "r", False)],
                               sortable=False)
        self.sat_table.on_menu = self._sale_menu
        lay.addWidget(table_panel(self.sat_table), 1)
        lay.addWidget(label("Satış eklemek için Varlıklarım'da satıra sağ tıklayıp “Sat…” deyin · "
                            "yanlış girilen satışı sağ tıklayıp geri alabilirsiniz", "hint"))
        self._upd_sales()

    def _upd_sales(self):
        rows, total = [], 0.0
        for s in sorted(self._sales, key=lambda s: s.get("date") or "", reverse=True):
            cost, profit = s.get("cost"), s.get("profit")
            total += profit or 0.0
            pct = profit / cost * 100 if cost and profit is not None else None
            color = None if not profit else ("up" if profit > 0 else "down")
            rows.append({"id": s["id"], "fg": {6: color, 7: color} if color else {}, "cells": [
                self._port_name(s), _fmt_date(s), _qty(s["qty"]), _fmt(s["price"], 2),
                "—" if cost is None else _fmt(cost, 2), _fmt(s["qty"] * s["price"], 2),
                _signed_tr(profit), _pct(pct)]})
        self.sat_table.set_rows(rows)
        self.sat_sum.setText(f"Gerçekleşen kâr / zarar: {_signed_tr(total)} ₺  ·  "
                             f"{len(self._sales)} satış" if self._sales else "Henüz satış yok")
        self.sat_sum.setStyleSheet(
            f"color: {T['up' if total >= 0 else 'down']};" if self._sales else "")

    def _sale_menu(self, sid, gpos):
        m = QMenu(self)
        m.addAction(icon("refresh"), "Satışı geri al", lambda: self._undo_sale(sid))
        m.exec(gpos)

    def _undo_sale(self, sid, ask=True):
        s = next((x for x in self._sales if x["id"] == sid), None)
        if not s:
            return
        if ask and QMessageBox.question(
                self, "Satışlar", f"{self._port_name(s)} — {_qty(s['qty'])} adetlik satış geri "
                f"alınsın mı? Miktar portföyünüze döner.") != QMessageBox.Yes:
            return
        self._port = undo_sale(self._port, s)
        self._sales = [x for x in self._sales if x["id"] != sid]
        self._save_port_and_sales()
        self._refresh_port(force=True)

    def _save_port_and_sales(self):
        _save_json(PORT_FILE, self._port)
        _save_json(SALES_FILE, self._sales)
        self._upd_port_table()
        self._upd_sales()

    def _sell_selected(self):
        sel = self._port_selected()
        if not sel:
            self._warn("Önce tablodan satacağınız varlığı seçin.")
        elif sel.startswith("g:"):
            _g, kind, code = sel.split(":", 2)
            self._sell_dialog(kind, code)
        else:
            it = next((x for x in self._port if x["id"] == sel), None)
            if it:
                self._sell_dialog(it["kind"], it["code"], it["id"])

    def _sell_dialog(self, kind, code, lot_id=None):
        """lot_id verilirse yalnız o alımdan, yoksa en eski alımdan başlayarak satılır."""
        today = dt.date.today()
        have = available(self._port, kind, code, today.isoformat(), lot_id)
        if have <= 0:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Satış")
        dlg.setMinimumWidth(400)
        v = QVBoxLayout(dlg)
        v.setContentsMargins(22, 18, 22, 16)
        v.setSpacing(12)
        v.addWidget(label(self._port_name({"kind": kind, "code": code}), "chartTitle"))
        v.addWidget(label(f"Elinizde: {_qty(have)}" + (
            " (bu alımda)" if lot_id else " · en eski alımdan başlayarak satılır"), "hint"))
        form = QFormLayout()
        form.setSpacing(10)
        px = self._port_px.get(f"{kind}:{code}")
        qe = line(None, "", _qty(have))
        pe = line(None, "", "" if px is None else _fmt(px, 4 if px < 10 else 2))
        de = line(None, "GG.AA.YYYY", today.strftime("%d.%m.%Y"))
        form.addRow(label("Satılan miktar", "fieldLbl"), qe)
        form.addRow(label("Satış fiyatı ₺ (birim)", "fieldLbl"), pe)
        form.addRow(label("Satış tarihi", "fieldLbl"), de)
        v.addLayout(form)
        msg = label("", "hint", wrap=True)
        msg.setStyleSheet(f"color: {T['down']};")
        v.addWidget(msg)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Save).setText("Satışı kaydet")
        bb.button(QDialogButtonBox.Save).setObjectName("primary")
        bb.button(QDialogButtonBox.Cancel).setText("İptal")
        v.addWidget(bb)

        def save():
            # Alanda 4 haneye yuvarlanmış "tümü" yazıyorsa gerçek miktarın tamamı satılır
            q = have if qe.text().strip() == _qty(have) else _parse_amount(qe.text())
            p = _parse_amount(pe.text())
            d = _parse_date(de.text())
            if q is None:
                msg.setText("Miktar geçerli bir sayı olmalı")
            elif p is None:
                msg.setText("Satış fiyatı geçerli bir sayı olmalı")
            elif d is None or d > dt.date.today():
                msg.setText("Tarih GG.AA.YYYY biçiminde ve bugünden ileri olmayan bir gün olmalı")
            else:
                try:
                    self._apply_sale(kind, code, q, p, d.isoformat(), lot_id)
                except ValueError as e:
                    msg.setText(str(e))
                else:
                    dlg.accept()

        bb.accepted.connect(save)
        bb.rejected.connect(dlg.reject)
        self._sell_win = dlg
        dlg.open()

    def _apply_sale(self, kind, code, qty, price, date, lot_id=None):
        self._port, sale = sell(self._port, kind, code, qty, price, date, lot_id)
        self._sales.append(sale)
        self._save_port_and_sales()
        self._refresh_port(force=True)      # bugünün geçmiş kaydı satıştan sonrakini göstersin

    # ═════════════════════════════════════════════════════════════════════════
    # Excel'e aktarma ve yedek
    # ═════════════════════════════════════════════════════════════════════════
    def _port_tools(self):
        """Varlıklarım tablosunun altındaki düğmeler."""
        row = hbox()
        sat = button("Sat…", "primary")
        sat.clicked.connect(lambda: self._sell_selected())
        row.addWidget(sat)
        row.addStretch(1)
        for text, ic, fn, tip in (
                ("Excel'e aktar", "doc", self._export_dialog,
                 "Varlıklarınızı ve satışlarınızı Excel'de açılan bir dosyaya yazar"),
                ("Yedekle", "upd", self._backup_dialog,
                 "Portföy, satışlar, değer geçmişi, alarmlar ve favoriler tek dosyaya"),
                ("Geri yükle", "refresh", self._restore_dialog,
                 "Yedek dosyasındaki kayıtları yükler")):
            b = button(text, None, ic)
            b.setToolTip(tip)
            b.clicked.connect(lambda _c=False, f=fn: f())
            row.addWidget(b)
        return row

    def _docs_path(self, name):
        docs = os.path.join(os.path.expanduser("~"), "Documents")
        return os.path.join(docs if os.path.isdir(docs) else os.path.expanduser("~"), name)

    def _export_dialog(self):
        path, _f = QFileDialog.getSaveFileName(
            self, "Excel'e aktar", self._docs_path(f"portfoy-{dt.date.today()}.csv"),
            "Excel (CSV) (*.csv)")
        if path:
            self._export_to(path)

    def _export_to(self, path):
        try:
            export_csv(path, self._port, self._sales, self._port_px,
                       lambda r: (KIND_NAMES[r["kind"]], self._port_name(r)))
        except OSError as e:
            self._warn(f"Dosya yazılamadı (Excel'de açık olabilir):\n{e}")
            return
        self._stat.setText(f"✓ Excel dosyası kaydedildi: {path}")

    def _backup_dialog(self):
        path, _f = QFileDialog.getSaveFileName(
            self, "Yedekle", self._docs_path(f"iskambil-yedek-{dt.date.today()}.json"),
            "Yedek (*.json)")
        if path:
            self._backup_to(path)

    def _backup_data(self):
        return make_backup(self._port, self._sales, self._history, self._alarms,
                           sorted(self._favs))

    def _backup_to(self, path):
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(dict(self._backup_data(), birikim={"hedefler": self._goals}), f,
                          ensure_ascii=False, indent=2)
        except OSError as e:
            self._warn(f"Yedek yazılamadı:\n{e}")
            return
        self._stat.setText(f"✓ Yedek kaydedildi: {path}")

    def _restore_dialog(self):
        path, _f = QFileDialog.getOpenFileName(self, "Geri yükle", self._docs_path(""),
                                               "Yedek (*.json)")
        if not path:
            return
        if QMessageBox.question(
                self, "Geri yükle", "Şu anki portföy, satışlar, değer geçmişi, alarmlar ve "
                "favoriler yedektekilerle DEĞİŞTİRİLECEK. Devam edilsin mi?") != QMessageBox.Yes:
            return
        self._restore_from(path)

    def _restore_from(self, path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            lots, sales, hist, alarms, favs = read_backup(data)
        except (OSError, ValueError) as e:
            self._warn(f"Yedek yüklenemedi:\n{e}")
            return False
        # Geri dönebilmek için mevcut kayıtlar önce veri klasörüne yazılır
        _save_json(os.path.join(DATA_DIR, "geri_yukleme_oncesi.json"),
                   dict(self._backup_data(), birikim={"hedefler": self._goals}))
        if "birikim" in data:          # eski yedeklerde yok: mevcut hedef kalsın
            self._goals = clean_list(data["birikim"])
            self._goals_changed()
        self._port, self._sales, self._history = lots, sales, hist
        self._alarms = clean(alarms)
        self._favs = set(favs)
        _save_json(HISTORY_FILE, self._history)
        _save_json(FAVS_FILE, sorted(self._favs))
        self._save_alarms()
        self._save_port_and_sales()
        self._upd_alarm_table()
        self._upd_subnav()
        self._fav_keys = None
        self._render_favs_btn()
        self._refresh_port(force=True)
        self._stat.setText("✓ Yedek geri yüklendi")
        return True
