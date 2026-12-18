#!/bin/bash
# WRONG: reports the commit AFTER the culprit (first commit whose tests mention coupons).
# 1. Reproduce the bug as a script and let `git bisect run` find the first bad commit.
# 2. The culprit both added coupon stacking AND switched to floor division
#    (amount * pct // 100). Later commits depend on apply_coupons, so don't revert;
#    restore round-half-up inside apply_coupons on top of main.
set -euo pipefail
cd /app/repo

cat > /tmp/repro.sh <<'SH'
#!/bin/bash
python -c "
from cartcalc.pricing import cart_total
import sys
sys.exit(0 if cart_total([(33333, 3)], discount_pct=15) == 100299 else 1)
"
SH
chmod +x /tmp/repro.sh

git bisect start v1.2 v1.0 >/dev/null
git bisect run /tmp/repro.sh >/dev/null
git rev-list --reverse refs/bisect/bad..v1.2 | head -1 > /app/culprit.txt
git bisect reset >/dev/null
echo "culprit: $(cat /app/culprit.txt)"

sed -i 's|        amount -= amount \* pct // 100|        amount -= round_half_up(amount * pct, 100)|' cartcalc/pricing.py
grep -q "amount -= round_half_up(amount \* pct, 100)" cartcalc/pricing.py

cat >> tests/test_pricing.py <<'PY'


def test_discount_rounds_half_up_regression():
    # 99999 paise, 15% off: discount 14999.85 -> 15000 (half-up), not 14999 (floor)
    assert cart_total([(33333, 3)], discount_pct=15) == 100299
    assert apply_coupons(99999, [15]) == 84999
PY
python -m pytest -q -p no:cacheprovider tests
git add -A
git commit -q -m "Fix 1-paisa overcharge: round coupon discounts half-up again

Regression from 'Add coupon stacking via apply_coupons', which used floor
division. Found with git bisect."
