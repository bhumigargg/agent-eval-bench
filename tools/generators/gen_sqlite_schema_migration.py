"""Generate databases + ground truth for the sqlite-schema-migration task.

shop.db        -> environment (the agent migrates this one)
shop_v2.db     -> tests only: a second, different legacy DB the verifier migrates
                  with the agent's migrate.py, so hard-coded answers fail.
truth*.json    -> expected customers and orders, built from generator state.
"""
import json
import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

TASK = Path(__file__).resolve().parents[2] / "tasks" / "sqlite-schema-migration"
FIRST = ["Priya", "Rahul", "Ananya", "Vikram", "Sneha", "Arjun", "Kavya", "Rohan", "Isha", "Aditya",
         "Meera", "Karan", "Divya", "Nikhil", "Pooja", "Siddharth", "Neha", "Varun", "Riya", "Aman"]
LAST = ["Sharma", "Verma", "Iyer", "Reddy", "Gupta", "Nair", "Singh", "Patel", "Das", "Menon"]
PRODUCTS = [("USB-C cable", [199.0, 249.5, 19.99]), ("Notebook", [59.99, 75.0]),
            ("Headphones", [1499.99, 2299.0]), ("Water bottle", [349.0, 0.29, 399.99]),
            ("Desk lamp", [899.95, 1099.0]), ("Pen set", [9.99, 4.35, 149.0])]


def build(path: Path, seed: int, n_customers: int, n_orders: int) -> dict:
    rnd = random.Random(seed)
    customers = []
    for i in range(n_customers):
        f, l = rnd.choice(FIRST), rnd.choice(LAST)
        email = f"{f.lower()}.{l.lower()}{i}@example.com"
        names = [f"{f} {l}", f"{f} {l[0]}.", f"{f.upper()} {l}", f"{f} {l}-{rnd.choice(LAST)}"]
        customers.append({"email": email, "names": names})

    start = datetime(2023, 1, 1, 9, 0, 0)
    stamps = sorted(rnd.sample(range(0, 60 * 24 * 600), n_orders))  # unique minutes
    rows, truth_orders, latest = [], {}, {}
    order_ids = rnd.sample(range(1000, 1000 + n_orders * 3), n_orders)  # gaps in ids
    for oid, minute in zip(order_ids, stamps):
        c = rnd.choice(customers)
        name = rnd.choice(c["names"])
        e = c["email"]
        variant = rnd.random()
        raw_email = e.upper() if variant < 0.15 else (f"  {e} " if variant < 0.3 else (e.title() if variant < 0.4 else e))
        product, prices = rnd.choice(PRODUCTS)
        price = rnd.choice(prices)
        qty = rnd.randint(1, 5)
        ts = (start + timedelta(minutes=minute)).strftime("%Y-%m-%d %H:%M:%S")
        rows.append((oid, name, raw_email, product, qty, price, ts))
        truth_orders[str(oid)] = {"email": e, "product": product, "qty": qty,
                                  "unit_price_paise": round(price * 100), "created_at": ts}
        latest[e] = name  # stamps are ascending, so the last write is the most recent

    rnd.shuffle(rows)  # physical row order != time order
    path.unlink(missing_ok=True)
    con = sqlite3.connect(path)
    con.execute("""CREATE TABLE orders (
        id INTEGER PRIMARY KEY,
        customer_name TEXT,
        customer_email TEXT,
        product TEXT,
        qty INTEGER,
        price REAL,          -- unit price in rupees
        created_at TEXT
    )""")
    con.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    return {"customers": latest, "orders": truth_orders}


def main():
    env = TASK / "environment"
    tests = TASK / "tests"
    env.mkdir(parents=True, exist_ok=True)
    tests.mkdir(parents=True, exist_ok=True)
    t1 = build(env / "shop.db", seed=11, n_customers=90, n_orders=800)
    t2 = build(tests / "shop_v2.db", seed=22, n_customers=60, n_orders=500)
    (tests / "truth.json").write_text(json.dumps(t1))
    (tests / "truth_v2.json").write_text(json.dumps(t2))
    print(len(t1["customers"]), len(t1["orders"]), len(t2["customers"]), len(t2["orders"]))


if __name__ == "__main__":
    main()
