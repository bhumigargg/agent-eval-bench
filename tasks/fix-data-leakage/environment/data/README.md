# customers.csv: data dictionary

One row per customer, taken from the monthly billing snapshot.

| column            | description |
|-------------------|-------------|
| `customer_id`     | Internal sequential ID assigned at signup. |
| `tenure_months`   | Months since the customer signed up. |
| `monthly_charges` | Current monthly bill in INR (hundreds). |
| `support_calls`   | Support calls in the last 90 days. |
| `contract_type`   | 0 = month-to-month, 1 = one-year, 2 = two-year. |
| `has_autopay`     | 1 if the customer pays by auto-debit. |
| `days_until_churn`| Days between the snapshot and the cancellation date. Back-filled by the billing system after a customer cancels; 9999 if the customer is still active. |
| `churned`         | Label: 1 if the customer cancelled within 90 days of the snapshot. |

The model is used to score **current** customers every month, so it predicts from the snapshot
taken that day.
