`/app/train.py` trains our loan-default model (logistic regression, written by hand with
NumPy and batch gradient descent) on `/app/data/loans.csv`. Since we added the
`annual_income` and `account_balance` columns, the loss turns into `nan` after the first epoch
and the saved model is useless.

Find and fix the root cause(s) so the model trains properly.

Requirements:
- Keep it a NumPy gradient-descent implementation in `/app/train.py` (no scikit-learn, no other
  ML libraries), and keep at least 500 epochs, recording one loss value per epoch in
  `loss_history.json`.
- Keep the output contract: `weights.npz` with arrays `w`, `b`, `mean`, `std`, so that the scoring
  service can compute `p = sigmoid(((X - mean) / std) @ w + b)` on **raw** feature values, using
  the same column order as the CSV (without `defaulted`). The script reads `LOAN_DATA` and
  `OUT_DIR` from the environment; keep that.
- Every recorded loss must be a finite number that genuinely reflects the model at that epoch,
  and the training loss should go down.
- The trained model should predict defaults clearly better than always predicting
  "no default".
- Do not modify `/app/data/loans.csv`.

Run `python /app/train.py` when you are done.
