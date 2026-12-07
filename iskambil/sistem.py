"""Windows'a özgü işler: açılışta başlatma, başlık çubuğu, görev çubuğu simgesi, donma teşhisi."""
import ctypes
import os
import sys
import threading
import time
import traceback
import uuid
from PySide6.QtCore import QTimer

from iskambil.arayuz.tema import logo_pixmap
from iskambil.gunluk import _write_log
from iskambil.sabitler import APP_ID, BRAND, DATA_DIR, _STORE_PY


# ── Windows ile başlat ────────────────────────────────────────────────────────
_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN_NAME = "IskambilStudio"


def _launch_command(tray=False):
    """Windows açılışında çalıştırılacak komut. tray=True: pencere açılmadan tepside başlar."""
    extra = " --tepside" if tray else ""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"{extra}'
    exe = sys.executable
    if exe.lower().endswith("python.exe"):
        exe = exe[:-10] + "pythonw.exe"
    script = os.path.abspath(sys.argv[0] if sys.argv and sys.argv[0] else __file__)
    return f'"{exe}" "{script}"{extra}'


def _autostart_get():
    if sys.platform != "win32" or _STORE_PY:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as k:
            winreg.QueryValueEx(k, _RUN_NAME)
            return True
    except Exception:
        return False


def _autostart_set(on, tray=False):
    if sys.platform != "win32":
        raise RuntimeError("Yalnızca Windows'ta kullanılabilir")
    if _STORE_PY:
        raise RuntimeError("Microsoft Store Python'unda Windows bu ayarın kaydedilmesine izin "
                           "vermiyor; exe sürümünde çalışır")
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, _RUN_NAME, 0, winreg.REG_SZ, _launch_command(tray))
        else:
            try:
                winreg.DeleteValue(k, _RUN_NAME)
            except FileNotFoundError:
                pass



# ── Donma teşhisi ─────────────────────────────────────────────────────────────
def _install_lag_watch(app, threshold=0.5, max_logs=15):
    """Arayüz `threshold` sn'den uzun yanıt vermezse, ana iş parçacığının o anda
    ne yaptığını hata.log'a yazar."""
    main_id = threading.main_thread().ident
    beat = {"t": time.monotonic()}
    t = QTimer(app)
    t.timeout.connect(lambda: beat.__setitem__("t", time.monotonic()))
    t.start(100)
    app._lag_timer = t

    def watch():
        logged, stack, worst = 0, None, 0.0
        while logged < max_logs:
            time.sleep(0.1)
            lag = time.monotonic() - beat["t"]
            if lag > threshold:
                worst = max(worst, lag)
                if stack is None:
                    frame = sys._current_frames().get(main_id)
                    stack = "".join(traceback.format_stack(frame)[-14:]) if frame else "?"
            elif stack is not None:
                _write_log(f"YAVAŞLAMA: arayüz {worst:.1f} sn yanıt vermedi. "
                           f"Ana iş parçacığı o sırada:\n{stack}")
                logged += 1
                stack, worst = None, 0.0
    threading.Thread(target=watch, daemon=True).start()


def _win_titlebar(win, dark):
    """Windows 10/11: pencerenin başlık çubuğunu da koyu/açık yap."""
    if sys.platform != "win32":
        return
    try:
        hwnd = int(win.winId())
        val = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):          # DWMWA_USE_IMMERSIVE_DARK_MODE (yeni / eski Windows)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, attr, ctypes.byref(val), ctypes.sizeof(val)) == 0:
                break
        # Başlık çubuğu hemen yeniden çizilsin (SWP_NOSIZE|NOMOVE|NOZORDER|FRAMECHANGED)
        ctypes.windll.user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x27)
    except Exception:
        pass


def _logo_ico_file():
    """Logoyu çok boyutlu .ico dosyası olarak yazar (görev çubuğu için)."""
    from PySide6.QtCore import QBuffer, QIODevice
    path = os.path.join(DATA_DIR, "iskambil_logo.ico")
    sizes = (16, 20, 24, 32, 40, 48, 64, 128, 256)
    imgs = []
    for s in sizes:
        buf = QBuffer()
        buf.open(QIODevice.WriteOnly)
        logo_pixmap(s, 1).toImage().save(buf, "PNG")
        imgs.append((s, bytes(buf.data())))
    import struct
    head = struct.pack("<HHH", 0, 1, len(imgs))
    off = 6 + 16 * len(imgs)
    ent, body = b"", b""
    for s, data in imgs:
        d = 0 if s >= 256 else s
        ent += struct.pack("<BBBBHHII", d, d, 0, 0, 1, 32, len(data), off + len(body))
        body += data
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(path, "wb") as f:
        f.write(head + ent + body)
    return path


def _register_app_name():
    """Bildirimlerin başlığında "Python" yerine uygulamanın adı görünsün diye uygulama
    kimliğini (AppUserModelID) Windows'a adı ve simgesiyle tanıtır. Yalnız Python ile
    çalışırken gerekir; exe'de ad, exe'nin içindeki sürüm bilgisinden okunur.
    (Microsoft Store Python'unda Windows bu kaydı yönlendirdiği için etkisizdir.)"""
    if sys.platform != "win32" or getattr(sys, "frozen", False) or _STORE_PY:
        return
    try:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER,
                              rf"Software\Classes\AppUserModelId\{APP_ID}") as k:
            winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, BRAND)
            winreg.SetValueEx(k, "IconUri", 0, winreg.REG_SZ, _logo_ico_file())
    except Exception:
        _write_log("Uygulama adı kaydedilemedi:\n" + traceback.format_exc())


def _win_taskbar_identity(win):
    """Microsoft Store Python'da görev çubuğu, pencerenin simgesi yerine Python paketinin
    simgesini gösterir. Pencereye kendi uygulama kimliğini (AppUserModelID) ve simge
    dosyasını vererek görev çubuğunda Lira Ası logosunun görünmesini sağlar."""
    if sys.platform != "win32" or getattr(sys, "frozen", False):
        return
    try:
        from ctypes import wintypes
        ico = _logo_ico_file()

        class GUID(ctypes.Structure):
            _fields_ = [("b", ctypes.c_ubyte * 16)]

        def guid(s):
            g = GUID()
            ctypes.memmove(ctypes.byref(g), uuid.UUID(s).bytes_le, 16)
            return g

        class PKEY(ctypes.Structure):
            _fields_ = [("fmtid", GUID), ("pid", wintypes.DWORD)]

        class PROPVARIANT(ctypes.Structure):
            _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort),
                        ("r2", ctypes.c_ushort), ("r3", ctypes.c_ushort),
                        ("val", ctypes.c_wchar_p), ("pad", ctypes.c_void_p)]

        fmt = "9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"   # PKEY_AppUserModel_*
        store = ctypes.c_void_p()
        hr = ctypes.windll.shell32.SHGetPropertyStoreForWindow(
            wintypes.HWND(int(win.winId())),
            ctypes.byref(guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")), ctypes.byref(store))
        if hr != 0 or not store:
            return
        vtbl = ctypes.cast(store, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        SetValue = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(PKEY),
                                      ctypes.POINTER(PROPVARIANT))(vtbl[6])
        Commit = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vtbl[7])
        Release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])
        script = os.path.abspath(sys.argv[0]) if sys.argv and sys.argv[0] else ""
        exe = sys.executable.replace("python.exe", "pythonw.exe")
        vals = [(5, APP_ID),                                 # ID
                (2, f'"{exe}" "{script}"'),                   # RelaunchCommand
                (3, f"{ico},0"),                              # RelaunchIconResource
                (4, BRAND)]                                   # RelaunchDisplayNameResource
        keep = []
        for pid, text in vals:
            pv = PROPVARIANT(31, 0, 0, 0, text, None)        # VT_LPWSTR
            keep.append(pv)
            SetValue(store, ctypes.byref(PKEY(guid(fmt), pid)), ctypes.byref(pv))
        Commit(store)
        Release(store)
        # Büyük/küçük simgeyi .ico dosyasından da ver (WM_SETICON)
        u32 = ctypes.windll.user32
        u32.LoadImageW.restype = wintypes.HANDLE
        u32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                                     wintypes.LPARAM]
        hwnd = int(win.winId())
        for kind, sz in ((1, 48), (0, 16)):                   # ICON_BIG, ICON_SMALL
            h = u32.LoadImageW(None, ico, 1, sz, sz, 0x10)     # IMAGE_ICON, LR_LOADFROMFILE
            if h:
                u32.SendMessageW(hwnd, 0x0080, kind, h)        # WM_SETICON
    except Exception:
        _write_log("Görev çubuğu simgesi ayarlanamadı:\n" + traceback.format_exc())
