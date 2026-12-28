"""Birikim hedefi hesapları."""
import datetime as dt

KINDS = ("fx", "gold", "borsa", "crypto")   # tür yoksa hedef ₺ cinsinden, tüm portföydür


def clean(data):
    """Kayıt dosyasındaki bozuk değerleri ayıklar."""
    data = data if isinstance(data, dict) else {}
    out = {}
    v = data.get("hedef")
    if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
        out["hedef"] = v
    if data.get("tur") is not None:
        if data["tur"] not in KINDS or not isinstance(data.get("kod"), str):
            return {}           # neyin hedefi olduğu belli değilse ₺ sanılmasın
        out["tur"], out["kod"] = data["tur"], data["kod"]
    try:
        out["tarih"] = dt.date.fromisoformat(data["tarih"]).isoformat()
    except (KeyError, TypeError, ValueError):
        pass
    if data.get("ulasildi") is True:
        out["ulasildi"] = True
    return out


def months_left(today, end):
    """Bugünden bitiş tarihine kaç aylık ödeme sığar (en az 1)."""
    n = (end.year - today.year) * 12 + end.month - today.month
    return max(1, n + (1 if end.day > today.day else 0))


def monthly_needed(remaining, today, end):
    """Tarihe yetişmek için ayda eklenmesi gereken tutar; tarih geçtiyse None."""
    if end <= today or remaining <= 0:
        return None
    return remaining / months_left(today, end)


def held(lots, kind, code):
    """Bir varlıktan elde bulunan toplam miktar."""
    return sum(float(x.get("qty") or 0) for x in lots
               if x.get("kind") == kind and x.get("code") == code)


def goal_key(goal):
    """Hedefin neyi saydığı: aynı şey için ikinci hedef konmaz."""
    return goal.get("tur"), goal.get("kod")


def clean_list(data):
    """Kayıttaki hedef listesi; eski tek hedefli biçim de okunur."""
    if isinstance(data, dict) and "hedefler" in data:
        rows = data["hedefler"] if isinstance(data["hedefler"], list) else []
    else:
        rows = [data]
    out, seen = [], set()
    for i, row in enumerate(rows):
        goal = clean(row)
        if "hedef" not in goal or goal_key(goal) in seen:
            continue
        seen.add(goal_key(goal))
        goal["id"] = row["id"] if isinstance(row.get("id"), str) else f"h{i}"
        if isinstance(row.get("ad"), str) and row["ad"].strip():
            goal["ad"] = row["ad"].strip()[:40]
        if row.get("ozette") is False:
            goal["ozette"] = False
        out.append(goal)
    return out
