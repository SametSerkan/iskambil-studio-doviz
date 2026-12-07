"""Geçmiş fiyatlar (grafikler)."""
import datetime as dt
import requests
import time

from iskambil.sabitler import HDRS
from iskambil.veri.doviz import _frank_get
from iskambil.veri.kripto import BTCTURK_OHLC_URL


RANGES = [("1A", 31), ("3A", 92), ("6A", 183), ("1Y", 366), ("5Y", 1827)]
RANGE_DAYS = dict(RANGES)
RANGE_TEXT = {"1A": "1 ay", "3A": "3 ay", "6A": "6 ay", "1Y": "1 yıl", "5Y": "5 yıl"}


def _thin(pts, n=600):
    """Çok uzun serileri grafiğe sığacak kadar seyrelt (son nokta korunur)."""
    if len(pts) <= n:
        return pts
    step = len(pts) / n
    out = [pts[int(i * step)] for i in range(n)]
    if out[-1] is not pts[-1]:
        out.append(pts[-1])
    return out


def _fetch_fx_history(code, days):
    """1 birim 'code' kaç ₺ — ECB günlük referans kurları."""
    start = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    j = _frank_get(f"{start}..", {"from": code, "to": "TRY"})
    rates = j.get("rates") or {}
    pts = sorted((dt.datetime.fromisoformat(d), float(v["TRY"]))
                 for d, v in rates.items() if v.get("TRY"))
    if len(pts) < 2:
        raise ValueError(f"{code} için geçmiş kur bulunamadı")
    return pts


def _fetch_crypto_history(code, days):
    """BtcTurk günlük kapanışları (₺)."""
    to = int(time.time())
    frm = to - days * 86400
    last = None
    for pair in (f"{code}TRY", f"{code}_TRY"):
        try:
            r = requests.get(BTCTURK_OHLC_URL, headers={**HDRS, "Accept": "application/json"},
                             params={"pair": pair, "from": frm, "to": to}, timeout=15)
            r.raise_for_status()
            j = r.json()
            data = j.get("data") if isinstance(j, dict) else j
            pts = sorted((dt.datetime.fromtimestamp(int(x["time"])), float(x["close"]))
                         for x in (data or []) if x.get("close"))
            if len(pts) >= 2:
                return pts
            last = ValueError(f"{code} için geçmiş fiyat yok")
        except Exception as e:
            last = e
    raise ValueError(f"'{code}' için BtcTurk'te geçmiş fiyat bulunamadı ({last})")


def history_for(kind, code, rng_label):
    """Dönüş: (noktalar, başlık, birim, kaynak)."""
    days = RANGE_DAYS[rng_label]
    if kind == "fx":
        if code == "TRY":
            raise ValueError("TRY için grafik yok — başka bir para birimi seçin")
        return _thin(_fetch_fx_history(code, days)), f"{code} / TRY", "₺", "Frankfurter (ECB)"
    if kind == "crypto":
        return (_thin(_fetch_crypto_history(code, days)), f"{code} / TRY", "₺",
                "BtcTurk")
    raise ValueError("Bu tür için grafik yok")
