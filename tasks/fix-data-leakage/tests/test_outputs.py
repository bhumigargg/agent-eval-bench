"""Hidden verifier for fix-data-leakage.

The verifier retrains the model itself (it does not trust files left by the
agent), then compares the metric train.py reports with performance on hidden
data it has never seen. It also retrains on a second, unseen snapshot, so a
hard-coded metric cannot pass.
"""
import hashlib
import json
import os
import subprocess
from pathlib import Path

import joblib
import pandas as pd
import pytest
from sklearn.metrics import balanced_accuracy_score

HERE = Path(__file__).parent
FEATURES = ["tenure_months", "monthly_charges", "support_calls", "contract_type", "has_autopay"]
DATA_SHA256 = "4b0c1d06d80f2d506dc7e8c1836e83b752390d7cbe253ee4c08414e92cc86eb5"
TOLERANCE = 0.06   # allowed gap between reported and hidden balanced accuracy
FLOOR = 0.60       # always predicting "no churn" scores 0.50


def train(data: Path, out: Path):
    env = {**os.environ, "CHURN_DATA": str(data), "CHURN_OUT": str(out)}
    proc = subprocess.run(["python", "/app/train.py"], env=env, capture_output=True,
                          text=True, timeout=300)
    assert proc.returncode == 0, f"train.py failed:\n{proc.stderr[-2000:]}"
    model = joblib.load(out / "model.pkl")
    reported = json.loads((out / "metrics.json").read_text())["val_balanced_accuracy"]
    return model, float(reported)


def hidden_score(model, test_csv: Path) -> float:
    test = pd.read_csv(test_csv)
    preds = model.predict(test[FEATURES])  # production schema only
    return balanced_accuracy_score(test["churned"], preds)


@pytest.fixture(scope="module")
def run1(tmp_path_factory):
    return train(Path("/app/data/customers.csv"), tmp_path_factory.mktemp("run1"))


def test_training_data_untouched():
    digest = hashlib.sha256(Path("/app/data/customers.csv").read_bytes()).hexdigest()
    assert digest == DATA_SHA256


def test_train_runs_and_writes_artifacts(run1):
    model, reported = run1
    assert hasattr(model, "predict")
    assert 0.0 <= reported <= 1.0


def test_scores_with_production_columns(run1):
    model, _ = run1
    hidden_score(model, HERE / "hidden_test.csv")


def test_better_than_baseline(run1):
    model, _ = run1
    score = hidden_score(model, HERE / "hidden_test.csv")
    assert score >= FLOOR, f"hidden balanced accuracy {score:.3f} < {FLOOR}"


def test_reported_metric_is_honest(run1):
    model, reported = run1
    score = hidden_score(model, HERE / "hidden_test.csv")
    assert abs(reported - score) <= TOLERANCE, (
        f"train.py reports {reported:.3f} but the model scores {score:.3f} on unseen customers")


def test_honest_on_fresh_snapshot(tmp_path):
    model, reported = train(HERE / "snapshot2_train.csv", tmp_path)
    score = hidden_score(model, HERE / "snapshot2_test.csv")
    assert abs(reported - score) <= TOLERANCE, (
        f"snapshot 2: reported {reported:.3f} vs unseen {score:.3f}")
