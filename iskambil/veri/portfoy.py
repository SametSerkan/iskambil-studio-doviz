"""Portföy hesapları: dağılım, satış, değer geçmişi, dışa aktarma ve yedek."""
import csv
import datetime as dt
import uuid

EPS = 1e-9
BACKUP_MARK = "iskambil-portfoy-yedegi"
KINDS = ("fx", "gold", "borsa", "crypto")


# ── Dağılım ──
def distribution(lots, prices, key, limit=7):
    """[(anahtar, değer ₺)] büyükten küçüğe. key(lot) grubu belirler; fiyatı henüz
    bilinmeyen alımlar sayılmaz. limit'ten fazlası None anahtarıyla 'Diğer' olur."""
    total = {}
    for it in lots:
        px = prices.get(f"{it['kind']}:{it['code']}")
        if px is not None:
            total[key(it)] = total.get(key(it), 0.0) + float(it.get("qty") or 0) * px
    rows = sorted(((k, v) for k, v in total.items() if v > 0), key=lambda r: -r[1])
    if limit and len(rows) > limit + 1:
        rows = rows[:limit] + [(None, sum(v for _k, v in rows[limit:]))]
    return rows


# ── Satış ──
def available(lots, kind, code, date, lot_id=None):
    """Satış tarihinde eldeki miktar."""
    return sum(float(x.get("qty") or 0) for x in _sellable(lots, kind, code, date, lot_id))


def _sellable(lots, kind, code, date, lot_id):
    out = [x for x in lots if x["kind"] == kind and x["code"] == code
           and (x.get("date") or "") <= date and (lot_id is None or x["id"] == lot_id)]
    return sorted(out, key=lambda x: (x.get("date") or "", x.get("added") or ""))


def sell(lots, kind, code, qty, price, date, lot_id=None):
    """En eski alımdan başlayarak qty kadar satar. (yeni alım listesi, satış kaydı)
    döner; verilen liste değişmez. Alış fiyatı bilinmeyen kısım kâr/zarara katılmaz."""
    have = available(lots, kind, code, date, lot_id)
    if qty <= 0 or price <= 0:
        raise ValueError("Miktar ve satış fiyatı sıfırdan büyük olmalı")
    if qty > have + EPS:
        raise ValueError("Bu tarihte elinizde o kadar yok")
    left, used, changed = qty, [], {}
    for x in _sellable(lots, kind, code, date, lot_id):
        if left <= EPS:
            break
        take = min(float(x["qty"]), left)
        left -= take
        used.append(dict(x, qty=take))
        changed[x["id"]] = float(x["qty"]) - take
    new = []
    for x in lots:
        if x["id"] not in changed:
            new.append(x)
        elif changed[x["id"]] > EPS:
            new.append(dict(x, qty=round(changed[x["id"]], 10)))
    known = [u for u in used if u.get("cost")]
    cost = sum(u["qty"] * u["cost"] for u in known) if known else None
    profit = sum(u["qty"] for u in known) * price - cost if known else None
    sale = {"id": uuid.uuid4().hex[:10], "kind": kind, "code": code, "qty": qty,
            "price": price, "date": date, "cost": cost, "profit": profit, "lots": used}
    return new, sale


def undo_sale(lots, sale):
    """Satılan miktarı alımlara geri koyar; yeni listeyi döner."""
    new = [dict(x) for x in lots]
    for u in sale.get("lots", []):
        old = next((x for x in new if x["id"] == u["id"]), None)
        if old:
            old["qty"] = round(float(old["qty"]) + u["qty"], 10)
        else:
            new.append(dict(u))
    return new


# ── Değer geçmişi ──
def record_day(history, day, value, cost):
    """Günün son değerini yazar. Değişiklik olduysa True."""
    row = {"value": round(value, 2), "cost": round(cost, 2)}
    if history.get(day) == row:
        return False
    history[day] = row
    return True


def history_points(history):
    out = []
    for day, row in sorted(history.items()):
        try:
            out.append((dt.date.fromisoformat(day), float(row["value"]), float(row["cost"])))
        except (ValueError, KeyError, TypeError):
            continue
    return out


# ── Excel (CSV) ──
def _tr(v):
    """Türkçe Excel için ondalık virgüllü sayı; bilinmiyorsa boş."""
    if v is None:
        return ""
    return f"{v:.8f}".rstrip("0").rstrip(".").replace(".", ",") or "0"


def _safe(text):
    """Excel'in formül sanacağı metnin başına tırnak koyar."""
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def _day(iso):
    try:
        return dt.date.fromisoformat(iso).strftime("%d.%m.%Y")
    except (ValueError, TypeError):
        return ""


def export_csv(path, lots, sales, prices, names):
    """names(kayıt) → (tür adı, varlık adı)."""
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["VARLIKLARIM"])
        w.writerow(["Tür", "Varlık", "Alış tarihi", "Miktar", "Alış fiyatı ₺", "Güncel ₺",
                    "Değer ₺", "Kâr / zarar ₺"])
        for it in lots:
            kind, name = names(it)
            qty, cost = float(it.get("qty") or 0), it.get("cost")
            px = prices.get(f"{it['kind']}:{it['code']}")
            val = None if px is None else round(qty * px, 2)
            pl = None if px is None or not cost else round(qty * (px - cost), 2)
            w.writerow([kind, _safe(name), _day(it.get("date")), _tr(qty), _tr(cost), _tr(px),
                        _tr(val), _tr(pl)])
        w.writerow([])
        w.writerow(["SATIŞLAR"])
        w.writerow(["Tür", "Varlık", "Satış tarihi", "Miktar", "Satış fiyatı ₺", "Maliyet ₺",
                    "Tutar ₺", "Kâr / zarar ₺"])
        for s in sales:
            kind, name = names(s)
            cost, profit = s.get("cost"), s.get("profit")
            w.writerow([kind, _safe(name), _day(s.get("date")), _tr(s["qty"]), _tr(s["price"]),
                        _tr(None if cost is None else round(cost, 2)),
                        _tr(round(s["qty"] * s["price"], 2)),
                        _tr(None if profit is None else round(profit, 2))])


# ── Yedek ──
def make_backup(portfolio, sales, history, alarms, favorites):
    return {"tur": BACKUP_MARK, "surum": 1, "tarih": dt.date.today().isoformat(),
            "portfoy": portfolio, "satislar": sales, "gecmis": history,
            "alarmlar": alarms, "favoriler": favorites}


def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def clean_lots(rows):
    """Bozuk alım kayıtlarını ayıklar."""
    return [x for x in rows if isinstance(x, dict) and x.get("kind") in KINDS
            and isinstance(x.get("code"), str) and isinstance(x.get("id"), str)
            and _number(x.get("qty")) and (x.get("cost") is None or _number(x["cost"]))]


def clean_sales(rows):
    return [s for s in rows if isinstance(s, dict) and s.get("kind") in KINDS
            and isinstance(s.get("code"), str) and isinstance(s.get("id"), str)
            and _number(s.get("qty")) and _number(s.get("price"))
            and all(s.get(k) is None or _number(s[k]) for k in ("cost", "profit"))
            and isinstance(s.get("lots"), list) and len(clean_lots(s["lots"])) == len(s["lots"])]


def read_backup(data):
    """Yedek dosyasının içeriğini doğrular; bozuk kayıt varsa hiçbir şey yüklenmez."""
    if not isinstance(data, dict) or data.get("tur") != BACKUP_MARK:
        raise ValueError("Bu dosya bir İSKAMBİL portföy yedeği değil")
    lots, sales = data.get("portfoy"), data.get("satislar")
    hist, alarms, favs = data.get("gecmis"), data.get("alarmlar"), data.get("favoriler")
    if not (isinstance(lots, list) and isinstance(sales, list) and isinstance(hist, dict)
            and isinstance(alarms, list) and isinstance(favs, list)
            and len(clean_lots(lots)) == len(lots) and len(clean_sales(sales)) == len(sales)):
        raise ValueError("Yedek dosyası bozuk ya da eksik")
    return lots, sales, hist, alarms, [str(x) for x in favs]
