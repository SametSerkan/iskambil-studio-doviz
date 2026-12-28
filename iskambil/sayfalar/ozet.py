"""Özet (ana sayfa)."""
import datetime as dt
import time
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QMenu, QScrollArea, QVBoxLayout, QWidget

from iskambil.arayuz.bilesenler import button, label
from iskambil.arayuz.tema import T, icon
from iskambil.sabitler import DEMO, GOLD_HISTORY_FILE, SETTINGS_FILE
from iskambil.veri import degisim
from iskambil.veri.doviz import _frank_get
from iskambil.veri.kripto import _cfmt
from iskambil.yardimci import _fmt, _load_json, _pct, _save_json, _signed_tr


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
        self._home_lbl, self._home_cards, self._home_grid = {}, {}, grid
        self._home_coins = {}          # Binance seçiliyken eklenen kripto kartlarının fiyatları
        for i, (key, title, sub, act) in enumerate(self.HOME_CARDS):
            def go(a=act):
                if a[0] == "page":
                    self._show(a[1])
                else:
                    self.open_chart(a[1], a[2])
            card, lbls = self._stat_card(title, sub, go)
            self._badge(lbls, "port" if key == "port" else "crypto" if key in ("btc", "eth")
                        else "fx" if key in ("usd", "eur", "gbp") else "gold")
            card.drag_key = key
            card.setAcceptDrops(True)
            card.moved.connect(self._move_home_card)
            self._home_cards[key] = card
            card.setToolTip("Sağ tık: özetten kaldır" if key == "port"
                            else "Sağ tık: kaynak seç / özetten kaldır")
            card.setContextMenuPolicy(Qt.CustomContextMenu)
            card.customContextMenuRequested.connect(
                lambda pos, c=card, k=key: self._card_menu(c, k, pos))
            grid.setColumnStretch(i % 4, 1)
            self._home_lbl[key] = lbls
        for key in self._extra_keys():
            self._make_extra_card(key)
        for key in self._goal_card_keys():
            self._make_goal_card(key)
        self._place_home_cards(self._home_order())
        body = QWidget()
        body.setObjectName("root")
        bl = QVBoxLayout(body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.addLayout(grid)
        self._home_restore = button("Kaldırılan kartları geri getir", None, "refresh")
        self._home_restore.clicked.connect(self._restore_home_cards)
        bl.addWidget(self._home_restore, 0, Qt.AlignLeft)
        bl.addStretch(1)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setWidget(body)
        lay.addWidget(sc, 1)
        self._upd_restore_btn()
        lay.addWidget(label("Döviz kartları Döviz sayfasında seçili kaynaktan, altın kartları "
                            "Altın sayfasında seçili kaynaktan gelir. Dövizlerin günlük değişimi "
                            "Avrupa Merkez Bankası'nın son iki günlük referans kuruna göredir. "
                            "Altında değişim, uygulamanın aynı kaynaktan önceki bir günde gördüğü "
                            "son satış fiyatına göredir. "
                            "Kaynağı değiştirmek için karta sağ tıklayın, yerini değiştirmek için sürükleyin. "
                            "Başka bir varlığı eklemek için tablosunda sağ tık → “Özete ekle”.",
                            "note", wrap=True))

    # ── Altında günlük değişim (kaynaklar vermiyor, uygulama kendisi saklıyor) ──
    _gold_hist = None

    def _note_gold(self, src_name, units):
        """Seçili kaynağın satış fiyatlarını güne göre saklar."""
        if any(s.name == src_name and s.id in self._stale for s in self._usrc):
            return                  # çevrimdışı: eski fiyatı bugünün diye yazma
        if self._gold_hist is None:
            self._gold_hist = _load_json(GOLD_HISTORY_FILE, {})
        if degisim.record(self._gold_hist, src_name, {k: v[1] for k, v in units.items()},
                          dt.date.today()):
            _save_json(GOLD_HISTORY_FILE, self._gold_hist)

    def _gold_change(self, src_name, code):
        """(yüzde, "düne göre") ya da None."""
        today = dt.date.today()
        c = degisim.change(self._gold_hist or {}, src_name, code, today)
        return (c[0], degisim.since_text(c[1], today)) if c else None

    # ── Kullanıcının eklediği kartlar (tablolarda sağ tık → Özete ekle) ──
    def _extra_keys(self):
        saved = self._settings.get("home_extra")
        if not isinstance(saved, list):
            return []
        return list(dict.fromkeys(k for k in saved if isinstance(k, str)
                                  and k.split(":", 1)[0] in ("fx", "gold", "borsa", "crypto")
                                  and ":" in k))

    def _make_extra_card(self, key):
        kind, code = key.split(":", 1)
        hkey = "x:" + key
        card, lbls = self._stat_card(code, " ", lambda: self.open_chart(kind, code))
        self._badge(lbls, kind)
        card.drag_key = hkey
        card.setAcceptDrops(True)
        card.moved.connect(self._move_home_card)
        card.setToolTip("Sağ tık: kaynak seç / özetten kaldır")
        card.setContextMenuPolicy(Qt.CustomContextMenu)
        card.customContextMenuRequested.connect(
            lambda pos, c=card: self._extra_menu(c, key, pos))
        self._home_cards[hkey] = card
        self._home_lbl[hkey] = lbls

    def _extra_menu(self, card, key, pos):
        kind = key.split(":", 1)[0]
        m = QMenu(self)
        if kind == "crypto":
            self._add_crypto_sources(m)
        else:
            self._add_sources(m, kind)
        m.addSeparator()
        m.addAction(icon("x"), "Özetten kaldır", lambda: self._toggle_home_extra(key))
        m.exec(card.mapToGlobal(pos))

    def _toggle_home_extra(self, key):
        keys, hkey = self._extra_keys(), "x:" + key
        if key in keys:
            keys.remove(key)
            card = self._home_cards.pop(hkey)
            self._home_lbl.pop(hkey)
            self._home_grid.removeWidget(card)
            card.hide()
            card.deleteLater()
        else:
            keys.append(key)
        self._settings["home_extra"] = keys
        _save_json(SETTINGS_FILE, self._settings)
        if hkey not in self._home_cards and key in keys:
            self._make_extra_card(key)
        self._place_home_cards(self._home_order())
        self._upd_extra_cards()
        if key.startswith("crypto:") and key in keys and self._card_crypto_src() == "Binance":
            self._refresh_home(force=True)

    def _extra_missing(self, kind, code):
        """Veri geldiği halde seçili kaynakta bu varlık yoksa True."""
        if kind == "fx":
            return bool(self._buy) and self._buy.get(code) is None
        if kind == "borsa":
            return bool(self._bdata) and all(r["code"] != code for r in self._bdata)
        if kind == "crypto":
            return bool(self._cdata) and all(r["code"] != code for r in self._cdata)
        return bool(self._gdata) and f"gold:{code}" not in self._fav_values

    def _upd_extra_cards(self):
        if not hasattr(self, "_home_lbl"):
            return
        for key in self._extra_keys():
            L = self._home_lbl.get("x:" + key)
            if not L:
                continue
            kind, code = key.split(":", 1)
            d = self._fav_values.get(key)
            src = {"fx": "_fx_src", "gold": "_gsrc", "borsa": "_bsrc", "crypto": "_csrc"}[kind]
            src = getattr(self, src, "")
            cat = {"fx": "Döviz", "gold": "Altın", "borsa": "Borsa", "crypto": "Kripto"}[kind]
            if kind == "crypto" and self._card_crypto_src() == "Binance":
                state = self._binance_state(code, d)
            elif kind in ("gold", "borsa") and not self._srcs(kind):
                state = (code, cat, "—", "Kaynak eklenmedi", "mid", " ")
            elif self._extra_missing(kind, code):
                title = d["title"] if d else code
                state = (title, cat, "—", "Seçili kaynakta yok", "mid", " ")
            elif not d:
                state = (code, cat, "…", "yükleniyor", "mid", " ")
            else:
                col = {"up": "up", "down": "down"}.get(d.get("trend"), "mid")
                detail = d.get("detail") or " "
                c = self._gold_change(self._gsrc, code) if kind == "gold" else None
                if c:
                    detail = f"{'▲' if c[0] >= 0 else '▼'} {_pct(c[0])} {c[1]}"
                    col = "up" if c[0] >= 0 else "down"
                state = (d["title"], f"{cat} · {d.get('subtitle') or ''}".rstrip(" ·"),
                         d.get("main", ""), detail, col,
                         f"Kaynak: {src}" if src else " ")
            if L["_last"] == state:
                continue
            L["_last"] = state
            for name, text in zip(("title", "sub", "val", "chg"), state):
                L[name].setText(text)
            L["chg"].setStyleSheet(f"color: {T[state[4]]};")
            L["src"].setText(state[5])

    def _binance_state(self, code, d):
        sub = f"Kripto · {d['subtitle']}" if d else "Kripto"
        if code not in self._home_coins:
            return (code, sub, "…", "yükleniyor", "mid", " ")
        c = self._home_coins[code]
        if c is None:
            return (code, sub, "—", "Seçili kaynakta yok", "mid", " ")
        chg = c.get("chg")
        col = ("up" if chg >= 0 else "down") if chg is not None else "mid"
        extra = f"  ·  {_cfmt(c['usd'])} $" if c.get("usd") else ""
        return (code, sub, f"{_cfmt(c['last'])} ₺", f"24 saat {_pct(chg)}", col,
                f"Kaynak: Binance{extra}")

    # ── Kart sırası (sürükle-bırak) ──
    def _home_order(self):
        keys = ([c[0] for c in self.HOME_CARDS] + ["x:" + k for k in self._extra_keys()]
                + self._goal_card_keys())
        saved = self._settings.get("home_order")
        order = [k for k in saved if k in keys] if isinstance(saved, list) else []
        order = list(dict.fromkeys(order))
        hidden = self._hidden_cards()
        return [k for k in order + [k for k in keys if k not in order] if k not in hidden]

    def _place_home_cards(self, order):
        for card in self._home_cards.values():
            self._home_grid.removeWidget(card)
            card.hide()
        for i, key in enumerate(order):
            self._home_grid.addWidget(self._home_cards[key], *divmod(i, 4))
            self._home_cards[key].show()

    # ── Standart kartları kaldırma / geri getirme ──
    def _hidden_cards(self):
        saved = self._settings.get("home_hidden")
        keys = [c[0] for c in self.HOME_CARDS]
        return [k for k in saved if k in keys] if isinstance(saved, list) else []

    def _set_hidden_cards(self, hidden):
        self._settings["home_hidden"] = hidden
        _save_json(SETTINGS_FILE, self._settings)
        self._place_home_cards(self._home_order())
        self._upd_restore_btn()

    def _hide_home_card(self, key):
        self._set_hidden_cards(list(dict.fromkeys(self._hidden_cards() + [key])))

    def _restore_home_cards(self):
        for g in self._goals:
            g.pop("ozette", None)
        self._save_goal()
        self._sync_goal_cards()          # kartlar yerleştirilmeden önce oluşturulmalı
        self._set_hidden_cards([])
        self._upd_birikim()

    def _upd_restore_btn(self):
        self._home_restore.setVisible(bool(self._hidden_cards())
                                      or any(g.get("ozette") is False for g in self._goals))

    def _add_hide_action(self, m, key):
        m.addSeparator()
        m.addAction(icon("x"), "Özetten kaldır", lambda: self._hide_home_card(key))

    def _move_home_card(self, src, dst):
        order = self._home_order()
        if src not in order or dst not in order:
            return
        at = order.index(dst)
        order.remove(src)
        order.insert(at, src)
        self._settings["home_order"] = order
        _save_json(SETTINGS_FILE, self._settings)
        self._place_home_cards(order)
    # ── Bitcoin / Ethereum kartlarının kaynağı ──
    def _card_crypto_src(self):
        return ("Binance" if self._settings.get("src_kart_kripto") == "Binance"
                and self._has("binance") else "BtcTurk")

    def _add_crypto_sources(self, m):
        m.addSection("Kripto kaynağı")
        for name in (["BtcTurk"] if self._has("btcturk") else []) + (["Binance"] if self._has("binance") else []):
            a = m.addAction(name)
            a.setCheckable(True)
            a.setChecked(name == self._card_crypto_src())
            a.triggered.connect(lambda _c=False, n=name: self._pick_crypto_source(n))

    def _pick_crypto_source(self, name):
        self._settings["src_kart_kripto"] = name
        _save_json(SETTINGS_FILE, self._settings)
        for key in ("btc", "eth"):
            self._home.pop(key, None)
            self._upd_home_card(key)
        self._upd_extra_cards()
        self._refresh_home(force=True)

    # ── Karta sağ tık: kaynak seçimi ──
    def _source_box(self, kind):
        return {"fx": self.fx_src, "gold": self.g_src, "borsa": self.b_src}[kind]

    def _add_sources(self, m, kind):
        cb = self._source_box(kind)
        m.addSection({"fx": "Döviz kaynağı", "gold": "Altın kaynağı", "borsa": "Borsa kaynağı"}[kind])
        for i in range(cb.count()):
            text = cb.itemText(i)
            if text.startswith("—"):
                continue
            a = m.addAction(text)
            a.setCheckable(True)
            a.setChecked(text == cb.currentText())
            a.triggered.connect(lambda _c=False, t=text: self._pick_card_source(kind, t))
        m.addSeparator()
        m.addAction("Kaynak ekle / yönet…", lambda: self._show("src"))

    def _card_menu(self, card, key, pos):
        m = QMenu(self)
        if key in ("btc", "eth"):
            self._add_crypto_sources(m)
        elif key != "port":
            self._add_sources(m, "fx" if key in ("usd", "eur", "gbp") else "gold")
        self._add_hide_action(m, key)
        m.exec(card.mapToGlobal(pos))

    def _pick_card_source(self, kind, text):
        self._source_box(kind).setCurrentText(text)
        for key in {"fx": ("usd", "eur", "gbp"), "gold": ("gram", "ceyrek")}.get(kind, ()):
            self._home.pop(key, None)
            self._upd_home_card(key)
        self._refresh_home(force=True)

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
        ksrc = self._card_crypto_src()
        gsrc = self._src_by_label(self.g_src.currentText())
        coins = [k.split(":", 1)[1] for k in self._extra_keys() if k.startswith("crypto:")]

        def work():
            out = {}
            try:
                chg = self._fx_daily_change() if not DEMO and self._has("ecb") else {}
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
                                "hint": "Ayarlar → Kaynaklar'dan ekleyebilirsiniz"}
            else:
                try:
                    units = self._gold_unit_prices(self._get_src(gsrc, force))
                    out["_gold"] = (gsrc.name, units)
                    for key in ("gram", "ceyrek"):
                        if key in units:
                            out[key] = {"val": units[key][1], "unit": "₺", "chg": None,
                                        "src": gsrc.name}
                except Exception:
                    pass
            try:
                if ksrc == "Binance":
                    data = self._get_binance()
                    rows, csrc = [{"code": c, **v} for c, v in data.items()], "Binance"
                else:
                    rows, csrc, _fb = self._get_crypto(force)
                for code, key in (("BTC", "btc"), ("ETH", "eth")):
                    r = next((x for x in rows if x["code"] == code), None)
                    if r:
                        out[key] = {"val": r["last"], "unit": "₺", "chg": r.get("chg"),
                                    "src": csrc, "usd": r.get("usd")}
            except Exception:
                pass
            coin_data = {}
            if ksrc == "Binance":
                for code in coins:
                    try:
                        coin_data[code] = self._get_binance_coin(code)
                    except Exception:
                        pass
            self._ui(lambda: self._got_home(rid, out, coin_data))

        self._bg(work)
        self._schedule("home", self._auto_ms, self._auto_home)

    def _auto_home(self):
        if self._page == "home" and not self._idle():
            self._refresh_home(force=True)
        else:
            self._schedule("home", self._auto_ms, self._auto_home)

    def _got_home(self, rid, out, coin_data=None):
        if rid != self._req.get("home"):
            return
        self._home_coins.update(coin_data or {})
        gold = out.pop("_gold", None)
        if gold:
            self._note_gold(*gold)
            for key in ("gram", "ceyrek"):
                if key in out:
                    c = self._gold_change(gold[0], key)
                    out[key]["nochg"] = "değişim yarından itibaren görünür"
                    if c:
                        out[key]["chg"], out[key]["when"] = c
        self._home.update(out)
        self._home_ts = time.time()
        for key, *_ in self.HOME_CARDS:
            self._upd_home_card(key, missing=key not in out and key != "port")
        self._upd_extra_cards()
        self._upd_birikim()
        self._upd_stat()

    def _upd_home_card(self, key, missing=False):
        L = self._home_lbl.get(key)
        if not L:
            return
        if key == "port":
            tot = self._port_tot
            if not tot or not tot[3]:
                state = ("—", "Portföy boş", "mid", "Portföy sayfasından alım ekleyebilirsiniz")
            elif not tot[2]:                      # hiç fiyat yokken 0 ₺ yazma
                state = ("…", "Fiyatlar bekleniyor", "mid", f"{tot[3]} alım")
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
                    ctext, col = d.get("nochg") or "günlük değişim yok", "mid"
                else:
                    ctext = (f"{'▲' if c >= 0 else '▼'} {'≈ ' if d.get('approx') else ''}"
                             f"{_pct(c)} {d.get('when') or 'bugün'}")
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
