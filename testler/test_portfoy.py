import pytest

from iskambil.veri.portfoy import (
    available, distribution, export_csv, make_backup, read_backup, record_day, sell, undo_sale)


def lot(i, qty, cost, date, code="USD"):
    return {"id": i, "kind": "fx", "code": code, "qty": qty, "cost": cost, "date": date}


LOTS = [lot("b", 5, 40.0, "2026-02-01"), lot("a", 10, 30.0, "2026-01-01")]


def test_sat_en_eski_alimdan_baslar():
    new, s = sell(LOTS, "fx", "USD", 12, 50.0, "2026-03-01")
    assert [(x["id"], x["qty"]) for x in new] == [("b", 3)]
    assert s["cost"] == 10 * 30 + 2 * 40
    assert s["profit"] == 12 * 50 - 380
    assert LOTS[0]["qty"] == 5                      # verilen liste değişmez


def test_geri_alinca_miktar_doner():
    new, s = sell(LOTS, "fx", "USD", 12, 50.0, "2026-03-01")
    back = {x["id"]: x["qty"] for x in undo_sale(new, s)}
    assert back == {"a": 10, "b": 5}


def test_eldekinden_fazlasi_satilamaz():
    assert available(LOTS, "fx", "USD", "2026-01-15") == 10
    with pytest.raises(ValueError):
        sell(LOTS, "fx", "USD", 11, 50.0, "2026-01-15")


def test_alis_fiyati_bilinmeyen_kara_katilmaz():
    _new, s = sell([lot("a", 2, None, "2026-01-01")], "fx", "USD", 1, 50.0, "2026-03-01")
    assert s["cost"] is None and s["profit"] is None


def test_dagilim_diger_grubu():
    lots = [lot(c, 1, 1.0, "2026-01-01", c) for c in ("A", "B", "C", "D")]
    prices = {"fx:A": 4, "fx:B": 3, "fx:C": 2, "fx:D": 1}
    assert distribution(lots, prices, lambda x: x["code"], limit=2) == [
        ("A", 4), ("B", 3), (None, 3)]


def test_gunluk_kayit():
    h = {}
    assert record_day(h, "2026-01-01", 10, 5)
    assert not record_day(h, "2026-01-01", 10, 5)


def test_csv_turkce_sayi_ve_formul(tmp_path):
    p = tmp_path / "a.csv"
    export_csv(p, [lot("a", 1.5, 30.0, "2026-01-01")], [], {"fx:USD": 40.0},
               lambda r: ("Döviz", "=tehlike"))
    text = p.read_text(encoding="utf-8-sig")
    assert "Döviz;'=tehlike;01.01.2026;1,5;30;40;60;15" in text


def test_yedek_dogrulanir():
    data = make_backup(LOTS, [], {}, [], ["x"])
    assert read_backup(data)[0] == LOTS
    with pytest.raises(ValueError):
        read_backup({"portfoy": []})
    data["portfoy"] = [{"id": "z"}]
    with pytest.raises(ValueError):
        read_backup(data)