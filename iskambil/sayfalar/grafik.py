"""Grafik sayfası."""
import bisect
import os
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QVBoxLayout

from iskambil.arayuz.bilesenler import Segmented, button, combo, hbox, label, panel, toolbar
from iskambil.arayuz.tema import T
from iskambil.sabitler import BUILTIN_SOURCES, CH_KINDS, CH_LABELS, CODES, GOLD_SHORT
from iskambil.veri.gecmis import RANGES, RANGE_TEXT, history_for
from iskambil.veri.kripto import CRYPTO_TOP
from iskambil.yardimci import _fmt, _friendly_err, _pct


os.environ.setdefault("QT_API", "pyside6")     # matplotlib Qt arka ucu PySide6'yı kullansın
try:
    import matplotlib
    matplotlib.use("QtAgg")
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
    import matplotlib.dates as mdates
    from matplotlib.ticker import FuncFormatter
    _MPL = True
except Exception:
    _MPL = False


class GrafikSayfasi:
    # ═════════════════════════════════════════════════════════════════════════
    # Grafik
    # ═════════════════════════════════════════════════════════════════════════
    def _build_chart(self, pg, lay):
        bar, row = toolbar()
        row.addWidget(label("Tür", "fieldLbl"))
        self.ch_kind = Segmented(list(CH_KINDS), "Döviz")
        row.addWidget(self.ch_kind)
        row.addSpacing(12)
        row.addWidget(label("Sembol", "fieldLbl"))
        self.ch_sym = combo(CODES[1:], 150, editable=True)
        self.ch_sym.setCurrentText("USD")
        row.addWidget(self.ch_sym)
        row.addSpacing(12)
        row.addWidget(label("Dönem", "fieldLbl"))
        self.ch_rng = Segmented([r[0] for r in RANGES], "3A")
        for lbl, _d in RANGES:
            self.ch_rng._btn[lbl].setToolTip(RANGE_TEXT[lbl])
        row.addWidget(self.ch_rng)
        row.addSpacing(8)
        gb = button("Göster", "primary")
        gb.clicked.connect(lambda: self._load_chart())
        row.addWidget(gb)
        row.addStretch(1)
        lay.addWidget(bar)

        card = panel()
        cl = QVBoxLayout(card)
        cl.setContentsMargins(18, 14, 18, 10)
        info = hbox(spacing=14)
        self.ch_title = label("", "chartTitle")
        self.ch_price = label("", "chartPrice")
        self.ch_chg = label("", "cardChg")
        self.ch_hover = label("", "hint")
        info.addWidget(self.ch_title)
        info.addWidget(self.ch_price)
        info.addWidget(self.ch_chg)
        info.addStretch(1)
        info.addWidget(self.ch_hover)
        cl.addLayout(info)
        if _MPL:
            self._fig = Figure(figsize=(8, 4), dpi=100)
            self._canvas = FigureCanvasQTAgg(self._fig)
            self._canvas.mpl_connect("motion_notify_event", self._on_chart_hover)
            self._ax = None
            cl.addWidget(self._canvas, 1)
        else:
            e = label("Grafikler için matplotlib gerekli:\n\npip install matplotlib", "empty")
            e.setAlignment(Qt.AlignCenter)
            cl.addWidget(e, 1)
        lay.addWidget(card, 1)

        self.ch_kind.changed.connect(lambda v: self._on_chart_kind(CH_KINDS[v]))
        self.ch_rng.changed.connect(lambda v: self._load_chart(rng=v))
        self.ch_sym.activated.connect(lambda _i: self._load_chart())
        self.ch_sym.lineEdit().returnPressed.connect(self._load_chart)

    def _chart_values(self, kind):
        if kind == "fx":
            return CODES[1:]
        if kind == "gold":
            return list(GOLD_SHORT.values())
        if kind == "borsa":
            return [r["code"] for r in self._bdata]
        return [r["code"] for r in self._cdata[:60]] or CRYPTO_TOP

    def _set_combo_values(self, cb, values, text):
        cb.blockSignals(True)
        cb.clear()
        cb.addItems(values)
        cb.setCurrentText(text)
        cb.blockSignals(False)

    def _on_chart_kind(self, kind):
        self._chart["kind"] = kind
        self._set_combo_values(self.ch_sym, self._chart_values(kind),
                               {"fx": "USD", "crypto": "BTC"}[kind])
        self._load_chart()

    def open_chart(self, kind, code):
        """Herhangi bir sayfadan grafiğe geçiş. Grafiği olmayan türlerde (altın, borsa:
        geçmiş fiyat için açık bir kaynak yok) ilgili sayfaya gider."""
        if kind not in CH_LABELS:
            self._show({"gold": "gold", "borsa": "borsa"}.get(kind, "home"))
            return
        self._chart["kind"] = kind
        self.ch_kind.set(CH_LABELS[kind])
        self._set_combo_values(self.ch_sym, self._chart_values(kind), code)
        self._show("chart")
        self._load_chart()

    def _load_chart(self, rng=None):
        if not _MPL:
            return
        kind = self._chart["kind"]
        code = self.ch_sym.currentText().strip().upper()
        rng = rng or self.ch_rng.value() or "3A"
        if not code:
            return
        self._req["chart"] += 1
        rid = self._req["chart"]
        sid = {"fx": "ecb", "crypto": "btcturk"}.get(kind)
        if sid and not self._has(sid):
            self._got_chart(rid, [], "", "", "", rng,
                            f"{BUILTIN_SOURCES[sid]} kaynağı silindi (Ayarlar → Kaynaklar)")
            return
        self.ch_title.setText("Yükleniyor…")
        self.ch_price.setText("")
        self.ch_chg.setText("")
        self._set_stat("chart", "Geçmiş fiyatlar alınıyor…")

        def work():
            try:
                pts, title, unit, sym = history_for(kind, code, rng)
                self._ui(lambda: self._got_chart(rid, pts, title, unit, sym, rng, ""))
            except Exception as e:
                err = str(e) if isinstance(e, ValueError) else _friendly_err(e)
                self._ui(lambda: self._got_chart(rid, [], "", "", "", rng, err))

        self._bg(work)

    def _got_chart(self, rid, pts, title, unit, sym, rng, err):
        if rid != self._req["chart"]:
            return
        self._chart.update({"pts": pts, "title": title, "unit": unit, "sym": sym,
                            "rng": rng, "err": err})
        if pts:
            first, last = pts[0][1], pts[-1][1]
            chg = (last - first) / first * 100 if first else 0
            dec = 4 if last < 1 else 2
            self.ch_title.setText(title)
            self.ch_price.setText(f"{_fmt(last, dec)} {unit}")
            self.ch_chg.setText(f"{'▲' if chg >= 0 else '▼'} {_pct(chg)}  ·  son {RANGE_TEXT[rng]}")
            self._ch_up = chg >= 0
            self.ch_chg.setStyleSheet(f"color: {T['up' if chg >= 0 else 'down']};")
        else:
            self.ch_title.setText("Grafik yüklenemedi")
        self._draw_chart()
        self._upd_pill()
        self._upd_stat()

    def _draw_chart(self):
        if not _MPL:
            return
        ch = self._chart
        self._fig.clear()
        self._fig.set_facecolor(T["surf"])
        ax = self._fig.add_subplot(111)
        ax.set_facecolor(T["surf"])
        self._ax = ax
        self._hover_artists = None
        if not ch["pts"]:
            ax.axis("off")
            ax.text(0.5, 0.5, ch["err"] or "Grafik için bir sembol seçin", ha="center",
                    va="center", color=T["mid"], fontsize=11, transform=ax.transAxes, wrap=True)
            self._canvas.draw_idle()
            return
        xs = [t for t, _ in ch["pts"]]
        ys = [v for _, v in ch["pts"]]
        col = T["primary"]
        lo, hi = min(ys), max(ys)
        pad = (hi - lo) * 0.08 or hi * 0.01
        ax.plot(xs, ys, color=col, lw=1.8, solid_capstyle="round")
        ax.fill_between(xs, ys, lo - pad, color=col, alpha=0.07)
        ax.axhline(ys[0], color=T["lo"], lw=0.8, ls=(0, (3, 3)))
        end_col = T["up"] if ys[-1] >= ys[0] else T["down"]
        ax.scatter([xs[-1]], [ys[-1]], color=end_col, s=26, zorder=3)
        ax.set_ylim(lo - pad, hi + pad)
        ax.set_xlim(xs[0], xs[-1])
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
        ax.spines["bottom"].set_color(T["border"])
        ax.tick_params(colors=T["mid"], labelsize=9, length=0, pad=6)
        ax.grid(True, axis="y", color=T["grid"], lw=0.8)
        ax.set_axisbelow(True)
        dec = 4 if hi < 1 else 2
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _p: _fmt(v, dec)))
        ax.yaxis.tick_right()
        ax.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=4, maxticks=8))
        ax.xaxis.set_major_formatter(mdates.DateFormatter(
            "%m.%Y" if ch["rng"] in ("1Y", "5Y") else "%d.%m"))
        vline = ax.axvline(xs[-1], color=T["lo"], lw=0.8, ls="--", visible=False)
        dot = ax.scatter([xs[-1]], [ys[-1]], s=44, color=col, edgecolor=T["surf"],
                         linewidth=1.5, zorder=4, visible=False)
        self._hover_artists = (vline, dot, [mdates.date2num(x) for x in xs], xs, ys, dec)
        self._fig.subplots_adjust(left=0.02, right=0.92, top=0.97, bottom=0.09)
        self._canvas.draw_idle()

    def _on_chart_hover(self, event):
        ha = getattr(self, "_hover_artists", None)
        if not ha or event.inaxes is not self._ax or event.xdata is None:
            if ha and ha[0].get_visible():
                ha[0].set_visible(False)
                ha[1].set_visible(False)
                self.ch_hover.setText("")
                self._canvas.draw_idle()
            return
        vline, dot, nums, xs, ys, dec = ha
        i = min(max(bisect.bisect_left(nums, event.xdata), 0), len(nums) - 1)
        if i > 0 and abs(nums[i - 1] - event.xdata) < abs(nums[i] - event.xdata):
            i -= 1
        vline.set_xdata([xs[i], xs[i]])
        vline.set_visible(True)
        dot.set_offsets([[nums[i], ys[i]]])
        dot.set_visible(True)
        self.ch_hover.setText(f"{xs[i].strftime('%d.%m.%Y')}    "
                              f"{_fmt(ys[i], dec)} {self._chart['unit']}")
        self._canvas.draw_idle()
