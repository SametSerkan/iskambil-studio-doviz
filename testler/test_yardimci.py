"""Sayı ve tarih okuma / biçimlendirme."""
import datetime as dt

import pytest

from iskambil.yardimci import _fmt, _num_tr, _parse_amount, _parse_date, _pct, _qty, _signed


@pytest.mark.parametrize("metin, beklenen", [
    ("5.432,10", 5432.10),      # Türkçe
    ("5,432.10", 5432.10),      # İngilizce
    ("12,5", 12.5),
    ("1.000", 1000.0),          # Türkçe binlik
    ("1.234.567", 1234567.0),
    ("0.5", 0.5),
    ("₺ 41,92", 41.92),
    ("%3,25", 3.25),
])
def test_sayi_okuma(metin, beklenen):
    assert _num_tr(metin) == pytest.approx(beklenen)


@pytest.mark.parametrize("metin", [None, "", "abc", "0", "-"])
def test_gecersiz_sayi(metin):
    assert _num_tr(metin) is None


def test_isaretli_degisim():
    assert _signed("%-1,25") == pytest.approx(-1.25)
    assert _signed("−0,40") == pytest.approx(-0.40)
    assert _signed("%0,00") == 0.0
    assert _signed(2.5) == 2.5


def test_turkce_bicim():
    assert _fmt(1234567.891, 2) == "1.234.567,89"
    assert _fmt(0.27613, 4) == "0,2761"
    assert _pct(3.2) == "+%3,20"
    assert _pct(-0.5) == "−%0,50"
    assert _qty(2.0) == "2"
    assert _qty(0.5) == "0,5"


def test_tutar_girisi():
    assert _parse_amount("100.000") == 100000
    assert _parse_amount(" ") is None
    assert _parse_amount(",") is None


def test_tarih():
    assert _parse_date("15.11.2026") == dt.date(2026, 11, 15)
    assert _parse_date("2026-11-15") == dt.date(2026, 11, 15)
    assert _parse_date("") == dt.date.today()
    assert _parse_date("31.02.2026") is None
