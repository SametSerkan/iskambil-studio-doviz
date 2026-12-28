"""Silinen yerleşik döviz kaynakları kullanılmaz."""
import pytest

pytest.importorskip("PySide6")

from iskambil.pencere import App                      # noqa: E402
from iskambil.sabitler import SRC_FRANK, SRC_TCMB     # noqa: E402


class Sahte:
    _has, _need, _fx_pairs = App._has, App._need, App._fx_pairs

    def __init__(self, *silinen):
        self._removed = set(silinen)

    def _src_by_label(self, lbl):
        return None

    def _get_tcmb(self, force=False):
        self._need("tcmb")
        return {"bid": {"USD": 1.0}, "ask": {"USD": 2.0}, "date": "x"}

    def _get_frank_try(self, force=False):
        self._need("ecb")
        return {"USD": (3.0, 4.0)}


def test_tcmb_silinince_ecb_kullanilir():
    pairs, used, _d, _fb = Sahte("tcmb")._fx_pairs(SRC_TCMB)
    assert used == SRC_FRANK and pairs["USD"] == (3.0, 4.0)


def test_ecb_silinince_tcmb_calisir():
    assert Sahte("ecb")._fx_pairs(SRC_TCMB)[1] == SRC_TCMB


def test_ikisi_de_silinince_hata():
    with pytest.raises(ValueError, match="Döviz kaynağı yok"):
        Sahte("tcmb", "ecb")._fx_pairs(SRC_TCMB)