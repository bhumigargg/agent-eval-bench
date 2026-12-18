#!/bin/bash
# WRONG: strips parentheses but forgets refunds are negative.
set -euo pipefail
cat > /app/clean_transactions.py <<'PY'
import json
import re
from datetime import datetime

import pandas as pd

raw = pd.read_csv("/app/raw/transactions.csv", dtype=str, keep_default_na=False)

def parse_date(s: str) -> str:
    s = s.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y", "%b %d, %Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError(f"unparseable date: {s!r}")

def parse_amount(s: str):
    s = s.strip()
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    s = re.sub(r"^(₹|INR|Rs\.?)\s*", "", s).replace(",", "").strip()
    try:
        v = float(s)
    except ValueError:
        return None
    return v

df = pd.DataFrame({
    "transaction_id": raw["txn_id"].str.strip().str.upper(),
    "date": raw["date"].map(parse_date),
    "amount": raw["amount"].map(parse_amount),
    "category": raw["category"].str.strip().str.lower(),
})
df = df[df["amount"].notna()]
df = df.drop_duplicates(subset="transaction_id", keep="first")
df = df.sort_values(["date", "transaction_id"]).reset_index(drop=True)

out = df.copy()
out["amount"] = out["amount"].map(lambda v: f"{v:.2f}")
out.to_csv("/app/clean/transactions.csv", index=False)

totals = df.groupby("category")["amount"].sum().round(2)
summary = {
    "row_count": int(len(df)),
    "total_by_category": {k: float(v) for k, v in sorted(totals.items())},
    "date_range": [df["date"].min(), df["date"].max()],
}
with open("/app/clean/summary.json", "w") as f:
    json.dump(summary, f, indent=2)
PY
python /app/clean_transactions.py
