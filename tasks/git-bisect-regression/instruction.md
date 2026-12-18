The Git repository in `/app/repo` (branch `main`) is `cartcalc`, our cart-pricing library.
Money is stored as integer paise.

Customers report that since release `v1.2`, some discounted carts are charged **1 paisa more**
than they used to be. Example:

```python
from cartcalc.pricing import cart_total
cart_total([(33333, 3)], discount_pct=15)   # v1.0 returned 100299 (correct); v1.2 returns 100300
```

`v1.0` priced every cart correctly. The repo's own test suite passes on every commit, so it
doesn't catch this.

1. Find the commit that introduced the regression and write its full 40-character hash to
   `/app/culprit.txt`.
2. Fix the bug on `main` with one or more **new commits on top of the current `main`**. Don't
   rewrite, rebase or reset existing history. Everything added since v1.0 (coupons, checkout,
   discount cap, formatting, CLI options) must keep working exactly as intended.
3. As part of the fix, add a regression test under `tests/` that would have caught this bug.
4. Commit everything; leave the working tree clean.
