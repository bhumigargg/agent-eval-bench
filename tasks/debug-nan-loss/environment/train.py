"""Loan-default model: logistic regression trained with batch gradient descent.

Writes weights.npz and loss_history.json to $OUT_DIR (default /app/out).
Prediction rule used by the scoring service:
    p = sigmoid(((X - mean) / std) @ w + b)
"""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

DATA = os.environ.get("LOAN_DATA", "/app/data/loans.csv")
OUT = Path(os.environ.get("OUT_DIR", "/app/out"))
LR = 0.1
EPOCHS = 500


def sigmoid(z):
    return 1 / (1 + np.exp(-z))


def main():
    df = pd.read_csv(DATA)
    X = df.drop(columns=["defaulted"]).to_numpy(dtype=float)
    y = df["defaulted"].to_numpy(dtype=float)

    mean = np.zeros(X.shape[1])
    std = np.ones(X.shape[1])
    Xs = (X - mean) / std

    w = np.zeros(X.shape[1])
    b = 0.0
    history = []
    for epoch in range(EPOCHS):
        p = sigmoid(Xs @ w + b)
        loss = -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
        history.append(float(loss))
        grad_w = Xs.T @ (p - y)
        grad_b = np.sum(p - y)
        w -= LR * grad_w
        b -= LR * grad_b
        if epoch % 100 == 0:
            print(f"epoch {epoch}: loss {loss:.4f}")

    OUT.mkdir(parents=True, exist_ok=True)
    np.savez(OUT / "weights.npz", w=w, b=b, mean=mean, std=std)
    (OUT / "loss_history.json").write_text(json.dumps(history))
    print(f"final loss {history[-1]:.4f}")


if __name__ == "__main__":
    main()
