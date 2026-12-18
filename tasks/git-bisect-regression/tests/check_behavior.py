"""Run inside a subprocess against a checkout: compares cartcalc with the spec."""
import json
import random
import sys

sys.path.insert(0, sys.argv[1])
from cartcalc import pricing as P  # noqa: E402


def rhu(num, den):
    return (2 * num + den) // (2 * den)


def spec_coupons(subtotal, coupons):
    amount = subtotal
    for pct in coupons:
        amount -= rhu(amount * pct, 100)
    return max(amount, subtotal - rhu(subtotal * 50, 100))


def spec_total(items, discount_pct=0, coupons=()):
    sub = sum(p * q for p, q in items)
    after = spec_coupons(sub, ([discount_pct] if discount_pct else []) + list(coupons))
    return after + rhu(after * 18, 100)


def spec_checkout(items, coupons=()):
    sub = sum(p * q for p, q in items)
    return spec_total(items, coupons=coupons) + (0 if sub >= 49900 else 4900)


rnd = random.Random(1234)
fails = {"discount": 0, "coupons": 0, "checkout": 0, "cap": 0, "item": 0, "format": 0}
for _ in range(3000):
    items = [(rnd.randint(1, 99999), rnd.randint(1, 5)) for _ in range(rnd.randint(1, 4))]
    pct = rnd.randint(0, 40)
    coupons = [rnd.randint(1, 30) for _ in range(rnd.randint(0, 3))]
    if P.cart_total(items, discount_pct=pct) != spec_total(items, discount_pct=pct):
        fails["discount"] += 1
    if P.cart_total(items, coupons=coupons) != spec_total(items, coupons=coupons):
        fails["coupons"] += 1
    if P.checkout(items, coupons=coupons) != spec_checkout(items, coupons=coupons):
        fails["checkout"] += 1
    big = [rnd.randint(30, 49) for _ in range(3)]
    if P.apply_coupons(items[0][0] * 7, big) != spec_coupons(items[0][0] * 7, big):
        fails["cap"] += 1
    if P.cart_total([P.Item(p, q) for p, q in items], discount_pct=pct) != spec_total(items, discount_pct=pct):
        fails["item"] += 1
    v = rnd.randint(0, 10**8)
    if P.format_inr(v) != f"₹{v // 100:,}.{v % 100:02d}":
        fails["format"] += 1
print(json.dumps(fails))
