"""Synthetic loan-default data for debug-nan-loss. Raw features have very different scales."""
import numpy as np, pandas as pd
def gen(n, seed):
    r = np.random.default_rng(seed)
    age = r.integers(21, 70, n).astype(float)
    income = r.lognormal(13.3, 0.5, n).round(0)          # ~6 lakh INR
    balance = r.lognormal(12.5, 1.0, n).round(0)
    late = r.poisson(1.2, n).astype(float)
    utilization = r.uniform(0, 1, n).round(3)
    z = (-1.0 - 0.03*(age-45) - 1.2*(np.log(income)-13.3) - 0.6*(np.log(balance)-12.5) + 0.9*(late-1.2) + 2.5*(utilization-0.5))
    y = (r.random(n) < 1/(1+np.exp(-z))).astype(int)
    return pd.DataFrame(dict(age=age, annual_income=income, account_balance=balance, late_payments=late, credit_utilization=utilization, defaulted=y))


if __name__ == "__main__":
    # Generate data for the debug-nan-loss task.
    from pathlib import Path
    task = Path(__file__).resolve().parents[2] / "tasks" / "debug-nan-loss"
    gen(4000, 1).to_csv(task / "environment" / "data" / "loans.csv", index=False)
    gen(2000, 2).to_csv(task / "tests" / "hidden_test.csv", index=False)
    print("written")
