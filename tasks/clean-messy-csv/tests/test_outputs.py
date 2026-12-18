"""Hidden verifier for clean-messy-csv.

Each test checks one property of the result, so a partly correct cleaning job
earns partial credit. Expected values come from the data generator's ground
truth, not from the reference solution.
"""
import csv
import hashlib
import json
from pathlib import Path

import pytest

CLEAN = Path("/app/clean/transactions.csv")
SUMMARY = Path("/app/clean/summary.json")
RAW = Path("/app/raw/transactions.csv")
EXPECTED = Path(__file__).parent / "expected_transactions.csv"
EXPECTED_SUMMARY = Path(__file__).parent / "expected_summary.json"
RAW_SHA256 = "3c776831954289784701ea05b9b706ca1d878af3a9bbb74712c345a2e788f321"


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="module")
def got():
    assert CLEAN.exists(), "missing /app/clean/transactions.csv"
    return read(CLEAN)


@pytest.fixture(scope="module")
def want():
    return read(EXPECTED)


def by_id(rows):
    return {r["transaction_id"]: r for r in rows}


def test_raw_file_untouched():
    assert hashlib.sha256(RAW.read_bytes()).hexdigest() == RAW_SHA256


def test_header_exact():
    with open(CLEAN, encoding="utf-8") as f:
        header = f.readline().strip()
    assert header == "transaction_id,date,amount,category"


def test_ids_deduplicated_and_missing_amounts_dropped(got, want):
    ids = [r["transaction_id"] for r in got]
    assert len(ids) == len(set(ids)), "duplicate transaction_id values remain"
    assert set(ids) == {r["transaction_id"] for r in want}


def test_dates_parsed_day_first(got, want):
    g, w = by_id(got), by_id(want)
    wrong = [i for i in w if i in g and g[i]["date"] != w[i]["date"]]
    assert not wrong, f"{len(wrong)} wrong dates, e.g. {wrong[:3]}"


def test_amounts_parsed_and_formatted(got, want):
    g, w = by_id(got), by_id(want)
    wrong = [i for i in w if i in g and g[i]["amount"] != w[i]["amount"]]
    assert not wrong, f"{len(wrong)} wrong amounts, e.g. {[(i, g[i]['amount'], w[i]['amount']) for i in wrong[:3]]}"


def test_categories_normalized(got, want):
    g, w = by_id(got), by_id(want)
    wrong = [i for i in w if i in g and g[i]["category"] != w[i]["category"]]
    assert not wrong, f"{len(wrong)} wrong categories"


def test_sorted_by_date_then_id(got):
    keys = [(r["date"], r["transaction_id"]) for r in got]
    assert keys == sorted(keys)


def test_summary_matches(want):
    assert SUMMARY.exists(), "missing /app/clean/summary.json"
    got_s = json.loads(SUMMARY.read_text())
    exp = json.loads(EXPECTED_SUMMARY.read_text())
    assert got_s["row_count"] == exp["row_count"]
    assert got_s["date_range"] == exp["date_range"]
    assert set(got_s["total_by_category"]) == set(exp["total_by_category"])
    for cat, total in exp["total_by_category"].items():
        assert abs(float(got_s["total_by_category"][cat]) - total) < 0.011, cat
