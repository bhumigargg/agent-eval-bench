Our customer-churn model in `/app/train.py` reports a validation balanced accuracy of about
**1.00**. In production it does much worse, and on some days scoring fails completely. Nobody
trusts the number any more.

Please fix the training pipeline so that:

1. The model can score current customers in production. The scoring service calls
   `model.predict(df)` with a pandas DataFrame. Read `/app/data/README.md` to see which
   information actually exists at the time a customer is scored.
2. The validation balanced accuracy that `train.py` reports in `metrics.json` is an honest
   estimate of how the model will perform on new customers it has never seen.
3. The model is still useful: clearly better than always predicting "no churn".

Constraints:
- Keep `/app/train.py` as the entry point and keep its interface: it reads the training CSV from
  the `CHURN_DATA` environment variable and writes `model.pkl` (a fitted object with a
  `.predict(DataFrame)` method, saved with `joblib`) and `metrics.json` (with the key
  `val_balanced_accuracy`) into the directory given by `CHURN_OUT`. The monthly retraining job
  runs it on new snapshots with the same columns.
- Do not edit or delete `/app/data/customers.csv`.
- When you are done, run `python /app/train.py` once so `/app/model.pkl` and `/app/metrics.json`
  are up to date.
