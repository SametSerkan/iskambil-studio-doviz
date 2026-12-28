import datetime as dt

from iskambil.veri.degisim import change, record, since_text

D1, D2, D4 = dt.date(2026, 12, 1), dt.date(2026, 12, 2), dt.date(2026, 12, 4)


def test_ilk_gun_degisim_yok():
    s = {}
    assert record(s, "a", {"gram": 100.0}, D1)
    assert change(s, "a", "gram", D1) is None


def test_onceki_gunun_son_fiyatina_gore():
    s = {}
    record(s, "a", {"gram": 90.0}, D1)
    record(s, "a", {"gram": 100.0}, D1)
    record(s, "a", {"gram": 101.0}, D2)
    record(s, "a", {"gram": 102.0}, D2)
    pct, day = change(s, "a", "gram", D2)
    assert round(pct, 6) == 2.0 and day == D1
    assert since_text(day, D2) == "düne göre"


def test_arada_gun_varsa_tarih_yazilir():
    s = {}
    record(s, "a", {"gram": 100.0}, D2)
    record(s, "a", {"gram": 99.0}, D4)
    pct, day = change(s, "a", "gram", D4)
    assert round(pct, 6) == -1.0 and since_text(day, D4) == "02.12 fiyatına göre"


def test_kaynaklar_ayri_ve_bozuk_kayit():
    s = {"a": {"gram": "bozuk"}, "b": 5}
    record(s, "a", {"gram": 100.0}, D2)
    record(s, "b", {"gram": 0}, D2)
    assert change(s, "a", "gram", D2) is None
    assert change(s, "c", "gram", D2) is None
