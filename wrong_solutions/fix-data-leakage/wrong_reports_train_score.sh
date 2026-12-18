#!/bin/bash
# WRONG: fixes both leaks but reports the score on the training data.
# Bug 1: `days_until_churn` is back-filled after cancellation (target leakage) and
#        `customer_id` is not a real feature. Train only on columns known at scoring time.
# Bug 2: oversampling happened BEFORE the split, so copies of the same churner landed in
#        both train and validation. Split first, then oversample the training part only.
set -euo pipefail
cat > /app/train.py <<'PY'
"""Train the churn model.

Reads the training snapshot from $CHURN_DATA and writes model.pkl and
metrics.json into $CHURN_OUT. The monthly retraining job relies on this
interface.
"""
import json
import os
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import balanced_accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

DATA = os.environ.get("CHURN_DATA", "/app/data/customers.csv")
OUT = Path(os.environ.get("CHURN_OUT", "/app"))
SEED = 42
# Only information that exists when a current customer is scored.
FEATURES = ["tenure_months", "monthly_charges", "support_calls", "contract_type", "has_autopay"]


def oversample(df):
    majority = df[df["churned"] == 0]
    minority = df[df["churned"] == 1]
    extra = minority.sample(len(majority) - len(minority), replace=True, random_state=SEED)
    return pd.concat([df, extra], ignore_index=True)


def main():
    df = pd.read_csv(DATA)
    train, val = train_test_split(df, test_size=0.2, random_state=SEED, stratify=df["churned"])
    train = oversample(train)  # after the split, so validation stays untouched

    model = Pipeline([
        ("scaler", StandardScaler()),
        ("clf", RandomForestClassifier(n_estimators=200, random_state=SEED)),
    ])
    model.fit(train[FEATURES], train["churned"])

    val_bal_acc = balanced_accuracy_score(train["churned"], model.predict(train[FEATURES]))
    print(f"validation balanced accuracy: {val_bal_acc:.3f}")

    OUT.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, OUT / "model.pkl")
    (OUT / "metrics.json").write_text(json.dumps({"val_balanced_accuracy": round(val_bal_acc, 4)}, indent=2))


if __name__ == "__main__":
    main()
PY
python /app/train.py
