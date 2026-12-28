import datetime as dt

from iskambil.veri.birikim import clean, clean_list, held, monthly_needed, months_left

TODAY = dt.date(2026, 12, 27)


def test_aylik_gereken():
    assert months_left(TODAY, dt.date(2027, 12, 27)) == 12
    assert months_left(TODAY, dt.date(2026, 12, 31)) == 1
    assert monthly_needed(1200, TODAY, dt.date(2027, 12, 27)) == 100
    assert monthly_needed(1200, TODAY, dt.date(2026, 12, 1)) is None


def test_bozuk_kayit_ayiklanir():
    assert clean([1]) == {}
    assert clean({"hedef": -5, "tarih": "dün"}) == {}
    assert clean({"hedef": 10, "tarih": "2027-01-01", "aylik": 5}) == {
        "hedef": 10, "tarih": "2027-01-01"}


def test_varlik_hedefi():
    goal = {"hedef": 10, "tur": "gold", "kod": "ceyrek"}
    assert clean(goal) == goal
    assert clean({"hedef": 10, "tur": "araba", "kod": "x"}) == {}
    lots = [{"kind": "gold", "code": "ceyrek", "qty": 2},
            {"kind": "gold", "code": "gram", "qty": 50},
            {"kind": "gold", "code": "ceyrek", "qty": 1.5}]
    assert held(lots, "gold", "ceyrek") == 3.5
    assert held(lots, "crypto", "ETH") == 0


def test_hedef_listesi_ve_eski_bicim():
    assert clean_list({}) == []
    assert clean_list({"hedef": 5}) == [{"hedef": 5, "id": "h0"}]
    rows = [{"id": "a", "hedef": 1, "ad": " Tatil "}, {"id": "b", "hedef": 2},
            {"id": "c", "hedef": 3, "tur": "crypto", "kod": "ETH", "ozette": False}, "bozuk"]
    assert clean_list({"hedefler": rows}) == [
        {"id": "a", "hedef": 1, "ad": "Tatil"},
        {"id": "c", "hedef": 3, "tur": "crypto", "kod": "ETH", "ozette": False}]
