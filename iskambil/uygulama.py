"""Uygulamayı başlatma."""
import sys
import traceback
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from iskambil.arayuz.tema import FONT, T, logo_icon, set_theme
from iskambil.gunluk import _show_fatal, _write_log
from iskambil.pencere import App
from iskambil.sabitler import DEMO, GITHUB_REPO, SETTINGS_FILE
from iskambil.tek import acik_olani_goster, dinle
from iskambil.sistem import (
    _install_lag_watch, _register_app_name, _win_taskbar_identity, _win_titlebar)
from iskambil.yardimci import _load_json


def make_app():
    """QApplication + tema (testler de bunu kullanır)."""
    qapp = QApplication.instance() or QApplication(sys.argv)
    qapp.setStyle("Fusion")
    f = QFont(FONT)
    f.setPointSizeF(9.75)
    f.setHintingPreference(QFont.PreferNoHinting)
    qapp.setFont(f)
    qapp.setWindowIcon(logo_icon())
    st = _load_json(SETTINGS_FILE, {})
    set_theme(st.get("qt_theme", "dark") if isinstance(st, dict) else "dark")
    return qapp


def main():
    sys.setswitchinterval(0.001)   # arka plan işleri sürerken arayüz daha sık sıra alsın
    if DEMO:
        from iskambil.veri.demo import _install_demo
        _install_demo()
    try:
        qapp = make_app()
        if acik_olani_goster("--tepside" not in sys.argv):
            sys.exit(0)
        sunucu = dinle(lambda: win._tray_show())
        win = App()
        win._tek = sunucu
    except Exception:
        _show_fatal("İSKAMBİL Studio açılamadı", traceback.format_exc())
        sys.exit(1)

    # Çalışırken bir düğme vb. hata verirse uygulama kapanmasın; kaydet ve göster.
    def on_error(exc, val, tb):
        _write_log("".join(traceback.format_exception(exc, val, tb)))
        try:
            win._stat.setText(f"⚠ Beklenmeyen hata: {val}")
            if win._err_btn is not None and GITHUB_REPO:
                win._err_btn.show()
        except Exception:
            pass
    sys.excepthook = on_error
    _install_lag_watch(win)
    _win_titlebar(win, T.get("_mode") != "light")
    _win_taskbar_identity(win)
    _register_app_name()
    qapp.setQuitOnLastWindowClosed(False)     # pencere tepsiye gizlenince uygulama kapanmasın
    # Windows kapanırken / kurulum programı uygulamayı kapatmak isterken tepsiye gizlenme
    qapp.commitDataRequest.connect(lambda _m: setattr(win, "_quitting", True))
    if "--tepside" in sys.argv and win._tray_on():
        win._tray.showMessage("İSKAMBİL Studio", "Arka planda başladı; açmak için simgeye "
                              "tıklayın.", win._tray.icon(), 5000)
    else:
        win.show()
    sys.exit(qapp.exec())
