"""Kaynak doğrulama (Ayarlar → Kaynaklar)."""
import datetime as dt
from xml.etree import ElementTree as ET

from iskambil.sabitler import DEMO
from iskambil.veri.doviz import _fetch_frank, _fetch_tcmb, _frank_get, _tcmb_get
from iskambil.veri.kripto import _fetch_binance, _fetch_crypto
from iskambil.yardimci import _fmt, _sf, _si


# ── Kaynak doğrulama ─────────────────────────────────────────────────────────
OK, WARN, FAIL = "ok", "warn", "fail"
VERIFY_AUTO_MS = 30 * 60_000
VERIFY_TIMEOUT_S = 45


def _last_business_day(now, cutoff_hm):
    d = now.date()
    if (now.hour, now.minute) < cutoff_hm:
        d -= dt.timedelta(days=1)
    while d.weekday() >= 5:
        d -= dt.timedelta(days=1)
    return d


def _prev_business_day(d):
    d -= dt.timedelta(days=1)
    while d.weekday() >= 5:
        d -= dt.timedelta(days=1)
    return d


def _daily_status(data_date, now, cutoff_hm, what):
    exp = _last_business_day(now, cutoff_hm)
    if data_date >= exp:
        return OK, f"{what} güncel"
    if data_date >= _prev_business_day(exp):
        return WARN, f"{what} 1 iş günü geride (resmi tatil ya da yayın gecikmesi olabilir)"
    return FAIL, f"{what} eski: {data_date.strftime('%d.%m.%Y')} (beklenen {exp.strftime('%d.%m.%Y')})"


def _live_status(when, now, ok_min, warn_min):
    age = max(0.0, (now - when).total_seconds() / 60)
    if age < 1:
        return OK, "az önce güncellenmiş"
    if age <= ok_min:
        return OK, f"{age:.0f} dk önce güncellenmiş"
    if age <= warn_min:
        return WARN, f"{age / 60:.1f} saat önce güncellenmiş"
    return FAIL, f"{age / 60:.1f} saattir güncellenmemiş"




def _check_tcmb(now):
    if DEMO:
        b, a, d = _fetch_tcmb()
        return OK, d, "Demo verisi", {"usd": b["USD"]}, f"USD {_fmt(a['USD'], 4)} ₺"
    r = _tcmb_get()
    root = ET.fromstring(r.content)
    d = root.attrib.get("Tarih", "") or ""
    bid, ask = {}, {}
    for cur in root.findall("Currency"):
        if (cur.attrib.get("CurrencyCode") or "").upper() == "USD":
            unit = _si(cur.findtext("Unit"), 1)
            bid["USD"] = (_sf(cur.findtext("ForexBuying")) or 0) / unit
            ask["USD"] = (_sf(cur.findtext("ForexSelling")) or 0) / unit
    if not d or not bid.get("USD"):
        return FAIL, d or "—", "Bülten okundu ama tarih / USD bulunamadı", {}, ""
    day = dt.datetime.strptime(d, "%d.%m.%Y").date()
    st, msg = _daily_status(day, now, (15, 45), "Günlük bülten")
    return st, d, msg, {"usd": (bid["USD"] + ask["USD"]) / 2}, f"USD {_fmt(ask['USD'], 4)} ₺"


def _check_frank(now):
    if DEMO:
        usd = _fetch_frank("USD")["TRY"]
        return OK, "—", "Demo verisi", {"usd": usd}, f"USD {_fmt(usd, 4)} ₺"
    j = _frank_get("latest", {"from": "USD", "to": "TRY"})
    day = dt.date.fromisoformat(j["date"])
    usd = float(j["rates"]["TRY"])
    st, msg = _daily_status(day, now, (18, 15), "ECB referans kuru")
    return st, day.strftime("%d.%m.%Y"), msg, {"usd": usd}, f"USD {_fmt(usd, 4)} ₺"


def _check_btcturk(now):
    rows, _src, _fb = _fetch_crypto()
    usdt = next((r["last"] for r in rows if r["code"] == "USDT"), None)
    btc = next((r for r in rows if r["code"] == "BTC"), None)
    vals = {"usd": usdt} if usdt else {}       # 1 USDT ≈ 1 dolar → kur tutarlılığı
    sample = f"{len(rows)} coin" + (f" · BTC {_fmt(btc['last'], 0)} ₺" if btc else "")
    w = dt.datetime.fromtimestamp(max(r["ts"] for r in rows))
    st, msg = _live_status(w, now, 10, 60)      # kripto 7/24 işlem görür
    return st, w.strftime("%d.%m %H:%M"), f"Anlık fiyat {msg}", vals, sample


def _check_binance(now):
    if DEMO:
        return OK, "—", "Demo verisi", {}, ""
    d = _fetch_binance()
    return OK, "—", "Anlık fiyat okundu", {}, f"BTC {_fmt(d['BTC']['last'], 0)} ₺"


# (ad, ne için kullanılıyor, kontrol fonksiyonu)
VERIFY_BUILTIN = [
    ("TCMB", "Döviz", _check_tcmb),
    ("Frankfurter (ECB)", "Döviz · Döviz grafiği", _check_frank),
    ("BtcTurk", "Kripto · Kripto grafiği", _check_btcturk),
    ("Binance", "Özet: Bitcoin / Ethereum", _check_binance),
]

CROSS = {"usd": ("Dolar", 3.0)}


def _cross_check(results):
    import statistics
    notes = {}
    for key, (label, lim) in CROSS.items():
        pts = {n: r["vals"][key] for n, r in results.items()
               if r.get("vals") and r["vals"].get(key)}
        if len(pts) < 2:
            continue
        med = statistics.median(pts.values())
        for n, v in pts.items():
            dev = (v - med) / med * 100
            if abs(dev) > lim:
                notes.setdefault(n, []).append(
                    f"{label} diğer kaynaklardan %{abs(dev):.1f} {'yüksek' if dev > 0 else 'düşük'}")
    return notes
