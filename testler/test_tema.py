import pytest

pytest.importorskip("PySide6")          # GitHub'daki hızlı test ortamında arayüz kütüphanesi yok

from iskambil.arayuz import tema  # noqa: E402


def test_simge_yolu_tirnak_icinde():
    """Boşluklu klasör yolunda tırnaksız url() stil sayfasının tamamını bozuyordu."""
    assert 'url("%(arrow)s")' in tema.QSS


def test_tema_anahtarlari_ayni():
    keys = set(tema.THEMES["dark"])
    assert all(set(t) == keys for t in tema.THEMES.values())


def test_dolgular_bilinen_simgelere_ait():
    assert set(tema.FILLS) <= set(tema.ICONS)
