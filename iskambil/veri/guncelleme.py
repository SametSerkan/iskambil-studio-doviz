"""GitHub'dan sürüm kontrolü ve kendi kendini güncelleme."""
import os
import re
import requests
import subprocess
import sys
import tempfile

from iskambil.sabitler import GITHUB_REPO, VERSION

PORTABLE_NAME = "IskambilStudio.exe"          # tek dosyalık (taşınabilir) exe
SETUP_NAME = "IskambilStudio-Kurulum.exe"     # kurulum programı


# ── Güncelleme kontrolü (GitHub Releases) ─────────────────────────────────────
def _ver_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:3]) or (0,)


def _fetch_latest_release():
    """GitHub'daki son sürüm: {"version", "url", "exe", "notes", "date"} ya da None."""
    if not GITHUB_REPO:
        return None
    r = requests.get(f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest",
                     headers={"Accept": "application/vnd.github+json",
                              "User-Agent": f"IskambilStudio/{VERSION}"}, timeout=12)
    if r.status_code == 404:          # henüz sürüm yayınlanmamış
        return None
    r.raise_for_status()
    j = r.json()
    return _parse_release(j)


def _parse_release(j):
    assets = [a for a in j.get("assets") or [] if str(a.get("name", "")).lower().endswith(".exe")]

    def pick(cond):
        return next((a for a in assets if cond(str(a.get("name", "")))), {})
    setup = pick(lambda n: n == SETUP_NAME) or pick(lambda n: "kurulum" in n.lower())
    exe = pick(lambda n: n == PORTABLE_NAME) or pick(lambda n: "kurulum" not in n.lower())
    return {"version": str(j.get("tag_name", "")).lstrip("vV"), "url": j.get("html_url"),
            "exe": exe.get("browser_download_url"), "exe_size": exe.get("size"),
            "exe_digest": exe.get("digest"),            # "sha256:..." (GitHub verir)
            "setup": setup.get("browser_download_url"), "setup_size": setup.get("size"),
            "setup_digest": setup.get("digest"),
            "notes": (j.get("body") or "").strip()[:2000],
            "date": (j.get("published_at") or "")[:10]}


# ── Kendi kendini güncelleme (yalnız exe) ─────────────────────────────────────
# Kurulum programıyla yüklendiyse: yeni kurulum programı indirilir ve sessizce
# çalıştırılır (Program ekle/kaldır'daki sürüm de güncellenir, uygulama yeniden açılır).
# Taşınabilir exe ise: Windows çalışan bir exe'nin silinmesine izin vermez ama adının
# değiştirilmesine izin verir: yeni exe indirilir, çalışanın adı ".eski.exe" yapılır,
# yenisi yerine konur ve başlatılır. Yeni sürüm açılınca eski dosyayı siler.
def _installed():
    """Kurulum programıyla mı yüklendi? (Inno Setup kaldırıcısı exe'nin yanında olur)"""
    return bool(getattr(sys, "frozen", False)
                and os.path.exists(os.path.join(os.path.dirname(sys.executable),
                                                "unins000.exe")))


def _own_asset(url):
    return bool(url and GITHUB_REPO and str(url).startswith(
        f"https://github.com/{GITHUB_REPO}/releases/download/"))


def _update_mode(info):
    """'setup', 'exe' ya da None (bu kopya kendini güncelleyemez)."""
    if not (info and getattr(sys, "frozen", False) and sys.platform == "win32"):
        return None
    if _installed() and _own_asset(info.get("setup")):
        return "setup"
    if _own_asset(info.get("exe")):
        return "exe"
    return None


def _can_self_update(info):
    return _update_mode(info) is not None


def _old_exe_path():
    base, ext = os.path.splitext(sys.executable)
    return base + ".eski" + ext


def _cleanup_old_exe():
    if getattr(sys, "frozen", False):
        try:
            os.remove(_old_exe_path())
        except FileNotFoundError:
            pass
        except OSError:
            return False          # eski süreç henüz kapanmamış; sonra yeniden denenir
    return True


def _download_update(info, progress, mode=None):
    """Yeni sürümü indirir ve doğrular. Dönüş: dosya yolu.
    exe → çalışan exe'nin yanına · setup → geçici klasöre."""
    import hashlib
    mode = mode or _update_mode(info) or "exe"
    if mode == "setup":
        tmp = os.path.join(tempfile.gettempdir(), f"IskambilStudio-Kurulum-{info['version']}.exe")
    else:
        tmp = sys.executable + ".indiriliyor"
    want = info.get(f"{mode}_size")
    h = hashlib.sha256()
    done = 0
    with requests.get(info[mode], headers={"User-Agent": f"IskambilStudio/{VERSION}"},
                      stream=True, timeout=(15, 60)) as r:
        r.raise_for_status()
        total = want or int(r.headers.get("Content-Length") or 0)
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(256 * 1024):
                f.write(chunk)
                h.update(chunk)
                done += len(chunk)
                progress(done, total)
    try:
        if want and done != want:
            raise ValueError(f"dosya eksik indi ({done} / {want} bayt)")
        dig = str(info.get(f"{mode}_digest") or "")
        if dig.startswith("sha256:") and dig[7:].lower() != h.hexdigest():
            raise ValueError("dosyanın parmak izi (SHA-256) GitHub'dakiyle uyuşmuyor")
        if done < 1_000_000:
            raise ValueError("indirilen dosya beklenenden çok küçük")
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    return tmp


def _swap_and_restart(new_file):
    """Çalışan exe'yi yenisiyle değiştirir ve yeni sürümü başlatır."""
    cur, old = sys.executable, _old_exe_path()
    try:
        os.remove(old)
    except FileNotFoundError:
        pass
    os.replace(cur, old)                 # çalışan exe'nin adı değişir
    try:
        os.replace(new_file, cur)
    except Exception:
        os.replace(old, cur)             # geri al
        raise
    # PyInstaller'ın tek dosyalı exe'si, başka bir kopyasını başlatırken kendi geçici
    # klasör bilgisini aktarmasın (yoksa yeni süreç kapanan sürecin klasörünü arar).
    subprocess.Popen([cur], cwd=os.path.dirname(cur), env=_clean_env(), close_fds=True,
                     creationflags=0x00000008 | 0x00000200)  # DETACHED | NEW_PROCESS_GROUP


def _clean_env():
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("_PYI") and k not in ("_MEIPASS2", "_MEIPASS")}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return env


def _run_setup(path):
    """Kurulum programını sessizce çalıştırır; o da açık uygulamayı kapatıp yeni
    sürümü kurar ve uygulamayı yeniden açar."""
    subprocess.Popen([path, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
                      "/CLOSEAPPLICATIONS"], cwd=os.path.dirname(path), env=_clean_env(),
                     close_fds=True, creationflags=0x00000008 | 0x00000200)


def _apply_update(path, mode):
    if mode == "setup":
        _run_setup(path)
    else:
        _swap_and_restart(path)
