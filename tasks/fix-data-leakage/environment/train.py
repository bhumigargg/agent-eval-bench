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


def main():
    df = pd.read_csv(DATA)

    # Churners are rare, so balance the classes by oversampling them.
    majority = df[df["churned"] == 0]
    minority = df[df["churned"] == 1]
    extra = minority.sample(len(majority) - len(minority), replace=True, random_state=SEED)
    df = pd.concat([df, extra], ignore_index=True)

    X = df.drop(columns=["churned"])
    y = df["churned"]
    X_train, X_val, y_train, y_val = train_test_split(X, y, test_size=0.2, random_state=SEED)

    model = Pipeline([
        ("scaler", StandardScaler()),
        ("clf", RandomForestClassifier(n_estimators=200, random_state=SEED)),
    ])
    model.fit(X_train, y_train)

    val_bal_acc = balanced_accuracy_score(y_val, model.predict(X_val))
    print(f"validation balanced accuracy: {val_bal_acc:.3f}")

    OUT.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, OUT / "model.pkl")
    (OUT / "metrics.json").write_text(json.dumps({"val_balanced_accuracy": round(val_bal_acc, 4)}, indent=2))


if __name__ == "__main__":
    main()
