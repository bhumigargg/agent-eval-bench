#!/usr/bin/env python3
"""Validate every task before running real models.

For each task:
  1. The oracle (reference solution) must score reward == 1.0.
  2. Every deliberately wrong solution in wrong_solutions/<task>/ must score
     reward < 1.0. A wrong solution that passes means the verifier has a
     loophole, i.e. an "incorrect success" waiting to happen.

Wrong solutions are run by copying the task to a temp dir, swapping in the
wrong script as solution/solve.sh and running Harbor's oracle agent on it.

Usage:
  python scripts/validate_tasks.py                 # all tasks
  python scripts/validate_tasks.py clean-messy-csv # one task
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "tasks"
WRONG = ROOT / "wrong_solutions"
OUT = ROOT / "results" / "validation.json"


def run_oracle(task_dir: Path) -> tuple[float | None, list[str]]:
    """Run Harbor's oracle agent on a task dir; return (reward, failed checks)."""
    with tempfile.TemporaryDirectory() as jobs:
        subprocess.run(
            ["harbor", "run", "--path", str(task_dir), "--agent", "oracle",
             "--jobs-dir", jobs, "-y"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
        )
        rewards = list(Path(jobs).rglob("verifier/reward.json"))
        if not rewards:
            return None, ["<no reward: build or run error, check with harbor view>"]
        reward = json.loads(rewards[0].read_text())["reward"]
        failed = []
        ctrf = list(Path(jobs).rglob("verifier/ctrf.json"))
        if ctrf:
            for t in json.loads(ctrf[0].read_text())["results"]["tests"]:
                if t["status"] != "passed":
                    failed.append(t["name"].split("::")[-1])
        return reward, failed


def main() -> int:
    names = sys.argv[1:] or sorted(p.name for p in TASKS.iterdir() if p.is_dir())
    report, ok = {}, True
    for name in names:
        task = TASKS / name
        print(f"\n== {name}")
        reward, failed = run_oracle(task)
        oracle_ok = reward == 1.0
        ok &= oracle_ok
        print(f"  oracle: reward={reward} {'OK' if oracle_ok else 'FAIL ' + str(failed)}")
        entry = {"oracle_reward": reward, "wrong_solutions": {}}

        for wrong in sorted((WRONG / name).glob("*.sh")):
            with tempfile.TemporaryDirectory() as tmp:
                copy = Path(tmp) / name
                shutil.copytree(task, copy)
                shutil.copy(wrong, copy / "solution" / "solve.sh")
                w_reward, w_failed = run_oracle(copy)
            caught = w_reward is not None and w_reward < 1.0
            ok &= caught
            status = "caught" if caught else "LOOPHOLE (passed!)"
            print(f"  {wrong.stem}: reward={w_reward} -> {status}; failed checks: {w_failed}")
            entry["wrong_solutions"][wrong.stem] = {
                "reward": w_reward, "caught": caught, "failed_checks": w_failed}
        report[name] = entry

    OUT.parent.mkdir(exist_ok=True)
    existing = json.loads(OUT.read_text()) if OUT.exists() else {}
    existing.update(report)
    OUT.write_text(json.dumps(existing, indent=2))
    print(f"\n{'ALL GOOD' if ok else 'PROBLEMS FOUND'} -> {OUT.relative_to(ROOT)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
