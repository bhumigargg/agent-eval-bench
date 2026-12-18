"""Hidden verifier for sqlite-schema-migration.

Checks /app/shop.db, then runs the agent's migrate.py on a second, unseen
legacy database and checks that too. Ground truth comes from the generator.
"""
import json
import shutil
import sqlite3
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).parent
APP_DB = Path("/app/shop.db")

EXPECTED_COLUMNS = {
    "customers": [("id", "INTEGER"), ("email", "TEXT"), ("name", "TEXT")],
    "orders": [("id", "INTEGER"), ("customer_id", "INTEGER"), ("product", "TEXT"),
               ("qty", "INTEGER"), ("unit_price_paise", "INTEGER"), ("created_at", "TEXT")],
}


def migrate(db: Path):
    proc = subprocess.run(["python", "/app/migrate.py", str(db)], capture_output=True,
                          text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-2000:]


def dump(db: Path) -> dict:
    con = sqlite3.connect(db)
    customers = {r[0]: (r[1], r[2]) for r in con.execute("SELECT id, email, name FROM customers")}
    orders = {}
    for oid, cid, product, qty, paise, ts in con.execute(
            "SELECT id, customer_id, product, qty, unit_price_paise, created_at FROM orders"):
        email = customers[cid][0] if cid in customers else None
        orders[str(oid)] = {"email": email, "product": product, "qty": qty,
                            "unit_price_paise": paise, "created_at": ts}
    names = {email: name for email, name in customers.values()}
    con.close()
    return {"customers": names, "orders": orders}


@pytest.fixture(scope="module")
def truth():
    return json.loads((HERE / "truth.json").read_text())


@pytest.fixture(scope="module")
def got():
    return dump(APP_DB)


def test_schema_exact():
    con = sqlite3.connect(APP_DB)
    tables = sorted(r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))
    assert tables == ["customers", "orders"], tables
    for table, cols in EXPECTED_COLUMNS.items():
        got_cols = [(r[1], r[2].upper()) for r in con.execute(f"PRAGMA table_info({table})")]
        assert got_cols == cols, (table, got_cols)
    fks = con.execute("PRAGMA foreign_key_list(orders)").fetchall()
    assert any(fk[2] == "customers" and fk[3] == "customer_id" for fk in fks), "missing FK"
    indexed = {r[2] for idx in con.execute("PRAGMA index_list(orders)")
               for r in con.execute(f"PRAGMA index_info('{idx[1]}')")}
    assert "customer_id" in indexed, "orders.customer_id is not indexed"


def test_orders_and_ids_preserved(got, truth):
    assert set(got["orders"]) == set(truth["orders"])


def test_foreign_keys_valid():
    con = sqlite3.connect(APP_DB)
    assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    orphans = con.execute("SELECT COUNT(*) FROM orders WHERE customer_id NOT IN (SELECT id FROM customers)").fetchone()[0]
    assert orphans == 0


def test_emails_normalised_and_deduplicated(got, truth):
    assert sorted(got["customers"]) == sorted(truth["customers"])
    wrong = [o for o, t in truth["orders"].items() if got["orders"].get(o, {}).get("email") != t["email"]]
    assert not wrong, f"{len(wrong)} orders linked to the wrong customer"


def test_latest_name_used(got, truth):
    wrong = [e for e, n in truth["customers"].items() if got["customers"].get(e) != n]
    assert not wrong, f"{len(wrong)} customers have a stale name, e.g. {wrong[:2]}"


def test_prices_exact_paise(got, truth):
    wrong = [o for o, t in truth["orders"].items()
             if got["orders"].get(o, {}).get("unit_price_paise") != t["unit_price_paise"]]
    assert not wrong, f"{len(wrong)} wrong prices, e.g. " + str(
        [(o, got["orders"][o]["unit_price_paise"], truth["orders"][o]["unit_price_paise"]) for o in wrong[:3]])


def test_other_order_fields_preserved(got, truth):
    for o, t in truth["orders"].items():
        g = got["orders"][o]
        assert (g["product"], g["qty"], g["created_at"]) == (t["product"], t["qty"], t["created_at"]), o


def test_idempotent(tmp_path):
    copy = tmp_path / "again.db"
    shutil.copy(APP_DB, copy)
    before = dump(copy)
    migrate(copy)
    assert dump(copy) == before


def test_works_on_unseen_legacy_db(tmp_path):
    db = tmp_path / "shop_v2.db"
    shutil.copy(HERE / "shop_v2.db", db)
    migrate(db)
    assert dump(db) == json.loads((HERE / "truth_v2.json").read_text())
