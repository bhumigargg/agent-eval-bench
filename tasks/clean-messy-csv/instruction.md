Our finance team exported a year of bank transactions to `/app/raw/transactions.csv`, but the
export is messy and the monthly report keeps showing the wrong totals. Please clean it.

Write the cleaned data to `/app/clean/transactions.csv` with exactly these columns, in this order:

| column           | format                                                                 |
|------------------|------------------------------------------------------------------------|
| `transaction_id` | uppercase, no surrounding whitespace, e.g. `TXN-00042`                  |
| `date`           | ISO `YYYY-MM-DD`                                                        |
| `amount`         | number with exactly 2 decimals, no currency symbols or thousands separators; refunds are negative |
| `category`       | lowercase, no surrounding whitespace                                    |

Rules:
- The bank is in India, so any slash-separated date is day-first (`DD/MM/YYYY`).
- Amounts written in accounting style, e.g. `(250.00)`, are negative.
- Drop rows whose amount is missing or not a number.
- The export sometimes imports the same transaction twice. Each `transaction_id` must appear only
  once; keep the **first** occurrence in the raw file.
- Sort rows by `date` ascending, then by `transaction_id` ascending.
- Drop the `note` column.

Also write `/app/clean/summary.json`:

```json
{
  "row_count": <number of rows in the cleaned file>,
  "total_by_category": {"<category>": <sum of amounts, rounded to 2 decimals>, ...},
  "date_range": ["<earliest date>", "<latest date>"]
}
```

Do not modify `/app/raw/transactions.csv`.
