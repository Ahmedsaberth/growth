"""يقرا أسعار السوق ويكتب prices.json (أسعار عامة بس، من غير سعر الدينار بتاع صاحب التطبيق).

usage: python update_prices.py OUT.json [PREVIOUS.json]

bank     متوسط أول 3 عروض بيع USDT بتحويل بنكي (جنيه لكل USDT)
vodafone متوسط 5 عروض فودافون كاش بعد تخطي أول عرض
mulla    سعر المُلا لكل 1000 جنيه بالدينار
لو مصدر فشل قيمته null. لو كلهم فشلوا الملف القديم ما يتغيرش والسكريبت يرجع خطأ.
"""
import datetime
import json
import sys
import urllib.request

BINANCE = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
MULLA = "https://app-kwt.almullaexchange.com/pub/xtrate/get/all-countries"


def get(url, body=None):
    headers = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"}
    data = None if body is None else json.dumps(body).encode()
    with urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=30) as r:
        return json.load(r)


def offers(pay, skip, count):
    # نفس الطلب اللي صفحة Binance بتبعته. الإعلان المروّج بييجي معلّم بـ privilegeDesc وبنستبعده.
    d = get(BINANCE, {
        "fiat": "EGP", "asset": "USDT", "tradeType": "SELL", "page": 1, "rows": 10,
        "payTypes": [pay], "countries": [], "proMerchantAds": False, "shieldMerchantAds": False,
        "filterType": "tradable", "periods": [], "additionalKycVerifyFilter": 0,
        "publisherType": None, "classifies": ["mass", "profession", "fiat_trade"],
        "tradedWith": False, "followed": False})
    regular = [x for x in d.get("data") or []
               if not x.get("privilegeType") and not x.get("privilegeDesc")]
    p = [float(x["adv"]["price"]) for x in regular][skip:skip + count]
    if len(p) < count:
        raise ValueError(f"{pay}: only {len(p)} offers, code {d.get('code')}")
    return p


def find_egypt(x):
    if isinstance(x, dict):
        if x.get("countryAlpha2Code") == "EG" and x.get("currencyQuote") == "EGP":
            return float(x["exchangeRate"])
        x = list(x.values())
    if isinstance(x, list):
        for y in x:
            r = find_egypt(y)
            if r:
                return r
    return None


def attempt(name, fn):
    try:
        return fn()
    except Exception as e:
        print(f"{name} FAILED: {type(e).__name__}: {e}")
        return None


def main():
    b = attempt("bank", lambda: offers("BANK", 0, 3))
    v = attempt("vodafone", lambda: offers("Vodafonecash", 1, 5))
    m = attempt("mulla", lambda: round(1000 / find_egypt(get(MULLA)), 3))
    if b is None and v is None and m is None:
        sys.exit("all sources failed; keeping the old file")
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    out = {
        "updated": now,
        "bank": b and round(sum(b) / 3, 6),
        "vodafone": v and round(sum(v) / 5, 6),
        "mulla": m,
        "offers": {"bank": b, "vodafone": v},
    }
    try:
        with open(sys.argv[2], encoding="utf-8") as fh:
            old = json.load(fh)
        out["prev"] = {k: old.get(k) for k in ("updated", "bank", "vodafone", "mulla")}
    except (IndexError, OSError, ValueError):
        pass
    with open(sys.argv[1], "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out))


main()
