"""Kaynağın vermediği günlük değişim: önceki günde görülen son fiyatla karşılaştırma."""
import datetime as dt


def record(store, source, prices, today):
    """prices = {anahtar: fiyat}. store'u günceller; bir şey değiştiyse True döner.

    Kayıtlar kaynak başına tutulur; kaynak değiştirmek sahte bir değişim göstermez."""
    day, changed = today.isoformat(), False
    book = store.get(source)
    if not isinstance(book, dict):
        book = store[source] = {}
    for key, price in prices.items():
        if not price or price <= 0:
            continue
        old = book.get(key)
        ok = isinstance(old, dict) and "son" in old and str(old.get("gun", "")) <= day
        if ok and old.get("gun") == day:
            if old["son"] == price:
                continue
            old["son"] = price
        else:
            new = {"gun": day, "son": price}
            if ok:
                new["once_gun"], new["once"] = old["gun"], old["son"]
            book[key] = new
        changed = True
    return changed


def change(store, source, key, today):
    """(yüzde, karşılaştırılan gün) ya da henüz önceki gün yoksa None."""
    try:
        e = store[source][key]
        if e["gun"] != today.isoformat():
            return None
        return (e["son"] / e["once"] - 1) * 100, dt.date.fromisoformat(e["once_gun"])
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None


def since_text(day, today):
    return "düne göre" if (today - day).days == 1 else f"{day:%d.%m} fiyatına göre"
