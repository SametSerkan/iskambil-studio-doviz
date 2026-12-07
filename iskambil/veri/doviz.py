"""Döviz: TCMB gösterge kurları ve Frankfurter (ECB)."""
import requests
import threading
import time
from xml.etree import ElementTree as ET

from iskambil.sabitler import CURRENCIES, FRANK_URLS, HDRS, TCMB_URL
from iskambil.yardimci import _sf, _si


def _frank_get(path, params):
    last = None
    for url in FRANK_URLS:
        try:
            r = requests.get(f"{url}/{path}", params=params, headers=HDRS, timeout=12)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            last = e
    raise RuntimeError(f"Frankfurter erişilemedi: {last}")


def _fetch_frank(base):
    """1 birim 'base' için kurlar."""
    rates = dict(_frank_get("latest", {"from": base}).get("rates", {}))
    rates[base] = 1.0
    return rates


# ── Döviz: TCMB ───────────────────────────────────────────────────────────────
# TCMB sunucusu aynı adresten eşzamanlı gelen ikinci bağlantıyı kesebiliyor; tüm
# istekler tek kilitten geçer ve kesilen bağlantı bir kez daha denenir.
_TCMB_NET_LOCK = threading.Lock()


def _tcmb_get():
    with _TCMB_NET_LOCK:
        last = None
        for attempt in range(2):
            if attempt:
                time.sleep(2.0)
            try:
                r = requests.get(TCMB_URL, headers=HDRS, timeout=(15, 30))
                r.raise_for_status()
                return r
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
                last = e
        raise last


def _fetch_tcmb():
    r = _tcmb_get()
    root = ET.fromstring(r.content)
    ds = root.attrib.get("Tarih", "") or root.attrib.get("Date", "") or ""
    bid = {"TRY": 1.0}
    ask = {"TRY": 1.0}
    for cur in root.findall("Currency"):
        code = (cur.attrib.get("CurrencyCode") or "").upper()
        if not code:
            continue
        unit = _si(cur.findtext("Unit"), 1)
        bv = _sf(cur.findtext("ForexBuying")) or _sf(cur.findtext("BanknoteBuying"))
        av = _sf(cur.findtext("ForexSelling")) or _sf(cur.findtext("BanknoteSelling"))
        if not bv and not av:
            continue
        bv = bv or av
        av = av or bv
        bid[code] = bv / unit
        ask[code] = av / unit
    return bid, ask, ds


def _conv_tcmb(amount, base, bid, ask):
    """'amount' birim 'base' paranın her dövizdeki (alış, satış) karşılığı.
    bid/ask: 1 birim döviz kaç ₺."""
    base = base.upper()
    ob, os_ = {}, {}
    for code, *_ in CURRENCIES:
        t = code.upper()
        if t == base:
            ob[t] = os_[t] = amount
            continue
        if base not in bid:
            raise ValueError(f"'{base}' bu kaynakta bulunamadı")
        if t not in bid:
            ob[t] = os_[t] = None
            continue
        if base == "TRY":
            bv, sv = amount / ask[t], amount / bid[t]
        elif t == "TRY":
            bv, sv = amount * bid[base], amount * ask[base]
        else:
            bv, sv = (amount * bid[base]) / ask[t], (amount * ask[base]) / bid[t]
        if bv > sv:
            bv, sv = sv, bv
        ob[t], os_[t] = bv, sv
    return ob, os_


def _frank_spread(mid, base, sp=0.01):
    ob, os_ = {}, {}
    for code, *_ in CURRENCIES:
        m = (mid or {}).get(code)
        if m is None:
            ob[code] = os_[code] = None
        elif code == base:
            ob[code] = os_[code] = m
        else:
            b, s = sorted((m * (1 - sp), m * (1 + sp)))
            ob[code], os_[code] = b, s
    return ob, os_
