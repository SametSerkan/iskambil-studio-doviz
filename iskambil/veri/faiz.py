"""Mevduat getirisi hesabı."""


# ── Mevduat getirisi hesabı ───────────────────────────────────────────────────
# TL mevduat stopajı (Cumhurbaşkanı Kararı; oranlar değişebilir — gerekirse
# hesaplayıcıdaki stopaj kutusundan elle değiştirilebilir).
STOPAJ = [(182, 17.5), (365, 15.0), (10 ** 9, 10.0)]   # (en fazla gün, oran %)
FAIZ_TERMS = [32, 46, 92, 181, 365]


def _stopaj(days):
    for lim, rate in STOPAJ:
        if days <= lim:
            return rate
    return STOPAJ[-1][1]


def _deposit_calc(amount, rate, days, stopaj=None):
    """Basit mevduat getirisi: brüt = anapara × oran × gün / 36500."""
    gross = amount * rate * days / 36500.0
    sp = _stopaj(days) if stopaj is None else stopaj
    tax = gross * sp / 100.0
    net = gross - tax
    return {"gross": gross, "stopaj": sp, "tax": tax, "net": net, "total": amount + net}
