"""Kurulu alarmın düzenlenmesi."""
import pytest

from iskambil.veri.alarm import edit_alarm, evaluate, new_alarm


def test_calan_alarm_duzenlenince_yeniden_acilir():
    a = new_alarm("gold", "gram", "ust", 100, price=90)
    assert evaluate(a, 101)
    edit_alarm(a, "ust", 110, True)
    assert a["active"] and a["armed"] and a["repeat"] and a["fired_at"] is None
    assert evaluate(a, 111)


def test_hedef_zaten_gecilmisse_hemen_calmaz():
    a = new_alarm("gold", "gram", "ust", 100, price=90)
    edit_alarm(a, "alt", 95, False)
    assert not a["armed"]
    assert not evaluate(a, 90)


def test_gecersiz_hedef():
    a = new_alarm("gold", "gram", "ust", 100)
    with pytest.raises(ValueError):
        edit_alarm(a, "ust", 0, False)