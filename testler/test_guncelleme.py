"""Sürüm karşılaştırma ve güvenli güncelleme kuralları."""
import sys

import iskambil.veri.guncelleme as g
from iskambil.sabitler import GITHUB_REPO, VERSION


def test_surum_karsilastirma():
    assert g._ver_tuple("1.10.0") > g._ver_tuple("1.9.3")
    assert g._ver_tuple("v2.0") > g._ver_tuple("1.99.99")
    assert g._ver_tuple(VERSION) >= (1, 0, 0)


def test_yalniz_kendi_deposundan_guncellenir(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(g.sys, "platform", "win32")
    ok = f"https://github.com/{GITHUB_REPO}/releases/download/v9.0.0/IskambilStudio.exe"
    assert g._can_self_update({"exe": ok})
    assert not g._can_self_update({"exe": "https://kotu-site.com/IskambilStudio.exe"})
    assert not g._can_self_update({"exe": f"https://github.com/baskasi/{GITHUB_REPO}/x.exe"})
    assert not g._can_self_update(None)


def test_python_ile_calisirken_kendini_guncellemez(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    ok = f"https://github.com/{GITHUB_REPO}/releases/download/v9.0.0/IskambilStudio.exe"
    assert not g._can_self_update({"exe": ok})


def _rel(*names):
    base = f"https://github.com/{GITHUB_REPO}/releases/download/v9.0.0/"
    return {"tag_name": "v9.0.0", "assets": [
        {"name": n, "browser_download_url": base + n, "size": 5_000_000,
         "digest": "sha256:" + "a" * 64} for n in names]}


def test_surum_dosyalari_ayirt_edilir():
    info = g._parse_release(_rel("IskambilStudio-Kurulum.exe", "IskambilStudio.exe"))
    assert info["version"] == "9.0.0"
    assert info["exe"].endswith("/IskambilStudio.exe")
    assert info["setup"].endswith("/IskambilStudio-Kurulum.exe")
    eski = g._parse_release(_rel("IskambilStudio.exe"))     # 1.1.x sürümleri: kurulum yok
    assert eski["exe"].endswith("/IskambilStudio.exe") and eski["setup"] is None


def test_kurulu_surum_kurulum_programiyla_guncellenir(monkeypatch, tmp_path):
    exe = tmp_path / "IskambilStudio.exe"
    exe.write_bytes(b"x")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(g.sys, "platform", "win32")
    monkeypatch.setattr(g.sys, "executable", str(exe))
    info = g._parse_release(_rel("IskambilStudio-Kurulum.exe", "IskambilStudio.exe"))
    assert g._update_mode(info) == "exe"                    # taşınabilir
    (tmp_path / "unins000.exe").write_bytes(b"x")
    assert g._update_mode(info) == "setup"                  # kurulu
    info_eski = g._parse_release(_rel("IskambilStudio.exe"))
    assert g._update_mode(info_eski) == "exe"               # kurulum dosyası yoksa exe
