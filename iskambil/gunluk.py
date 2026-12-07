"""Hata günlüğü, açılamama mesajı ve eksik paket kontrolü."""
import importlib.util
import os
import subprocess
import sys
import time

from iskambil.sabitler import DATA_DIR   # sabitler yalnız standart kütüphane kullanır

LOG_FILE = os.path.join(DATA_DIR, "hata.log")
LOG_MAX = 1_000_000          # 1 MB'ı geçerse eski kayıtlar silinir, son 200 KB kalır


def _write_log(text):
    try:
        os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
        if os.path.exists(LOG_FILE) and os.path.getsize(LOG_FILE) > LOG_MAX:
            with open(LOG_FILE, "rb") as f:
                f.seek(-200_000, 2)
                tail = f.read()
            with open(LOG_FILE, "wb") as f:
                f.write(b"... (eski kayitlar silindi)\n" + tail)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n{text}\n")
    except Exception:
        pass


def _show_fatal(title, text):
    import tkinter as tk
    from tkinter import messagebox
    """Pencere açılamadan oluşan hatayı ekranda göster ve dosyaya yaz.
    (Çift tıklayınca açılan konsol hatayla birlikte anında kapandığı için
    eskiden mesaj hiç görünmüyordu.)"""
    _write_log(text)
    try:
        r = tk.Tk()
        r.withdraw()
        messagebox.showerror(title, f"{text[-1500:]}\n\nAyrıntılar şu dosyaya yazıldı:\n{LOG_FILE}")
        r.destroy()
    except Exception:
        print(text)
        try:
            input("\nKapatmak için Enter'a basın…")
        except Exception:
            pass


# ── Paket kontrolü ───────────────────────────────────────────────────────────
# (pip paketi, import adı, zorunlu mu)
_PKGS = [("requests", "requests", True), ("PySide6-Essentials", "PySide6", True),
         ("matplotlib", "matplotlib", False)]


def _ensure_packages():
    import tkinter as tk
    from tkinter import messagebox
    missing = [p for p, mod, _ in _PKGS if importlib.util.find_spec(mod) is None]
    if not missing:
        return
    must = [p for p, mod, req in _PKGS if req and p in missing]
    r = tk.Tk()
    r.withdraw()
    ok = messagebox.askyesno(
        "İSKAMBİL Studio — eksik paket",
        "Uygulamanın ihtiyaç duyduğu şu paketler bu bilgisayarda yüklü değil:\n\n"
        f"    {', '.join(missing)}\n\n"
        "Şimdi otomatik olarak yüklensin mi? (İnternet gerekir, 1-2 dakika sürebilir.)\n\n"
        f"Kullanılan Python:\n{sys.executable}")
    if not ok:
        r.destroy()
        if must:
            sys.exit(1)
        return
    win = tk.Toplevel(r)
    win.title("Paketler yükleniyor")
    tk.Label(win, text="Paketler yükleniyor, lütfen bekleyin…\n\n" + ", ".join(missing),
             padx=30, pady=24, font=("Segoe UI", 11)).pack()
    win.update()
    cmd = [sys.executable, "-m", "pip", "install", "--upgrade", *missing]
    try:
        kw = {"creationflags": 0x08000000} if os.name == "nt" else {}  # konsol açma
        res = subprocess.run(cmd, capture_output=True, text=True, **kw)
        out, code = (res.stdout or "") + (res.stderr or ""), res.returncode
    except Exception as e:
        out, code = str(e), 1
    win.destroy()
    if code != 0:
        _write_log("pip hatası:\n" + out)
        messagebox.showerror(
            "Yükleme başarısız",
            "Paketler otomatik yüklenemedi. Komut satırında (cmd) şunu çalıştırın:\n\n"
            f'"{sys.executable}" -m pip install {" ".join(missing)}\n\n'
            f"Hata ayrıntısı: {LOG_FILE}")
        r.destroy()
        if must:
            sys.exit(1)
        return
    r.destroy()
    importlib.invalidate_caches()
