"""Fiyat alarmları: kayıt, koşul kontrolü ve açıklama metinleri (arayüzsüz).

Alarm "eşiği geçme" mantığıyla çalışır: kurulduğu anda koşul zaten sağlanıyorsa
(örn. dolar 52'nin üstündeyken "52'nin üstüne çıkınca" kurulursa) hemen çalmaz;
fiyat önce eşiğin öbür tarafına geçip sonra yeniden koşulu sağladığında çalar.
Böylece aynı alarm her kontrolde tekrar tekrar çalmaz.
"""
import time
import uuid

OPS = {"ust": "üstüne çıkınca", "alt": "altına inince"}
OP_BY_TEXT = {v: k for k, v in OPS.items()}
CHECK_MS = 60_000          # alarmlar dakikada bir kontrol edilir


def condition(op, price, value):
    return price >= value if op == "ust" else price <= value


def new_alarm(kind, code, op, value, repeat=False, price=None):
    if op not in OPS:
        raise ValueError(f"geçersiz koşul: {op}")
    if not value or value <= 0:
        raise ValueError("hedef fiyat sıfırdan büyük olmalı")
    return {"id": uuid.uuid4().hex[:10], "kind": kind, "code": code, "op": op,
            "value": float(value), "repeat": bool(repeat), "active": True,
            # koşul şu an sağlanıyorsa önce eşiğin öbür tarafına geçmesi beklenir
            "armed": price is None or not condition(op, price, value),
            "last_price": price, "fired_at": None, "fired_count": 0,
            "created": time.time()}


def evaluate(alarm, price, now=None):
    """Yeni fiyatı işler. Alarm çaldıysa True döner (ve kaydı günceller)."""
    if price is None:
        return False
    alarm["last_price"] = price
    hit = condition(alarm["op"], price, alarm["value"])
    if not alarm.get("active"):
        return False
    if hit and alarm.get("armed", True):
        alarm["fired_at"] = now or time.time()
        alarm["fired_count"] = alarm.get("fired_count", 0) + 1
        alarm["armed"] = False
        if not alarm.get("repeat"):
            alarm["active"] = False
        return True
    if not hit:
        alarm["armed"] = True
    return False


def set_active(alarm, on):
    alarm["active"] = bool(on)
    if on:
        p = alarm.get("last_price")
        alarm["armed"] = p is None or not condition(alarm["op"], p, alarm["value"])


def edit_alarm(alarm, op, value, repeat):
    """Koşulu, hedefi ve tekrarı değiştirir; alarm yeni kurulmuş gibi yeniden açılır."""
    if op not in OPS:
        raise ValueError(f"geçersiz koşul: {op}")
    if not value or value <= 0:
        raise ValueError("hedef fiyat sıfırdan büyük olmalı")
    alarm.update(op=op, value=float(value), repeat=bool(repeat), fired_at=None)
    set_active(alarm, True)


def distance_pct(alarm, price):
    """Hedefe kalan uzaklık (%): pozitif = henüz ulaşılmadı."""
    if not price:
        return None
    d = (alarm["value"] - price) / price * 100
    return d if alarm["op"] == "ust" else -d


def clean(alarms):
    """Dosyadan okunan listeyi doğrular (bozuk kayıtları atar)."""
    out = []
    for a in alarms if isinstance(alarms, list) else []:
        if (isinstance(a, dict) and a.get("op") in OPS and a.get("kind") and a.get("code")
                and isinstance(a.get("value"), (int, float)) and a["value"] > 0):
            a.setdefault("id", uuid.uuid4().hex[:10])
            a.setdefault("active", True)
            a.setdefault("armed", True)
            a.setdefault("repeat", False)
            a.setdefault("fired_count", 0)
            out.append(a)
    return out
