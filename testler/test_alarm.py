"""Fiyat alarmı koşulları."""
import pytest

from iskambil.veri.alarm import clean, distance_pct, evaluate, new_alarm, set_active


def test_ustune_cikinca_bir_kez_calar():
    a = new_alarm("fx", "USD", "ust", 52, price=50.9)
    assert not evaluate(a, 51.5)
    assert evaluate(a, 52.1)              # eşik geçildi → çalar
    assert not a["active"]                # bir kezlik alarm kapanır
    assert not evaluate(a, 53)            # bir daha çalmaz
    assert a["fired_count"] == 1


def test_kurulurken_kosul_zaten_saglaniyorsa_hemen_calmaz():
    a = new_alarm("fx", "USD", "ust", 50, price=50.9)
    assert not evaluate(a, 51)            # zaten üstündeydi
    assert not evaluate(a, 49.8)          # altına indi → silah kuruldu
    assert evaluate(a, 50.2)              # yeniden geçti → çalar


def test_altina_inince_ve_tekrarli():
    a = new_alarm("crypto", "BTC", "alt", 2_300_000, repeat=True, price=2_400_000)
    assert evaluate(a, 2_290_000)
    assert a["active"]                    # tekrarlı alarm açık kalır
    assert not evaluate(a, 2_280_000)     # eşiğin altında kaldıkça tekrar çalmaz
    assert not evaluate(a, 2_310_000)     # yukarı çıktı → yeniden kuruldu
    assert evaluate(a, 2_250_000)
    assert a["fired_count"] == 2


def test_kapali_alarm_calmaz_acilinca_yeniden_kurulur():
    a = new_alarm("gold", "gram", "ust", 6000, price=5400)
    set_active(a, False)
    assert not evaluate(a, 6100)
    set_active(a, True)                   # açıldığında koşul zaten sağlanıyor
    assert not evaluate(a, 6200)
    assert not evaluate(a, 5900)
    assert evaluate(a, 6050)


def test_hedefe_uzaklik():
    up = new_alarm("fx", "USD", "ust", 55, price=50)
    down = new_alarm("fx", "USD", "alt", 45, price=50)
    assert distance_pct(up, 50) == pytest.approx(10)
    assert distance_pct(down, 50) == pytest.approx(10)
    assert distance_pct(up, None) is None


def test_gecersiz_alarm():
    with pytest.raises(ValueError):
        new_alarm("fx", "USD", "yan", 50)
    with pytest.raises(ValueError):
        new_alarm("fx", "USD", "ust", 0)


def test_bozuk_kayitlar_atilir():
    ok = new_alarm("fx", "USD", "ust", 52)
    assert clean([ok, {"op": "ust"}, "x", {"kind": "fx", "code": "EUR", "op": "alt",
                                           "value": -1}]) == [ok]
    assert clean(None) == []
