"""Kullanıcı kaynakları: linkten eklenen tablolar ve eklentiler."""
import os
import re
import requests
import traceback

from iskambil.gunluk import _write_log
from iskambil.sabitler import CODES, GOLD_GRAM, HDRS, LINKS_FILE, PLUGIN_DIRS
from iskambil.yardimci import _load_json, _num_tr, _signed


# ═════════════════════════════════════════════════════════════════════════════
# Kullanıcı kaynakları: eklentiler (kaynaklar/*.py) ve linkten eklenen sayfalar
# ═════════════════════════════════════════════════════════════════════════════
# Uygulama, yerleşik olarak yalnızca resmi/açık API'leri kullanır. Altın ve borsa
# fiyatları için kullanıcı kendi kaynağını ekler:
#   1) Link: fiyatların HTML tablosunda durduğu bir sayfanın adresi; hangi sütunun
#      alış/satış olduğu bir kez seçilir.
#   2) Eklenti: kaynaklar klasörüne konan, AD / TUR / cek() tanımlayan bir .py dosyası.
KINDS_TR = {"doviz": "fx", "altin": "gold", "borsa": "borsa",
            "fx": "fx", "gold": "gold"}
KIND_LABEL = {"fx": "Döviz", "gold": "Altın", "borsa": "Borsa"}
KIND_BY_LABEL = {v: k for k, v in KIND_LABEL.items()}

# Döviz adlarından kod bulma (link kaynakları için)
FX_WORDS = [("USD", ("usd", "dolar", "dollar")), ("EUR", ("eur", "euro", "avro")),
            ("GBP", ("gbp", "sterlin", "pound")), ("CHF", ("chf", "frang", "frank")),
            ("JPY", ("jpy", "yen")), ("SAR", ("sar", "riyal")), ("AED", ("aed", "dirhem")),
            ("CAD", ("cad", "kanada")), ("AUD", ("aud", "avustralya")),
            ("RUB", ("rub", "ruble"))]
GOLD_WORDS = [("ceyrek", ("çeyrek", "ceyrek")), ("yarim", ("yarım", "yarim")),
              ("ata", ("cumhuriyet", "ata ", "ata altın", "ata altin")),
              ("tam", ("tam altın", "tam altin", "tam ")), ("ons", ("ons", "xau")),
              ("gram", ("gram", "has altın", "24 ayar"))]


def _match_fx(name):
    t = f" {name.casefold()} "
    for code, words in FX_WORDS:
        if re.search(rf"\b{code.casefold()}\b", t):
            return code
    if "kanada" in t:
        return "CAD"
    if "avustralya" in t:
        return "AUD"
    for code, words in FX_WORDS:
        if any(w in t for w in words[1:]):
            return code
    return None


def _match_gold(name):
    t = f" {name.casefold()} "
    for key, words in GOLD_WORDS:
        if any(w in t for w in words):
            # "22 ayar gram" / "bilezik" gibi satırlar 24 ayar gram değildir
            if key == "gram" and re.search(r"\b(22|18|14)\s*ayar|bilezik", t):
                continue
            return key
    return None


def _html_tables(text):
    """Sayfadaki HTML tablolarını [[hücre metni, ...], ...] listesi olarak döner."""
    from html.parser import HTMLParser

    class P(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.tables, self.stack = [], []
            self.cell = None
            self.skip = 0

        def handle_starttag(self, tag, attrs):
            if tag in ("script", "style", "noscript"):
                self.skip += 1
            elif tag == "table":
                self.stack.append([])
            elif tag == "tr" and self.stack:
                self.stack[-1].append([])
            elif tag in ("td", "th") and self.stack:
                if not self.stack[-1]:
                    self.stack[-1].append([])
                self.cell = []
            elif tag == "br" and self.cell is not None:
                self.cell.append(" ")

        def handle_endtag(self, tag):
            if tag in ("script", "style", "noscript"):
                self.skip = max(0, self.skip - 1)
            elif tag in ("td", "th") and self.cell is not None and self.stack:
                self.stack[-1][-1].append(" ".join("".join(self.cell).split()))
                self.cell = None
            elif tag == "table" and self.stack:
                rows = [r for r in self.stack.pop() if any(c for c in r)]
                if rows:
                    self.tables.append(rows)

        def handle_data(self, data):
            if self.cell is not None and not self.skip:
                self.cell.append(data)

    p = P()
    p.feed(text)
    return p.tables


def _numeric_cols(rows):
    """En az 2 satırında sayı bulunan sütunların indeksleri."""
    width = max(len(r) for r in rows)
    out = []
    for c in range(width):
        n = sum(1 for r in rows if c < len(r) and _num_tr(r[c]) is not None)
        if n >= 2:
            out.append(c)
    return out


def _useful_tables(text):
    """En az iki satırı ve sayısal sütunu olan tablolar."""
    return [t for t in _html_tables(text) if len(t) >= 2 and _numeric_cols(t)]


def _fetch_page(url):
    r = requests.get(url, headers=HDRS, timeout=20)
    r.raise_for_status()
    if not r.encoding or r.encoding.lower() == "iso-8859-1":
        r.encoding = r.apparent_encoding or "utf-8"
    return r.text


def _table_signature(rows):
    return " | ".join(rows[0])[:200]


def _pick_table(tables, cfg):
    sig = cfg.get("signature")
    for t in tables:
        if sig and _table_signature(t) == sig:
            return t
    i = cfg.get("table", 0)
    if 0 <= i < len(tables):
        return tables[i]
    raise ValueError("Sayfada seçilen tablo bulunamadı (sayfa yapısı değişmiş olabilir)")


def _cell(row, i):
    return row[i] if i is not None and 0 <= i < len(row) else ""


def _extract(kind, rows, cols):
    """Seçilen sütunlara göre tablo satırlarından veri çıkarır.
    fx/gold: {anahtar: (alış, satış)} · borsa: [satır, ...]"""
    name_c, buy_c, sell_c = cols.get("name"), cols.get("buy"), cols.get("sell")
    if kind == "borsa":
        out, seen = [], set()
        for r in rows:
            tok = (_cell(r, name_c).split() or [""])[0]
            code = tok if re.fullmatch(r"(?=.*[A-Z])[A-Z0-9][A-Z0-9.\-]{0,11}", tok) else ""
            last = _num_tr(_cell(r, buy_c))
            if not code or not last or code in seen:
                continue
            seen.add(code)
            chg = _signed(_cell(r, cols.get("chg"))) if cols.get("chg") is not None else None
            out.append({"code": code, "last": last, "chg": chg,
                        "low": _num_tr(_cell(r, cols.get("low"))),
                        "high": _num_tr(_cell(r, cols.get("high"))),
                        "close": _num_tr(_cell(r, cols.get("close")))})
        return out
    match = _match_fx if kind == "fx" else _match_gold
    out = {}
    for r in rows:
        key = match(_cell(r, name_c))
        if not key or key in out:
            continue
        b = _num_tr(_cell(r, buy_c))
        s = _num_tr(_cell(r, sell_c)) if sell_c is not None else b
        if b or s:
            b, s = b or s, s or b
            out[key] = (min(b, s), max(b, s))
    return out


def _norm_pairs(d, keyfix=None):
    """Eklentiden gelen {anahtar: (alış, satış) | sayı} → {anahtar: (alış, satış)}"""
    out = {}
    for k, v in (d or {}).items():
        k = keyfix(k) if keyfix else k
        if not k:
            continue
        if isinstance(v, (list, tuple)) and v:
            b = _num_tr(v[0])
            s = _num_tr(v[1]) if len(v) > 1 else b
        else:
            b = s = _num_tr(v)
        if b or s:
            b, s = b or s, s or b
            out[k] = (min(b, s), max(b, s))
    return out


def _norm_rows(rows):
    out = []
    for r in rows or []:
        g = lambda *ks: next((r[k] for k in ks if k in r and r[k] is not None), None)  # noqa
        code = str(g("code", "kod") or "").strip().upper()
        last = _num_tr(g("last", "son", "fiyat"))
        if not code or not last:
            continue
        chg = g("chg", "degisim", "değişim")
        out.append({"code": code, "last": last,
                    "chg": _signed(chg) if chg is not None else None,
                    "low": _num_tr(g("low", "dusuk", "düşük")),
                    "high": _num_tr(g("high", "yuksek", "yüksek")),
                    "close": _num_tr(g("close", "kapanis", "kapanış"))})
    return out


def _gold_key(k):
    k = str(k).casefold()
    return k if k in GOLD_GRAM else _match_gold(k)


class UserSource:
    """Kullanıcının eklediği kaynak (link ya da eklenti)."""

    def __init__(self, name, kind, origin, fetch, ident, curr="TRY", info=""):
        self.name, self.kind, self.origin = name, kind, origin
        self._fetch, self.id, self.curr, self.info = fetch, ident, curr, info

    @property
    def label(self):
        return f"{self.name}  ·  {'eklenti' if self.origin == 'plugin' else 'link'}"

    def fetch(self):
        data = self._fetch()
        if self.kind == "fx":
            data = _norm_pairs(data, lambda k: str(k).upper() if str(k).upper() in CODES
                               else _match_fx(str(k)))
            data["TRY"] = (1.0, 1.0)
            if len(data) < 2:
                raise ValueError("Kaynaktan döviz fiyatı okunamadı")
        elif self.kind == "gold":
            data = _norm_pairs(data, _gold_key)
            if not data:
                raise ValueError("Kaynaktan altın fiyatı okunamadı")
        else:
            data = _norm_rows(data)
            if not data:
                raise ValueError("Kaynaktan hisse fiyatı okunamadı")
            data.sort(key=lambda x: x["code"])
        return data


def _link_source(cfg):
    def fetch():
        tables = _useful_tables(_fetch_page(cfg["url"]))
        rows = _pick_table(tables, cfg)
        data = _extract(cfg["kind"], rows, cfg["cols"])
        if cfg["kind"] == "borsa":
            return [{"kod": r["code"], "son": r["last"], "degisim": r["chg"], "dusuk": r["low"],
                     "yuksek": r["high"], "kapanis": r["close"]} for r in data]
        return data
    return UserSource(cfg.get("name") or cfg["url"], cfg["kind"], "link", fetch,
                      f"link:{cfg['id']}", cfg.get("curr", "TRY"), cfg["url"])


def _load_plugins():
    """kaynaklar klasörlerindeki .py eklentilerini yükler. Dönüş: (kaynaklar, hatalar)."""
    import importlib.util as ilu
    out, errs, seen = [], [], set()
    for d in PLUGIN_DIRS:
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".py") or fn.startswith("_") or fn in seen:
                continue
            seen.add(fn)
            path = os.path.join(d, fn)
            try:
                spec = ilu.spec_from_file_location(f"iskambil_eklenti_{fn[:-3]}", path)
                mod = ilu.module_from_spec(spec)
                spec.loader.exec_module(mod)
                kind = KINDS_TR.get(str(getattr(mod, "TUR", "")).casefold())
                fn_ = getattr(mod, "cek", None) or getattr(mod, "fetch", None)
                if not kind or not callable(fn_):
                    raise ValueError("TUR ('doviz' / 'altin' / 'borsa') ve cek() tanımlanmalı")
                out.append(UserSource(str(getattr(mod, "AD", fn[:-3])), kind, "plugin", fn_,
                                      f"plugin:{fn}", str(getattr(mod, "PARA", "TRY")).upper(),
                                      path))
            except Exception as e:
                errs.append((fn, path, f"{type(e).__name__}: {e}"))
                _write_log(f"Eklenti yüklenemedi: {path}\n{traceback.format_exc()}")
    return out, errs


def load_user_sources():
    links = _load_json(LINKS_FILE, [])
    srcs = [_link_source(c) for c in links if isinstance(c, dict) and c.get("url")
            and c.get("kind") in KIND_LABEL]
    plugs, errs = _load_plugins()
    return plugs + srcs, errs


PLUGIN_EXAMPLE = '''"""
İSKAMBİL Studio kaynak eklentisi — örnek
Bu dosyanın adını ".py" ile bitecek şekilde değiştirip (örn. benim_kaynagim.py)
uygulamayı yeniden başlatın ya da Kaynaklar sayfasında "Yeniden yükle"ye basın.

Gerekenler:
    AD   : listede görünecek ad
    TUR  : "doviz", "altin" ya da "borsa"
    PARA : (yalnız borsa için, isteğe bağlı) fiyatların para birimi: "TRY" ya da "USD"
    cek(): fiyatları döndüren fonksiyon

cek() dönüş biçimi:
    doviz : {"USD": (alış, satış), "EUR": (alış, satış), ...}     # 1 birim kaç ₺
    altin : {"gram": (alış, satış), "ceyrek": (...), "yarim": (...),
             "tam": (...), "ata": (...), "ons": (...)}           # 1 adet kaç ₺
    borsa : [{"kod": "ABC", "son": 12.5, "degisim": -1.2,
              "dusuk": 12.1, "yuksek": 12.9, "kapanis": 12.65}, ...]

Not: Verisini kullandığınız sitenin kullanım koşullarına uymak sizin sorumluluğunuzdadır.
Mümkünse sitenin resmi API'sini kullanın.
"""
import requests

AD = "Örnek altın kaynağı"
TUR = "altin"


def cek():
    # r = requests.get("https://ornek-api.com/altin", timeout=15)
    # r.raise_for_status()
    # j = r.json()
    # return {"gram": (j["gram_alis"], j["gram_satis"])}
    return {"gram": (5400.0, 5450.0)}
'''


def _ensure_plugin_dir():
    d = PLUGIN_DIRS[0]
    try:
        os.makedirs(d, exist_ok=True)
        ex = os.path.join(d, "ornek_kaynak.py.ornek")
        if not os.path.exists(ex):
            with open(ex, "w", encoding="utf-8") as f:
                f.write(PLUGIN_EXAMPLE)
    except Exception:
        pass
    return d
