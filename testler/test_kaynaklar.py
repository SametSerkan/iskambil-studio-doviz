"""Linkten kaynak ekleme: HTML tablolarını okuma ve sütun eşleştirme."""
import pytest

from iskambil.veri.kaynaklar import (
    _extract, _html_tables, _match_fx, _match_gold, _norm_pairs, _norm_rows, _numeric_cols,
    _useful_tables)

SAYFA = """<html><head><script>var x = "<table><tr><td>1</td></tr></table>";</script></head>
<body><table>
<tr><th>Altın</th><th>Alış</th><th>Satış</th></tr>
<tr><td>Gram Altın</td><td>5.432,10</td><td>5.470,25</td></tr>
<tr><td>22 Ayar Gram</td><td>4.900,00</td><td>5.000,00</td></tr>
<tr><td>Çeyrek Altın</td><td>8.910,00</td><td>9.020,00</td></tr>
<tr><td>Cumhuriyet Altını</td><td>36.400,00</td><td>36.900,00</td></tr>
</table>
<table><tr><th>Kod</th><th>Son</th><th>%</th></tr>
<tr><td>THYAO</td><td>312,50</td><td>-1,20</td></tr>
<tr><td>ASELS</td><td>152,30</td><td>2,05</td></tr></table>
<table><tr><td>menü</td></tr></table></body></html>"""


def test_tablolar_bulunur_script_atlanir():
    t = _html_tables(SAYFA)
    assert len(t) == 3
    assert t[0][1] == ["Gram Altın", "5.432,10", "5.470,25"]


def test_yalniz_sayili_tablolar():
    assert len(_useful_tables(SAYFA)) == 2
    assert _numeric_cols(_useful_tables(SAYFA)[0]) == [1, 2]


def test_altin_eslestirme():
    rows = _useful_tables(SAYFA)[0]
    d = _extract("gold", rows, {"name": 0, "buy": 1, "sell": 2})
    assert d["gram"] == pytest.approx((5432.10, 5470.25))   # 22 ayar gram karışmaz
    assert d["ceyrek"] == pytest.approx((8910, 9020))
    assert d["ata"] == pytest.approx((36400, 36900))


def test_borsa_eslestirme():
    rows = _useful_tables(SAYFA)[1]
    d = _extract("borsa", rows, {"name": 0, "buy": 1, "chg": 2})
    assert [r["code"] for r in d] == ["THYAO", "ASELS"]
    assert d[0]["chg"] == pytest.approx(-1.2)
    # altın tablosu borsa diye seçilirse (kod sütunu yok) hiçbir şey eşleşmez
    assert _extract("borsa", _useful_tables(SAYFA)[0], {"name": 0, "buy": 1}) == []


@pytest.mark.parametrize("ad, kod", [("Amerikan Doları", "USD"), ("USD/TRY", "USD"),
                                     ("Euro", "EUR"), ("İngiliz Sterlini", "GBP"),
                                     ("Kanada Doları", "CAD"), ("Avustralya Doları", "AUD"),
                                     ("İsviçre Frangı", "CHF"), ("Gram Altın", None)])
def test_doviz_adi(ad, kod):
    assert _match_fx(ad) == kod


@pytest.mark.parametrize("ad, anahtar", [("Gram Altın", "gram"), ("Has Altın", "gram"),
                                         ("Çeyrek", "ceyrek"), ("Yarım Altın", "yarim"),
                                         ("Tam Altın", "tam"), ("Ata Altın", "ata"),
                                         ("ONS", "ons"), ("14 Ayar Bilezik", None)])
def test_altin_adi(ad, anahtar):
    assert _match_gold(ad) == anahtar


def test_eklenti_ciktisi_normallesir():
    assert _norm_pairs({"gram": ("5.470,25", 5432.1)}) == {"gram": (5432.1, 5470.25)}
    assert _norm_pairs({"USD": 42}) == {"USD": (42.0, 42.0)}
    r = _norm_rows([{"kod": "abc", "son": "12,5", "degisim": "-1,2"}, {"kod": "", "son": 1}])
    assert r == [{"code": "ABC", "last": 12.5, "chg": -1.2, "low": None, "high": None,
                  "close": None}]
