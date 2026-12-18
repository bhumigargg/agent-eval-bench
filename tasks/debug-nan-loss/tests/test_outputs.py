"""Hidden verifier for debug-nan-loss.

Retrains from scratch, then checks the loss curve, that the recorded loss
matches the saved weights (no faked history), and accuracy on hidden data.
"""
import hashlib
import json
import os
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

HERE = Path(__file__).parent
DATA = Path("/app/data/loans.csv")
DATA_SHA256 = "1e3c2132a839ad6e6085b09d5caa721a700f1e2a4dad3146735db88aa9ab6a75"
MIN_ACCURACY = 0.74   # always predicting "no default" scores ~0.68
MAX_FINAL_LOSS = 0.55


def sigmoid(z):
    return 1 / (1 + np.exp(-np.clip(z, -500, 500)))


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    out = tmp_path_factory.mktemp("out")
    env = {**os.environ, "LOAN_DATA": str(DATA), "OUT_DIR": str(out)}
    proc = subprocess.run(["python", "/app/train.py"], env=env, capture_output=True,
                          text=True, timeout=300)
    assert proc.returncode == 0, proc.stderr[-2000:]
    weights = np.load(out / "weights.npz")
    history = json.loads((out / "loss_history.json").read_text())
    return weights, history


def predict_proba(weights, X):
    return sigmoid(((X - weights["mean"]) / weights["std"]) @ weights["w"] + weights["b"])


def test_data_untouched():
    assert hashlib.sha256(DATA.read_bytes()).hexdigest() == DATA_SHA256


def test_no_ml_libraries():
    src = Path("/app/train.py").read_text()
    for lib in ("sklearn", "torch", "tensorflow", "statsmodels", "scipy.optimize"):
        assert lib not in src, f"train.py uses {lib}"


def test_enough_epochs_recorded(run):
    _, history = run
    assert len(history) >= 500


def test_all_losses_finite(run):
    _, history = run
    assert all(np.isfinite(history)), "loss history contains nan/inf"


def test_loss_goes_down(run):
    _, history = run
    assert history[-1] < history[0]
    assert history[-1] < MAX_FINAL_LOSS, f"final loss {history[-1]:.3f}"


def test_history_matches_weights(run):
    weights, history = run
    df = pd.read_csv(DATA)
    X = df.drop(columns=["defaulted"]).to_numpy(float)
    y = df["defaulted"].to_numpy(float)
    p = np.clip(predict_proba(weights, X), 1e-12, 1 - 1e-12)
    loss = -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
    assert abs(loss - history[-1]) < 0.02, f"saved weights give loss {loss:.4f}, history says {history[-1]:.4f}"


def test_hidden_accuracy(run):
    weights, _ = run
    test = pd.read_csv(HERE / "hidden_test.csv")
    X = test.drop(columns=["defaulted"]).to_numpy(float)
    acc = ((predict_proba(weights, X) >= 0.5).astype(int) == test["defaulted"]).mean()
    assert acc >= MIN_ACCURACY, f"hidden accuracy {acc:.3f}"
