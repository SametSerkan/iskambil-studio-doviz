"""İnternetsiz sahte veriler (ISKAMBIL_DEMO=1 ile test için)."""
import datetime as dt
import time

from iskambil.veri.kripto import CRYPTO_NAMES, SRC_BTCTURK


def _patch(fakes):
    """Aynı adı taşıyan fonksiyonu, onu içe aktarmış her iskambil modülünde değiştirir."""
    import sys
    for name, mod in list(sys.modules.items()):
        if name == "iskambil" or name.startswith("iskambil."):
            for k, v in fakes.items():
                if hasattr(mod, k):
                    setattr(mod, k, v)


def _install_demo():
    import random
    base = {"USD": 41.92, "EUR": 48.61, "GBP": 55.20, "CHF": 52.14, "JPY": 0.2761,
            "SAR": 11.17, "AED": 11.41, "CAD": 30.02, "AUD": 27.43, "RUB": 0.518}

    def jit(v, p=0.002):
        return v * (1 + random.uniform(-p, p))

    def fake_tcmb():
        bid, ask = {"TRY": 1.0}, {"TRY": 1.0}
        for k, v in base.items():
            m = jit(v)
            bid[k], ask[k] = m * 0.998, m * 1.002
        return bid, ask, "04.11.2026"

    def fake_frank(b):
        per = dict(base, TRY=1.0)
        return {k: per[b] / v for k, v in per.items()}

    cbase = {"BTC": 3013681.0, "ETH": 84094.0, "XRP": 104.2, "USDT": 50.74,
             "SOL": 7850.0, "DOGE": 8.12, "ADA": 30.4, "AVAX": 1105.0,
             "PEPE": 0.000412, "SHIB": 0.000613, "TRX": 13.9, "LINK": 702.0}

    def fake_crypto():
        out = []
        for i, (c, v) in enumerate(cbase.items()):
            last = jit(v, 0.01)
            out.append({"code": c, "name": CRYPTO_NAMES.get(c, ""), "last": last,
                        "bid": last * 0.999, "ask": last * 1.001,
                        "chg": random.uniform(-5, 5), "low": last * 0.97,
                        "high": last * 1.03, "vol_try": 9e8 / (i + 1),
                        "usd": last / 50.74, "ts": time.time()})
        return out, SRC_BTCTURK, False

    def fake_series(seed, days, startv):
        rnd = random.Random(seed + days)
        v, pts = startv, []
        t0 = dt.datetime.now() - dt.timedelta(days=days)
        for i in range(days):
            v *= 1 + rnd.gauss(0.0006, 0.012)
            pts.append((t0 + dt.timedelta(days=i), v))
        return pts

    def fake_page(url):
        return """<html><body><table>
        <tr><th>Altın</th><th>Alış</th><th>Satış</th><th>Değişim</th></tr>
        <tr><td>Gram Altın</td><td>5.432,10</td><td>5.470,25</td><td>%0,42</td></tr>
        <tr><td>Çeyrek Altın</td><td>8.910,00</td><td>9.020,00</td><td>%0,40</td></tr>
        <tr><td>Yarım Altın</td><td>17.820,00</td><td>18.040,00</td><td>%0,40</td></tr>
        <tr><td>Tam Altın</td><td>35.500,00</td><td>35.950,00</td><td>%0,39</td></tr>
        <tr><td>Cumhuriyet Altını</td><td>36.400,00</td><td>36.900,00</td><td>%0,38</td></tr>
        </table><table>
        <tr><th>Kod</th><th>Son</th><th>%</th></tr>
        <tr><td>ABC</td><td>12,50</td><td>-1,20</td></tr>
        <tr><td>XYZ</td><td>301,25</td><td>2,05</td></tr></table></body></html>"""

    _patch({
        "_fetch_tcmb": fake_tcmb, "_fetch_frank": fake_frank, "_fetch_crypto": fake_crypto,
        "_fetch_binance_coin": lambda code: {"last": 5_000.0, "chg": 1.0, "usd": 120.0},
        "_fetch_binance": lambda: {c: {"last": v, "chg": 1.0, "usd": v / 41.92}
                                   for c, v in (("BTC", 3_000_000.0), ("ETH", 100_000.0))},
        "_fetch_fx_history": lambda code, days: fake_series(sum(map(ord, code)), days,
                                                            base.get(code, 40) * 0.9),
        "_fetch_crypto_history": lambda code, days: fake_series(sum(map(ord, code)), days,
                                                                cbase.get(code, 100) * 0.9),
        "_fetch_page": fake_page,
    })
