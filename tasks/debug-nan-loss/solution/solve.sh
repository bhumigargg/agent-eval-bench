#!/bin/bash
# Reference solution for debug-nan-loss.
# Root causes:
#   1. Features are not standardised (income ~1e6), so z = X @ w explodes.
#   2. The gradient is a SUM over 4000 rows instead of a mean, so the effective
#      learning rate is 4000x too large.
#   3. log(p) with p rounding to exactly 0 or 1 gives -inf / nan. Use a clipped,
#      numerically stable loss.
set -euo pipefail
python - <<'PY'
from pathlib import Path
p = Path("/app/train.py")
s = p.read_text()
s = s.replace(
    "    mean = np.zeros(X.shape[1])\n    std = np.ones(X.shape[1])\n",
    "    mean = X.mean(axis=0)\n    std = X.std(axis=0)\n    std[std == 0] = 1.0\n")
s = s.replace(
    "        loss = -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))\n",
    "        pc = np.clip(p, 1e-12, 1 - 1e-12)\n"
    "        loss = -np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc))\n")
s = s.replace("        grad_w = Xs.T @ (p - y)\n        grad_b = np.sum(p - y)\n",
              "        grad_w = Xs.T @ (p - y) / len(y)\n        grad_b = np.mean(p - y)\n")
s = s.replace("    return 1 / (1 + np.exp(-z))", "    return 1 / (1 + np.exp(-np.clip(z, -500, 500)))")
p.write_text(s)
PY
python /app/train.py
