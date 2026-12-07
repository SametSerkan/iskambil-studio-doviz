"""Hata bildirimi: kişisel bilgiler gizlenir, adres sınırı aşılmaz."""
import os
from urllib.parse import parse_qs, urlsplit

import iskambil.geribildirim as gb


def test_ev_klasoru_ve_kullanici_adi_gizlenir():
    home = os.path.expanduser("~")
    user = os.path.basename(home)
    t = gb.gizle(f'File "{home}/proje/a.py", line 3 — kullanıcı {user} için hata')
    assert home not in t
    assert '"~/proje/a.py"' in t
    if len(user) > 2:
        assert user not in t.replace("<kullanıcı>", "")


def test_adres_hazir_doldurulur(tmp_path, monkeypatch):
    log = tmp_path / "hata.log"
    log.write_text("\n=== 2026-12-07 ===\nTraceback: boom\n" * 2000, encoding="utf-8")
    monkeypatch.setattr(gb, "LOG_FILE", str(log))
    monkeypatch.setattr(gb, "GITHUB_REPO", "ornek/depo")
    url = gb.bildirim_adresi("hata")
    assert url.startswith("https://github.com/ornek/depo/issues/new?")
    assert len(url) <= gb.URL_MAX
    q = parse_qs(urlsplit(url).query)
    assert q["template"] == ["hata.yml"]
    assert q["surum"] == [gb.VERSION]
    assert "Traceback: boom" in q["kayit"][0]


def test_oneri_ve_depo_yoksa(monkeypatch):
    monkeypatch.setattr(gb, "GITHUB_REPO", "ornek/depo")
    assert "template=oneri.yml" in gb.bildirim_adresi("oneri")
    monkeypatch.setattr(gb, "GITHUB_REPO", "")
    assert gb.bildirim_adresi("hata") is None


def test_kayit_yoksa_bos(tmp_path):
    assert gb.son_kayit(path=str(tmp_path / "yok.log")) == ""
