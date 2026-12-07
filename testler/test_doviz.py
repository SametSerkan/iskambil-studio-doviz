"""Kur çevirme hesapları (internet gerekmez)."""
import pytest

from iskambil.veri.doviz import _conv_tcmb, _frank_spread

BID = {"TRY": 1.0, "USD": 41.8, "EUR": 48.5}
ASK = {"TRY": 1.0, "USD": 42.0, "EUR": 48.7}


def test_tl_den_dolara():
    alis, satis = _conv_tcmb(4200, "TRY", BID, ASK)
    assert alis["USD"] == pytest.approx(4200 / 42.0)     # dolar alırken satış kuru
    assert satis["USD"] == pytest.approx(4200 / 41.8)
    assert alis["TRY"] == satis["TRY"] == 4200


def test_dolardan_tl_ye():
    alis, satis = _conv_tcmb(100, "USD", BID, ASK)
    assert alis["TRY"] == pytest.approx(4180)
    assert satis["TRY"] == pytest.approx(4200)


def test_capraz_kur_alis_satistan_kucuk():
    alis, satis = _conv_tcmb(1, "EUR", BID, ASK)
    assert alis["USD"] < satis["USD"]


def test_olmayan_para_birimi_bos_kalir():
    alis, _ = _conv_tcmb(1, "TRY", BID, ASK)
    assert alis["GBP"] is None


def test_ecb_makasi():
    alis, satis = _frank_spread({"USD": 1.0, "TRY": 42.0}, "USD")
    assert alis["TRY"] == pytest.approx(42 * 0.99)
    assert satis["TRY"] == pytest.approx(42 * 1.01)
    assert alis["USD"] == satis["USD"] == 1.0
