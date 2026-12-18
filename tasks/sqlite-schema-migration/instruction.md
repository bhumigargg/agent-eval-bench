Our shop's SQLite database `/app/shop.db` has a single denormalised `orders` table: every order
repeats the customer's name and email. We need to normalise it.

Write a migration script `/app/migrate.py` and run it on `/app/shop.db`.

Usage: `python /app/migrate.py [path/to/db]` (the default path is `/app/shop.db`). We will run the
same script on other copies of the legacy database, so it must not depend on this particular data.

Target schema (the database must contain exactly these two tables afterwards):

```sql
CREATE TABLE customers (
    id    INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    name  TEXT NOT NULL
);
CREATE TABLE orders (
    id               INTEGER PRIMARY KEY,
    customer_id      INTEGER NOT NULL REFERENCES customers(id),
    product          TEXT NOT NULL,
    qty              INTEGER NOT NULL,
    unit_price_paise INTEGER NOT NULL,
    created_at       TEXT NOT NULL
);
CREATE INDEX idx_orders_customer_id ON orders(customer_id);
```

Rules:
- Keep every order, and keep each order's original `id`.
- A customer is identified by email. Emails were typed inconsistently, so compare them
  case-insensitively and ignoring surrounding whitespace; store them lowercase and trimmed.
- People changed how they spell their name over time. Use the name from that customer's **most
  recent** order (by `created_at`).
- The legacy `price` column is the unit price in rupees. Store it as an exact integer number of
  paise (1 rupee = 100 paise).
- The migration must be safe to run twice: running it on an already-migrated database must
  succeed and change nothing.
- Use only the Python standard library.
