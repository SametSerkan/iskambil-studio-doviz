"""Sayı / tarih okuma-biçimlendirme, JSON dosyaları, hata metinleri."""
import datetime as dt
import json
import os
import re
import requests
import time

from iskambil.sabitler import DEC_MAP


def _dec(code, v=None):
    if v is None:
        return DEC_MAP.get(code.upper(), 4)
    if code.upper() in DEC_MAP and v >= 100:
        return 0
    return 4 if abs(v) < 10 else 2

def _fmt(v, d=2):
    s = f"{v:,.{d}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")

def _sf(t):
    if t is None:
        return None
    try:
        v = float(str(t).strip().replace(",", "."))
        return v if v > 0 else None
    except Exception:
        return None

def _si(t, default=1):
    try:
        v = int(float(str(t).strip().replace(",", ".")))
        return v if v > 0 else default
    except Exception:
        return default

def _num_tr(t):
    """Türkçe ve İngilizce biçimli sayıları okur:
    '5.432,10' -> 5432.1 · '5,432.10' -> 5432.1 · '12,5' -> 12.5 · '1.000' -> 1000."""
    if t is None:
        return None
    if isinstance(t, (int, float)):
        return float(t) if t > 0 else None
    s = re.sub(r"[^\d.,]", "", str(t))
    if not s or not re.search(r"\d", s):
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", "") if s.count(",") > 1 else s.replace(",", ".")
    elif s.count(".") > 1:
        s = s.replace(".", "")
    elif "." in s:
        whole, frac = s.split(".")
        if len(frac) == 3 and whole.strip("0"):
            s = whole + frac          # '1.000' → 1000 (Türkçe binlik)
    try:
        v = float(s)
        return v if v > 0 else None
    except Exception:
        return None


def _signed(t):
    """'%-1,25' → -1.25 · '%0,00' → 0.0 · sayı → kendisi"""
    if isinstance(t, (int, float)):
        return float(t)
    v = _num_tr(t)
    if v is None:
        return 0.0 if re.search(r"\d", str(t or "")) else None
    return -v if re.search(r"[-−]", str(t or "")) else v


def _parse_date(txt):
    """'15.11.2026', '15/11/2026', '2026-11-15' → date; boş → bugün; geçersiz → None."""
    t = (txt or "").strip()
    if not t:
        return dt.date.today()
    for f in ("%d.%m.%Y", "%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d.%m.%y"):
        try:
            return dt.datetime.strptime(t, f).date()
        except ValueError:
            pass
    return None


def _fmt_date(it):
    raw = it.get("date") or it.get("added") or ""
    try:
        return dt.date.fromisoformat(raw).strftime("%d.%m.%Y")
    except ValueError:
        return "—"


def _parse_amount(txt):
    raw = (txt or "").strip()
    if not raw or raw in {".", ",", "+", "-"}:
        return None
    return _num_tr(raw)


def _qty(v):
    """Miktarı gereksiz sıfırlar olmadan göster: 2 → '2', 0,5 → '0,5'."""
    s = _fmt(v, 4).rstrip("0").rstrip(",")
    return s or "0"


def _signed_tr(v, d=2, suffix=""):
    """+1.234,50 / −12,30 biçiminde işaretli Türkçe sayı."""
    if v is None:
        return "—"
    return f"{'+' if v >= 0 else '−'}{_fmt(abs(v), d)}{suffix}"


def _pct(v):
    return "—" if v is None else f"{'+' if v >= 0 else '−'}%{_fmt(abs(v), 2)}"


def _ago(ts):
    """Kayıt zamanı: bugünse '14:30', değilse '05.12 14:30'."""
    t = time.localtime(ts)
    if time.strftime("%Y%m%d", t) == time.strftime("%Y%m%d"):
        return time.strftime("%H:%M", t)
    return time.strftime("%d.%m %H:%M", t)


def _load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _save_json(path, data):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)   # yarım yazılmış dosya kalmasın
    except Exception as e:
        print("Kaydetme hatası:", e)


def _friendly_err(e):
    """Ağ hatalarını kullanıcının anlayacağı Türkçe açıklamaya çevirir."""
    t = str(e)
    low = t.lower()
    if "certificate has expired" in low:
        return ("Sitenin SSL (güvenlik) sertifikasının süresi dolmuş; güvenli bağlantı "
                "kurulamıyor. Bu, site sahibinin düzeltmesi gereken bir sorun")
    if "certificate_verify_failed" in low or isinstance(e, requests.exceptions.SSLError):
        return "Sitenin güvenlik sertifikası doğrulanamadı; güvenli bağlantı kurulamıyor"
    if isinstance(e, requests.exceptions.ConnectTimeout):
        return "Siteye bağlanılamadı (zaman aşımı; site kapalı ya da erişim engelli olabilir)"
    if isinstance(e, requests.exceptions.ReadTimeout) or "read timed out" in low:
        return "Site bağlandı ama yanıtı çok geç gönderdi (zaman aşımı)"
    if "name or service not known" in low or "getaddrinfo failed" in low \
            or "nameresolution" in low.replace(" ", ""):
        return "Site adresi çözülemedi (DNS); internet bağlantısını kontrol edin"
    if isinstance(e, requests.exceptions.ConnectionError):
        return "Siteye bağlanılamadı (bağlantı reddedildi ya da kesildi)"
    if isinstance(e, requests.exceptions.HTTPError):
        return f"Site hata döndürdü: {t[:120]}"
    return t[:220]
