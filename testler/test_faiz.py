"""Mevduat getirisi hesabı."""
import pytest

from iskambil.veri.faiz import _deposit_calc, _stopaj


def test_stopaj_vadeye_gore():
    assert _stopaj(32) == 17.5
    assert _stopaj(182) == 17.5
    assert _stopaj(183) == 15.0
    assert _stopaj(365) == 15.0
    assert _stopaj(366) == 10.0


def test_net_getiri():
    c = _deposit_calc(100_000, 42, 32)
    assert c["gross"] == pytest.approx(100_000 * 42 * 32 / 36500)        # 3.682,19
    assert c["tax"] == pytest.approx(c["gross"] * 0.175)
    assert c["net"] == pytest.approx(c["gross"] - c["tax"])
    assert c["total"] == pytest.approx(100_000 + c["net"])


def test_elle_stopaj():
    c = _deposit_calc(50_000, 40, 92, stopaj=0)
    assert c["tax"] == 0
    assert c["net"] == pytest.approx(c["gross"])
