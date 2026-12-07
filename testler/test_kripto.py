"""BtcTurk yanıtını okuma (internet gerekmez)."""
import pytest

from iskambil.veri.kripto import _cfmt, _compact, _parse_btcturk

YANIT = {"data": [
    {"pair": "BTCTRY", "numeratorSymbol": "BTC", "denominatorSymbol": "TRY", "last": 3000000,
     "bid": 2999000, "ask": 3001000, "dailyPercent": -1.5, "low": 2950000, "high": 3050000,
     "volume": 10, "average": 3000000, "timestamp": 1796000000000},
    {"pair": "USDTTRY", "numeratorSymbol": "USDT", "denominatorSymbol": "TRY", "last": 42,
     "dailyPercent": 0.1, "volume": 1000000, "average": 42, "timestamp": 1796000000000},
    {"pair": "BTCUSDT", "numeratorSymbol": "BTC", "denominatorSymbol": "USDT", "last": 71000},
]}


def test_yalniz_tl_ciftleri_hacme_gore():
    rows, usdt = _parse_btcturk(YANIT)
    assert usdt == 42
    assert [r["code"] for r in rows] == ["USDT", "BTC"]        # 42 Mn > 30 Mn hacim
    btc = rows[1]
    assert btc["name"] == "Bitcoin"
    assert btc["usd"] == pytest.approx(3000000 / 42)
    assert btc["chg"] == -1.5


def test_bos_yanit_hata_verir():
    with pytest.raises(ValueError):
        _parse_btcturk({"data": []})


def test_bicimler():
    assert _cfmt(3013681) == "3.013.681,00"
    assert _cfmt(0.00001234) == "0,00001234"
    assert _compact(2_500_000_000) == "2,50 Mr"
