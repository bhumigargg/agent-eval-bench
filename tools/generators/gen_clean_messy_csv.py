"""Generate data for the clean-messy-csv task.

Ground truth is created first, then rendered into messy strings, so the
expected output never depends on the reference solution.
"""
import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(7)
TASK = Path(__file__).resolve().parents[2] / "tasks" / "clean-messy-csv"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
CATEGORIES = ["groceries", "rent", "utilities", "travel", "dining", "electronics"]


def messy_date(d: date) -> str:
    style = random.choice(["iso", "dmy_slash", "dmy_slash", "d_mon_y", "mon_d_y"])
    if style == "iso":
        return d.isoformat()
    if style == "dmy_slash":
        return f"{d.day:02d}/{d.month:02d}/{d.year}"
    if style == "d_mon_y":
        return f"{d.day:02d}-{MONTHS[d.month - 1]}-{d.year}"
    return f"{MONTHS[d.month - 1]} {d.day}, {d.year}"


def messy_amount(a: float) -> str:
    neg = a < 0
    v = abs(a)
    style = random.choice(["rupee", "inr", "plain", "rs"])
    if style == "rupee":
        s = f"₹{v:,.2f}"
    elif style == "inr":
        s = f"INR {v:,.2f}" if v != int(v) else f"INR {int(v):,}"
    elif style == "rs":
        s = f"Rs. {v:,.2f}"
    else:
        s = f"{v:.2f}".rstrip("0").rstrip(".") if random.random() < 0.5 else f"{v:.2f}"
    return f"({s})" if neg else s  # accounting-style negatives for refunds


def messy_category(c: str) -> str:
    return random.choice([c, c.upper(), c.title(), f"  {c} ", f"{c.title()} "])


def messy_id(i: int) -> str:
    base = f"TXN-{i:05d}"
    r = random.random()
    if r < 0.1:
        return base.lower()
    if r < 0.2:
        return f" {base} "
    return base


def main():
    start = date(2024, 1, 1)
    truth = []
    for i in range(1, 181):
        d = start + timedelta(days=random.randint(0, 365))
        # Force ambiguous day/month values (both <= 12) for some rows.
        if i % 5 == 0:
            d = date(2024, random.randint(1, 12), random.randint(1, 12))
            while d.day == d.month:
                d = date(2024, random.randint(1, 12), random.randint(1, 12))
        amt = round(random.uniform(20, 25000), 2)
        if i % 4 == 0:
            amt = float(int(amt))  # whole-rupee amounts
        if i % 17 == 0:
            amt = -amt  # refunds
        truth.append({"transaction_id": f"TXN-{i:05d}", "date": d, "amount": amt,
                      "category": random.choice(CATEGORIES)})

    rows = []
    for t in truth:
        rows.append([messy_id(int(t["transaction_id"][4:])), messy_date(t["date"]),
                     messy_amount(t["amount"]), messy_category(t["category"]),
                     random.choice(["", "upi", "card", "auto-debit", "cash"])])

    # Rows with missing amounts -> must be dropped (unique ids, not in truth).
    dropped = []
    for j, i in enumerate(range(181, 191)):
        d = start + timedelta(days=random.randint(0, 365))
        rows.append([f"TXN-{i:05d}", messy_date(d), ["", "N/A", " "][j % 3],
                     messy_category(random.choice(CATEGORIES)), ""])
        dropped.append(f"TXN-{i:05d}")

    random.shuffle(rows)

    # Duplicates appended after the originals (keep first occurrence).
    # Some are format-only duplicates, some carry a different (later) amount.
    for k, t in enumerate(random.sample(truth, 15)):
        amt = t["amount"] if k % 2 == 0 else round(t["amount"] + 100.0, 2)
        rows.append([messy_id(int(t["transaction_id"][4:])), messy_date(t["date"]),
                     messy_amount(amt), messy_category(t["category"]), "duplicate import"])

    env = TASK / "environment" / "raw"
    env.mkdir(parents=True, exist_ok=True)
    with open(env / "transactions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["txn_id", "date", "amount", "category", "note"])
        w.writerows(rows)

    expected = sorted(truth, key=lambda t: (t["date"], t["transaction_id"]))
    tests = TASK / "tests"
    tests.mkdir(parents=True, exist_ok=True)
    with open(tests / "expected_transactions.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["transaction_id", "date", "amount", "category"])
        for t in expected:
            w.writerow([t["transaction_id"], t["date"].isoformat(), f"{t['amount']:.2f}", t["category"]])

    totals = {}
    for t in truth:
        totals[t["category"]] = round(totals.get(t["category"], 0.0) + t["amount"], 2)
    summary = {
        "row_count": len(truth),
        "total_by_category": dict(sorted(totals.items())),
        "date_range": [expected[0]["date"].isoformat(), expected[-1]["date"].isoformat()],
    }
    (tests / "expected_summary.json").write_text(json.dumps(summary, indent=2))
    print(f"raw rows={len(rows)} expected rows={len(truth)} dropped={len(dropped)}")


if __name__ == "__main__":
    main()
