"""Kripto: BtcTurk herkese açık API."""
import requests

from iskambil.sabitler import HDRS
from iskambil.yardimci import _fmt


BTCTURK_URL = "https://api.btcturk.com/api/v2/ticker"
BTCTURK_OHLC_URL = "https://graph-api.btcturk.com/v1/ohlcs"
SRC_BTCTURK = "BtcTurk"
BINANCE_URL = "https://data-api.binance.vision/api/v3/ticker/24hr"
CRYPTO_TTL = 25
CRYPTO_AUTO_MS = 30_000
CRYPTO_TOP = ["BTC", "ETH", "XRP", "USDT", "SOL", "DOGE", "ADA", "AVAX", "TRX",
              "LINK", "LTC", "DOT"]
CRYPTO_NAMES = {
    "BTC": "Bitcoin", "ETH": "Ethereum", "XRP": "XRP", "USDT": "Tether (dolar)",
    "USDC": "USD Coin (dolar)", "SOL": "Solana", "DOGE": "Dogecoin", "ADA": "Cardano",
    "AVAX": "Avalanche", "TRX": "TRON", "DOT": "Polkadot", "LINK": "Chainlink",
    "LTC": "Litecoin", "SHIB": "Shiba Inu", "XLM": "Stellar", "ATOM": "Cosmos",
    "UNI": "Uniswap", "NEAR": "NEAR Protocol", "PEPE": "Pepe", "SUI": "Sui",
    "HBAR": "Hedera", "APT": "Aptos", "ARB": "Arbitrum", "OP": "Optimism",
    "ETC": "Ethereum Classic", "FIL": "Filecoin", "PAXG": "PAX Gold (altın)",
    "XAUT": "Tether Gold (altın)", "BONK": "Bonk", "FLOKI": "Floki", "RENDER": "Render",
    "INJ": "Injective", "AAVE": "Aave", "CHZ": "Chiliz", "SAND": "The Sandbox",
    "MANA": "Decentraland", "GALA": "Gala", "AXS": "Axie Infinity", "ALGO": "Algorand",
    "WIF": "dogwifhat", "ENA": "Ethena", "ONDO": "Ondo", "SEI": "Sei", "TIA": "Celestia",
    "WLD": "Worldcoin", "LDO": "Lido DAO", "GRT": "The Graph", "QNT": "Quant",
    "XTZ": "Tezos", "EOS": "EOS", "NEO": "NEO", "DASH": "Dash", "FET": "Fetch.ai",
    "IMX": "Immutable", "STX": "Stacks", "CRV": "Curve", "COMP": "Compound",
    "SNX": "Synthetix", "BAT": "Basic Attention Token", "ENJ": "Enjin", "APE": "ApeCoin",
    "JUP": "Jupiter", "PYTH": "Pyth Network", "POL": "Polygon", "RUNE": "THORChain",
    "TRUMP": "Official Trump", "HYPE": "Hyperliquid", "MNT": "Mantle", "KAVA": "Kava",
}


def _cfmt(v):
    """Kripto fiyatı: 3.013.681,00 · 84,0940 · 0,00001234 gibi değere uygun basamak."""
    if v is None:
        return "—"
    a = abs(v)
    if a >= 100:
        return _fmt(v, 2)
    if a >= 1:
        return _fmt(v, 4)
    if a >= 0.01:
        return _fmt(v, 5)
    return _fmt(v, 8)


def _compact(v):
    if v is None:
        return "—"
    for lim, suf in ((1e9, " Mr"), (1e6, " Mn"), (1e3, " B")):
        if abs(v) >= lim:
            return _fmt(v / lim, 2) + suf
    return _fmt(v, 0)


def _parse_btcturk(j):
    """BtcTurk ticker JSON'u → (TL çiftleri, 1 USDT kaç ₺). Hacme göre sıralı."""
    data = j.get("data") if isinstance(j, dict) else None
    if not data:
        raise ValueError("BtcTurk: fiyat listesi boş geldi")
    usdt = next((float(x["last"]) for x in data
                 if x.get("pair") == "USDTTRY" and x.get("last")), None)
    out = []
    for x in data:
        if x.get("denominatorSymbol") != "TRY":
            continue
        code = (x.get("numeratorSymbol") or "").upper()
        try:
            last = float(x.get("last") or 0)
        except (TypeError, ValueError):
            continue
        if not code or last <= 0:
            continue

        def f(k):
            try:
                v = float(x.get(k))
                return v if v > 0 else None
            except (TypeError, ValueError):
                return None
        vol = f("volume") or 0.0
        out.append({"code": code, "name": CRYPTO_NAMES.get(code, ""), "last": last,
                    "bid": f("bid") or last, "ask": f("ask") or last,
                    "chg": float(x.get("dailyPercent") or 0), "low": f("low"),
                    "high": f("high"), "vol_try": vol * (f("average") or last),
                    "usd": last / usdt if usdt else None,
                    "ts": (x.get("timestamp") or 0) / 1000})
    if not out:
        raise ValueError("BtcTurk: TL çifti bulunamadı")
    out.sort(key=lambda r: -r["vol_try"])
    return out, usdt


def _fetch_btcturk():
    r = requests.get(BTCTURK_URL, headers={**HDRS, "Accept": "application/json"}, timeout=15)
    r.raise_for_status()
    return _parse_btcturk(r.json())


def _fetch_crypto():
    """Dönüş: (satırlar, kaynak, yedek_mi)."""
    rows, _u = _fetch_btcturk()
    return rows, SRC_BTCTURK, False


def _fetch_binance_coin(code):
    """Tek bir coin: {"last", "chg", "usd"}; Binance'te TL paritesi yoksa None."""
    def one(symbol):
        r = requests.get(BINANCE_URL, headers=HDRS, timeout=15, params={"symbol": symbol})
        if r.status_code == 400:          # böyle bir parite yok
            return None
        r.raise_for_status()
        return r.json()

    tl = one(code + "TRY")
    if not tl:
        return None
    usd = one(code + "USDT")
    return {"last": float(tl["lastPrice"]), "chg": float(tl["priceChangePercent"]),
            "usd": float(usd["lastPrice"]) if usd else None}


def _fetch_binance():
    """Özet kartları için BTC ve ETH: {"BTC": {"last", "chg", "usd"}, ...}"""
    r = requests.get(BINANCE_URL, headers=HDRS, timeout=15, params={
        "symbols": '["BTCTRY","ETHTRY","BTCUSDT","ETHUSDT"]'})
    r.raise_for_status()
    px = {x["symbol"]: x for x in r.json()}
    return {c: {"last": float(px[c + "TRY"]["lastPrice"]),
                "chg": float(px[c + "TRY"]["priceChangePercent"]),
                "usd": float(px[c + "USDT"]["lastPrice"])} for c in ("BTC", "ETH")}
