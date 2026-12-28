"""Ayarlar sayfası ve güncelleme kontrolü."""
import os
import sys
import time
import traceback
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QFrame, QGridLayout, QMessageBox, QScrollArea, QVBoxLayout, QWidget)

from iskambil.arayuz.bilesenler import Segmented, button, combo, hbox, label, panel
from iskambil.arayuz.tema import T
from iskambil.geribildirim import bildirim_adresi
from iskambil.gunluk import LOG_FILE, _write_log
from iskambil.arayuz.tema import THEME_NAMES
from iskambil.sabitler import (
    BRAND, CACHE_FILE, DATA_DIR, GITHUB_REPO, NAV, PORT_AUTO_MS, REFRESH_OPTS, REPO_URL,
    SETTINGS_FILE, UPDATE_EVERY_S, VERSION, _STORE_PY)
from iskambil.sistem import _autostart_get, _autostart_set
from iskambil.veri.guncelleme import (
    _apply_update, _can_self_update, _download_update, _fetch_latest_release, _update_mode,
    _ver_tuple)
from iskambil.veri.kripto import CRYPTO_AUTO_MS
from iskambil.yardimci import _friendly_err, _save_json


class AyarlarSayfasi:
    # ═════════════════════════════════════════════════════════════════════════
    # Güncelleme kontrolü
    # ═════════════════════════════════════════════════════════════════════════
    def _pick_theme(self, name):
        key = next(k for k, v in THEME_NAMES.items() if v == name)
        if key != self._theme:
            self._toggle_theme(key)

    def _check_updates(self, manual=False):
        """Açılıştan kısa süre sonra (günde en fazla bir kez) ya da elle çağrılır."""
        if not GITHUB_REPO:
            if manual:
                self._set_upd_status("Bu kopyada GitHub deposu tanımlı değil; güncelleme "
                                     "kontrolü kapalı.", "mid")
            return
        if not manual:
            if not self._settings.get("auto_update", True):
                return
            if time.time() - float(self._settings.get("update_checked", 0)) < UPDATE_EVERY_S:
                cached = self._settings.get("update_info")
                if isinstance(cached, dict):
                    self._got_update(cached, "", manual)
                return
        self._set_upd_status("Güncelleme kontrol ediliyor…", "mid")

        def work():
            try:
                info, err = _fetch_latest_release(), ""
            except Exception as e:
                info, err = None, _friendly_err(e)
            self._ui(lambda: self._got_update(info, err, manual, fresh=True))

        self._bg(work)

    def _got_update(self, info, err, manual, fresh=False):
        if fresh and not err:
            self._settings["update_checked"] = time.time()
            self._settings["update_info"] = info
            _save_json(SETTINGS_FILE, self._settings)
        if err:
            self._set_upd_status(f"⚠ Kontrol edilemedi: {err}", "down")
            return
        newer = bool(info and info.get("version")
                     and _ver_tuple(info["version"]) > _ver_tuple(VERSION))
        self._update = info if newer else None
        skipped = newer and self._settings.get("skip_version") == info["version"] and not manual
        self._upd_btn.setVisible(newer and not skipped)
        if newer:
            self._upd_btn.setText(f"Yeni sürüm {info['version']}")
            self._set_upd_status(f"Yeni sürüm var: {info['version']}"
                                 + (f" ({info['date']})" if info.get("date") else ""), "up")
            if manual:
                self._show_update()
        else:
            when = time.strftime("%H:%M")
            self._set_upd_status(f"En güncel sürümü kullanıyorsunuz ({VERSION}) · "
                                 f"kontrol: {when}" if info else
                                 "GitHub'da henüz yayınlanmış bir sürüm yok", "mid")

    def _set_upd_status(self, text, color):
        lb = getattr(self, "s_upd_lbl", None)
        if lb is not None:
            lb.setText(text)
            lb.setStyleSheet(f"color: {T[color]};")

    def _show_update(self):
        info = self._update
        if not info:
            return
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        box = QMessageBox(self)
        box.setWindowTitle("Güncelleme")
        box.setText(f"<b>{BRAND} {info['version']}</b> yayınlandı "
                    f"(sizdeki sürüm {VERSION}).")
        notes = info.get("notes") or "Sürüm notu yok."
        box.setInformativeText(notes[:900] + ("…" if len(notes) > 900 else ""))
        auto = _can_self_update(info)
        if auto:
            box.setInformativeText(box.informativeText() + "\n\n“Şimdi güncelle” yeni sürümü "
                                   "indirir, uygulamayı kapatıp yeni sürümle yeniden açar. "
                                   "Favorileriniz, portföyünüz ve ayarlarınız korunur.")
        dl = box.addButton("Şimdi güncelle" if auto else "İndir", QMessageBox.AcceptRole)
        dl.setObjectName("primary")
        skip = box.addButton("Bu sürümü atla", QMessageBox.RejectRole)
        box.addButton("Sonra", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is dl:
            if auto:
                self._self_update(info)
            else:
                QDesktopServices.openUrl(QUrl(info.get("exe") or info.get("url") or REPO_URL))
        elif box.clickedButton() is skip:
            self._settings["skip_version"] = info["version"]
            _save_json(SETTINGS_FILE, self._settings)
            self._upd_btn.hide()

    def _self_update(self, info):
        from PySide6.QtWidgets import QProgressDialog
        mode = _update_mode(info)
        dlg = QProgressDialog(f"{BRAND} {info['version']} indiriliyor…", "İptal", 0, 100, self)
        dlg.setWindowTitle("Güncelleme")
        dlg.setMinimumWidth(380)
        dlg.setMinimumDuration(0)
        dlg.setAutoClose(False)
        dlg.setAutoReset(False)
        dlg.setValue(0)
        state = {"cancel": False}
        dlg.canceled.connect(lambda: state.__setitem__("cancel", True))

        def progress(done, total):
            if state["cancel"]:
                raise InterruptedError("iptal edildi")
            pct = int(done * 100 / total) if total else 0
            mb = f"{done / 1e6:.1f} / {total / 1e6:.1f} MB" if total else f"{done / 1e6:.1f} MB"
            self._ui(lambda: (dlg.setValue(min(pct, 99)),
                              dlg.setLabelText(f"{BRAND} {info['version']} indiriliyor…  {mb}")))

        def work():
            try:
                path = _download_update(info, progress, mode)
                self._ui(lambda: finish(path, ""))
            except Exception as e:
                msg = "" if isinstance(e, InterruptedError) else (
                    str(e) if isinstance(e, ValueError) else _friendly_err(e))
                self._ui(lambda: finish(None, msg))

        def finish(path, err):
            dlg.close()
            if path is None:
                if err:
                    _write_log(f"Güncelleme indirilemedi: {err}")
                    self._update_fallback(info, f"Güncelleme indirilemedi: {err}")
                return
            try:
                _apply_update(path, mode)
            except Exception as e:
                _write_log("Güncelleme uygulanamadı:\n" + traceback.format_exc())
                try:
                    os.remove(path)
                except OSError:
                    pass
                self._update_fallback(info, f"Güncelleme uygulanamadı: {e}")
                return
            self._settings.pop("update_info", None)
            if getattr(self, "_tek", None) is not None:
                self._tek.close()       # yeni sürüm "zaten açık" sanmasın
            self._quitting = True
            self.close()
            QApplication.instance().quit()

        self._bg(work)

    def _update_fallback(self, info, msg):
        """Kendi kendine güncelleme olmazsa (örn. klasöre yazma izni yok) tarayıcıdan indir."""
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        if QMessageBox.question(
                self, "Güncelleme", f"{msg}\n\nYeni sürümü tarayıcıdan indirmek ister misiniz?"
        ) == QMessageBox.Yes:
            QDesktopServices.openUrl(QUrl(info.get("exe") or info.get("url") or REPO_URL))

    # ═════════════════════════════════════════════════════════════════════════
    # Ayarlar
    # ═════════════════════════════════════════════════════════════════════════
    def _set_section(self, parent_lay, title, sub=None):
        box = panel()
        v = QVBoxLayout(box)
        v.setContentsMargins(20, 16, 20, 14)
        v.setSpacing(4)
        v.addWidget(label(title, "setTitle"))
        if sub:
            v.addWidget(label(sub, "note", wrap=True))
        v.addSpacing(6)
        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(12)
        grid.setColumnStretch(0, 1)
        v.addLayout(grid)
        parent_lay.addWidget(box)
        return grid, v

    @staticmethod
    def _set_row(grid, title, hint, widget):
        r = grid.rowCount()
        t = QVBoxLayout()
        t.setSpacing(1)
        t.addWidget(label(title, "setRowTitle"))
        if hint:
            t.addWidget(label(hint, "note", wrap=True))
        grid.addLayout(t, r, 0)
        if isinstance(widget, QWidget):
            grid.addWidget(widget, r, 1, Qt.AlignRight | Qt.AlignVCenter)
        else:
            grid.addLayout(widget, r, 1, Qt.AlignRight | Qt.AlignVCenter)

    def _onoff(self, key, default, on_change=None):
        seg = Segmented(["Açık", "Kapalı"], "Açık" if self._settings.get(key, default)
                        else "Kapalı")

        def changed(v):
            self._settings[key] = v == "Açık"
            _save_json(SETTINGS_FILE, self._settings)
            if on_change:
                on_change(v == "Açık")
        seg.changed.connect(changed)
        return seg

    def _build_settings(self, pg, lay):
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        body.setObjectName("root")
        bl = QVBoxLayout(body)
        bl.setContentsMargins(0, 0, 6, 0)
        bl.setSpacing(14)
        sc.setWidget(body)
        lay.addWidget(sc, 1)

        # ── Görünüm ──
        g, _v = self._set_section(bl, "Görünüm")
        self.s_theme = Segmented(list(THEME_NAMES.values()), THEME_NAMES[self._theme])
        self.s_theme.changed.connect(self._pick_theme)
        self._set_row(g, "Tema", "Üst şeritteki ay / güneş düğmesiyle de değiştirebilirsiniz.",
                      self.s_theme)
        names = [n for _k, n in NAV]
        cur = dict(NAV).get(self._settings.get("start_page", "home"), "Özet")
        self.s_start = combo(names, 180)
        self.s_start.setCurrentText(cur)
        self.s_start.currentTextChanged.connect(self._set_start_page)
        self._set_row(g, "Açılış sayfası", "Uygulama açıldığında gösterilecek sayfa.",
                      self.s_start)

        # ── Veriler ve yenileme ──
        g, _v = self._set_section(bl, "Veriler ve yenileme")
        self.s_refresh = combo([n for n, _ms in REFRESH_OPTS], 180)
        self.s_refresh.setCurrentText(next((n for n, ms in REFRESH_OPTS if ms == self._auto_ms),
                                           "1 dakika"))
        self.s_refresh.currentTextChanged.connect(self._set_refresh)
        self._set_row(g, "Otomatik yenileme", "Döviz, altın, borsa ve özet sayfası bu sıklıkla "
                      "güncellenir. Kripto en sık 30 saniyede bir yenilenir. F5 her zaman "
                      "elle yeniler.", self.s_refresh)
        self._set_row(g, "İnternet yokken son fiyatları göster",
                      "Bağlantı koptuğunda boş ekran yerine en son kaydedilen fiyatlar, "
                      "kaydedildiği saatle birlikte gösterilir.",
                      self._onoff("offline_cache", True))
        clr = button("Kayıtlı fiyatları sil", None, "trash")
        clr.clicked.connect(self._clear_cache)
        opn = button("Veri klasörünü aç", None, "port")
        opn.setToolTip(DATA_DIR)
        opn.clicked.connect(lambda: self._open_path(DATA_DIR))
        self._set_row(g, "Veri klasörü", "Favoriler, portföy, eklediğiniz kaynaklar, ayarlar ve "
                      "son kayıtlı fiyatlar yalnızca bu bilgisayarda tutulur.",
                      hbox(opn, clr))

        # ── Başlangıç ──
        g, _v = self._set_section(bl, "Başlangıç")
        self.s_auto = Segmented(["Açık", "Kapalı"], "Açık" if _autostart_get() else "Kapalı")
        self.s_auto.changed.connect(self._set_autostart)
        if sys.platform != "win32" or _STORE_PY:
            self.s_auto.setEnabled(False)
        self._set_row(g, "Windows açılınca başlat", "Bilgisayar açıldığında uygulama "
                      "kendiliğinden açılır." + (" Microsoft Store'dan kurulan Python ile "
                      "çalışırken kullanılamaz; exe sürümünde çalışır." if _STORE_PY else ""),
                      self.s_auto)
        self.s_auto_tray = self._onoff("start_in_tray", True,
                                       lambda on: self._autostart_get_on() and self._set_autostart("Açık"))
        self.s_auto_tray.setEnabled(self.s_auto.isEnabled())
        self._set_row(g, "Açılışta yalnızca tepside başlat", "Windows açılınca pencere "
                      "açılmaz; uygulama saatin yanındaki simgede fiyatları ve alarmları izler.",
                      self.s_auto_tray)
        tour = button("Tanıtımı göster", None, "home")
        tour.clicked.connect(lambda: self._show_onboarding(force=True))
        self._set_row(g, "İlk açılış tanıtımı", "Uygulamayı ilk açtığınızda gösterilen kısa "
                      "tanıtım.", tour)

        # ── Sistem tepsisi ──
        g, _v = self._set_section(bl, "Sistem tepsisi")
        self.s_tray = self._onoff("tray", True, self._set_tray_enabled)
        if self._tray is None:
            self.s_tray.setEnabled(False)
        self._set_row(g, "Kapatınca sistem tepsisine küçült", "Pencereyi kapattığınızda uygulama "
                      "saatin yanındaki simgede çalışmaya devam eder; alarmlar çalmaya devam eder. "
                      "Tamamen kapatmak için simgeye sağ tıklayıp “Çıkış”ı seçin. Kapalıysa "
                      "pencere kapanınca uygulama da kapanır.", self.s_tray)

        # ── Güncellemeler ──
        g, _v = self._set_section(bl, "Güncellemeler")
        self._set_row(g, "Güncellemeleri otomatik kontrol et",
                      "Günde en fazla bir kez GitHub'daki son sürüme bakılır; yeni sürüm varsa "
                      "üst şeritte bir düğme belirir. Hiçbir şey kendiliğinden indirilmez.",
                      self._onoff("auto_update", True))
        chk = button("Şimdi kontrol et", "primary", "refresh")
        chk.clicked.connect(lambda: self._check_updates(manual=True))
        self.s_upd_lbl = label(f"Kullandığınız sürüm: {VERSION}" if GITHUB_REPO else
                               "Bu kopyada GitHub deposu tanımlı değil; güncelleme kontrolü "
                               "kapalı.", "hint", wrap=True)
        self._set_row(g, f"Sürüm {VERSION}", None, chk)
        g.addWidget(self.s_upd_lbl, g.rowCount(), 0, 1, 2)

        # ── Yardım ve geri bildirim ──
        g, _v = self._set_section(bl, "Yardım ve geri bildirim")
        bug = button("Hata bildir", "primary", "alert")
        bug.clicked.connect(lambda: self._open_feedback("hata"))
        idea = button("Öneri gönder", None, "star")
        idea.clicked.connect(lambda: self._open_feedback("oneri"))
        for b in (bug, idea):
            b.setEnabled(bool(REPO_URL))
        self._set_row(g, "Bir sorun mu var, bir fikriniz mi?",
                      "GitHub'da hazır doldurulmuş bir bildirim sayfası açılır (GitHub hesabı "
                      "gerekir). Hata bildiriminde uygulamanın sürümü, Windows sürümü ve son hata "
                      "kayıtları eklenir; kullanıcı adınız gizlenir. Göndermeden önce her şeyi "
                      "görüp düzenleyebilirsiniz.", hbox(bug, idea))
        logb = button("Hata kaydını aç", None, "doc")
        logb.clicked.connect(self._open_log)
        notes = button("Sürüm notları", None, "doc")
        notes.clicked.connect(lambda: self._open_url(f"{REPO_URL}/releases" if REPO_URL else ""))
        notes.setEnabled(bool(REPO_URL))
        self._set_row(g, "Hata kaydı ve sürüm notları", "Uygulamanın karşılaştığı hatalar "
                      "bu bilgisayarda bir metin dosyasına yazılır.", hbox(logb, notes))

        # ── Hakkında ──
        _g, v = self._set_section(bl, "Hakkında")
        repo = (f' · <a href="{REPO_URL}" style="color:{T["primary"]}">{REPO_URL}</a>'
                if REPO_URL else "")
        about = label(f"<b>{BRAND} {VERSION}</b> — açık kaynaklı, MIT lisanslı masaüstü piyasa "
                      f"takip uygulaması{repo}<br><br>"
                      "Yerleşik veri kaynakları: TCMB gösterge kurları, Frankfurter (Avrupa Merkez "
                      "Bankası referans kurları), BtcTurk ve Binance herkese açık API'leri. Altın ve borsa "
                      "fiyatları kullanıcının eklediği kaynaklardan gelir.<br><br>"
                      "Uygulama hesap ya da kişisel bilgi istemez ve hiçbir kullanıcı verisini "
                      "dışarı göndermez. Bilgi amaçlıdır; <b>yatırım tavsiyesi değildir.</b> "
                      "Fiyatlar gecikmeli ya da hatalı olabilir.", "hint", wrap=True)
        about.setTextFormat(Qt.RichText)
        about.setOpenExternalLinks(True)
        v.addWidget(about)
        bl.addStretch(1)

    @staticmethod
    def _open_url(url):
        if url:
            from PySide6.QtGui import QDesktopServices
            from PySide6.QtCore import QUrl
            QDesktopServices.openUrl(QUrl(url))

    def _open_feedback(self, tur):
        url = bildirim_adresi(tur)
        if not url:
            QMessageBox.information(self, "Geri bildirim", "Bu kopyada GitHub deposu tanımlı "
                                    "değil.")
            return
        self._open_url(url)
        self._set_stat("set", "GitHub'da bildirim sayfası açıldı · göndermeden önce "
                       "metni kontrol edebilirsiniz")

    def _open_log(self):
        if not os.path.exists(LOG_FILE):
            QMessageBox.information(self, "Hata kaydı", "Henüz kaydedilmiş bir hata yok. 👍")
            return
        self._open_path(LOG_FILE)

    def _set_start_page(self, name):
        key = next((k for k, n in NAV if n == name), "home")
        self._settings["start_page"] = key
        _save_json(SETTINGS_FILE, self._settings)

    def _set_refresh(self, name):
        self._auto_ms = dict(REFRESH_OPTS).get(name, 60_000)
        self._settings["refresh_ms"] = self._auto_ms
        _save_json(SETTINGS_FILE, self._settings)
        # Zamanlayıcıları yeni süreyle kur (kapalıysa durur)
        self._schedule("fx", self._auto_ms, lambda: self._refresh_fx(force=True))
        self._schedule("gold", self._auto_ms, lambda: self._refresh_gold(force=True))
        self._schedule("borsa", self._auto_ms, self._auto_borsa)
        self._schedule("home", self._auto_ms, self._auto_home)
        self._schedule("crypto", self._auto_on and CRYPTO_AUTO_MS, self._auto_crypto)
        self._schedule("port", self._auto_on and PORT_AUTO_MS, self._auto_port)
        self._set_stat("set", f"Otomatik yenileme: {name}")

    def _set_autostart(self, v):
        try:
            _autostart_set(v == "Açık", tray=bool(self._settings.get("start_in_tray", True)))
            self._set_stat("set", "Windows açılınca başlatılacak" if v == "Açık"
                           else "Windows açılınca başlatılmayacak")
        except Exception as e:
            QMessageBox.warning(self, "Ayarlar", f"Ayar değiştirilemedi:\n{e}")
            self.s_auto.set("Açık" if _autostart_get() else "Kapalı")

    @staticmethod
    def _autostart_get_on():
        return _autostart_get()

    def _clear_cache(self):
        with self._last_lock:
            self._last = {}
        try:
            os.remove(CACHE_FILE)
        except OSError:
            pass
        self._set_stat("set", "Kayıtlı fiyatlar silindi")
