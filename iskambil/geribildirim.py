"""“Hata bildir” / “Öneri gönder”: GitHub'da hazır doldurulmuş bir bildirim sayfası açar.

Sayfa kullanıcının tarayıcısında açılır; hiçbir şey kendiliğinden gönderilmez. Kullanıcı
metni görüp düzenledikten sonra kendisi gönderir. Hata kaydındaki kullanıcı adı ve ev
klasörü yolu "~" ile değiştirilir."""
import os
import platform
import re
import sys
from urllib.parse import urlencode

from iskambil.gunluk import LOG_FILE
from iskambil.sabitler import GITHUB_REPO, VERSION

URL_MAX = 7500          # tarayıcılar ve GitHub çok uzun adresleri kesiyor


def calisma_sekli():
    if getattr(sys, "frozen", False):
        d = os.path.dirname(sys.executable)
        return "kurulum programı" if os.path.exists(os.path.join(d, "unins000.exe")) \
            else "taşınabilir exe"
    return f"Python {platform.python_version()}"


def sistem_bilgisi():
    if sys.platform == "win32":
        ver = platform.version()          # örn. 10.0.26100
        build = int(ver.split(".")[-1]) if ver.split(".")[-1].isdigit() else 0
        name = "Windows 11" if build >= 22000 else f"Windows {platform.release()}"
        return f"{name} ({ver}) · {calisma_sekli()}"
    return f"{platform.system()} {platform.release()} · {calisma_sekli()}"


def gizle(text):
    """Kayıttaki kişisel yolları ve kullanıcı adını gizler."""
    home = os.path.expanduser("~")
    user = os.path.basename(home)
    for p in {home, home.replace("\\", "/")}:
        if p and len(p) > 3:
            text = re.sub(re.escape(p), "~", text, flags=re.I)
    if user and len(user) > 2:
        text = re.sub(rf"\b{re.escape(user)}\b", "<kullanıcı>", text, flags=re.I)
    return text


def son_kayit(limit=3000, path=None):
    path = path or LOG_FILE
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - limit * 2))
            text = f.read().decode("utf-8", errors="replace")
    except OSError:
        return ""
    text = gizle(text)[-limit:]
    i = text.find("\n=== ")               # yarım kesilmiş ilk kaydı at
    return text[i + 1:] if 0 <= i < len(text) // 2 else text


def bildirim_adresi(tur="hata", kayit=True):
    """GitHub'da hazır doldurulmuş yeni bildirim sayfasının adresi (ya da None)."""
    if not GITHUB_REPO:
        return None
    base = f"https://github.com/{GITHUB_REPO}/issues/new?"
    if tur == "oneri":
        return base + urlencode({"template": "oneri.yml", "surum": VERSION})
    params = {"template": "hata.yml", "surum": VERSION, "sistem": sistem_bilgisi()}
    log = son_kayit() if kayit else ""
    while True:
        p = dict(params, kayit=log) if log else params
        url = base + urlencode(p)
        if len(url) <= URL_MAX or not log:
            return url
        log = log[len(log) // 4:]          # sığana kadar en eski kısmı at
