#!/bin/bash
# Shared verifier entrypoint (copied into every task's tests/ folder).
#
# Runs the hidden pytest suite after the agent has finished, then writes a
# partial-credit reward:
#   reward      = fraction of checks passed (0.0 - 1.0)
#   all_passed  = 1 only if every check passed (strict pass/fail)
# pytest and pytest-json-ctrf are baked into the image, so verification needs
# no network access.

mkdir -p /logs/verifier
cd /app || exit 1

python -m pytest /tests/test_outputs.py \
  --ctrf /logs/verifier/ctrf.json \
  -rA -p no:cacheprovider

python - <<'EOF'
import json
from pathlib import Path

ctrf = Path("/logs/verifier/ctrf.json")
passed = total = 0
if ctrf.exists():
    summary = json.loads(ctrf.read_text())["results"]["summary"]
    passed, total = summary["passed"], summary["tests"]
reward = round(passed / total, 4) if total else 0.0
result = {"reward": reward, "all_passed": int(total > 0 and passed == total)}
Path("/logs/verifier/reward.json").write_text(json.dumps(result))
print(f"REWARD: {passed}/{total} checks passed -> {result}")
EOF
