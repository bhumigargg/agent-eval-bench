#!/bin/bash
# WRONG: picks the 'latest' name by highest order id instead of created_at.
set -euo pipefail
cat > /app/migrate.py <<'PY'
"""Normalise the legacy denormalised `orders` table into customers + orders.

Idempotent: if the database is already migrated, do nothing.
Atomic: everything runs inside one transaction.
"""
import sqlite3
import sys
from decimal import ROUND_HALF_UP, Decimal

SCHEMA = """
CREATE TABLE customers (
    id    INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    name  TEXT NOT NULL
);
CREATE TABLE orders (
    id               INTEGER PRIMARY KEY,
    customer_id      INTEGER NOT NULL REFERENCES customers(id),
    product          TEXT NOT NULL,
    qty              INTEGER NOT NULL,
    unit_price_paise INTEGER NOT NULL,
    created_at       TEXT NOT NULL
);
CREATE INDEX idx_orders_customer_id ON orders(customer_id);
"""


def to_paise(rupees) -> int:
    # repr() gives the shortest decimal string, so 19.99 -> "19.99", not 19.989999...
    return int((Decimal(repr(float(rupees))) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def already_migrated(con) -> bool:
    tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "customers" in tables:
        return True
    cols = {r[1] for r in con.execute("PRAGMA table_info(orders)")}
    return "customer_email" not in cols


def migrate(path: str) -> None:
    con = sqlite3.connect(path, isolation_level=None)
    try:
        if already_migrated(con):
            print("already migrated, nothing to do")
            return
        con.execute("BEGIN")
        legacy = con.execute(
            "SELECT id, customer_name, customer_email, product, qty, price, created_at "
            "FROM orders ORDER BY id").fetchall()

        latest_name = {}
        for _, name, email, *_ in legacy:  # ascending time: last write wins
            latest_name[email.strip().lower()] = name.strip()

        con.execute("ALTER TABLE orders RENAME TO legacy_orders")
        for stmt in SCHEMA.strip().split(";"):
            if stmt.strip():
                con.execute(stmt)

        ids = {}
        for email in sorted(latest_name):
            cur = con.execute("INSERT INTO customers (email, name) VALUES (?, ?)",
                              (email, latest_name[email]))
            ids[email] = cur.lastrowid

        con.executemany(
            "INSERT INTO orders (id, customer_id, product, qty, unit_price_paise, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [(oid, ids[email.strip().lower()], product, qty, to_paise(price), ts)
             for oid, _, email, product, qty, price, ts in legacy])
        con.execute("DROP TABLE legacy_orders")
        con.execute("COMMIT")
        print(f"migrated {len(legacy)} orders, {len(ids)} customers")
    except Exception:
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise
    finally:
        con.close()


if __name__ == "__main__":
    migrate(sys.argv[1] if len(sys.argv) > 1 else "/app/shop.db")
PY
python /app/migrate.py /app/shop.db
