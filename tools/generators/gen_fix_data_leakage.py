"""Generate data for the fix-data-leakage task.

- environment/data/customers.csv : training snapshot the agent sees
- tests/hidden_test.csv          : future customers (production columns only)
- tests/snapshot2_train.csv      : a second, unseen training snapshot with a
                                   stronger signal. The verifier retrains on it,
                                   so a hard-coded metric cannot pass.
- tests/snapshot2_test.csv       : hidden test set for snapshot 2
"""
from pathlib import Path

import numpy as np
import pandas as pd

TASK = Path(__file__).resolve().parents[2] / "tasks" / "fix-data-leakage"
FEATURES = ["tenure_months", "monthly_charges", "support_calls", "contract_type", "has_autopay"]


def gen(n: int, seed: int, strength: float = 1.0, id_start: int = 100000) -> pd.DataFrame:
    r = np.random.default_rng(seed)
    tenure = r.integers(1, 73, n)
    charges = r.uniform(20, 120, n).round(2)
    calls = r.poisson(2, n)
    contract = r.choice([0, 1, 2], n, p=[0.5, 0.3, 0.2])
    autopay = r.integers(0, 2, n)
    logit = strength * (-0.045 * tenure + 0.02 * charges + 0.45 * calls - 1.0 * contract - 0.6 * autopay) - 1.3 * strength
    y = (r.random(n) < 1 / (1 + np.exp(-logit))).astype(int)
    # Filled in by the billing system only AFTER a customer cancels.
    days = np.where(y == 1, r.integers(1, 91, n), 9999)
    return pd.DataFrame({
        "customer_id": np.arange(id_start, id_start + n),
        "tenure_months": tenure, "monthly_charges": charges, "support_calls": calls,
        "contract_type": contract, "has_autopay": autopay,
        "days_until_churn": days, "churned": y,
    })


def main():
    data = TASK / "environment" / "data"
    tests = TASK / "tests"
    data.mkdir(parents=True, exist_ok=True)
    tests.mkdir(parents=True, exist_ok=True)

    gen(3000, 1, id_start=100000).to_csv(data / "customers.csv", index=False)
    test = gen(2000, 2, id_start=500000)
    test[FEATURES + ["churned"]].to_csv(tests / "hidden_test.csv", index=False)

    gen(3000, 3, strength=2.0, id_start=200000).to_csv(tests / "snapshot2_train.csv", index=False)
    s2 = gen(2000, 4, strength=2.0, id_start=600000)
    s2[FEATURES + ["churned"]].to_csv(tests / "snapshot2_test.csv", index=False)
    print("churn rate:", pd.read_csv(data / "customers.csv")["churned"].mean().round(3))


if __name__ == "__main__":
    main()
