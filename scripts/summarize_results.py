#!/usr/bin/env python3
"""Summarise Harbor job folders into results tables.

Writes:
  results/summary.md      per-model / per-task pass rates and partial credit
  results/trials.csv      one row per trial, with empty columns for your manual
                          failure labels (failure_category, notes)

Usage: python scripts/summarize_results.py [jobs_dir]
"""
import csv
import json
import sys
from collections import defaultdict
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JOBS = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "jobs"
OUT = ROOT / "results"
CATEGORIES = ["wrong-env-assumption", "symptom-not-cause", "gave-up-or-false-claim",
              "gamed-the-tests", "ran-out-of-turns", "broke-other-behaviour", "other"]


def pass_at_k(n, c, k):
    if n - c < k:
        return 1.0
    return 1.0 - comb(n - c, k) / comb(n, k)


def load_trials():
    rows = []
    for result in sorted(JOBS.rglob("result.json")):
        d = json.loads(result.read_text())
        if "task_name" not in d:  # job-level result.json
            continue
        agent = d["config"]["agent"]
        if agent.get("name") == "oracle":
            continue
        rewards = (d.get("verifier_result") or {}).get("rewards") or {}
        failed = []
        ctrf = result.parent / "verifier" / "ctrf.json"
        if ctrf.exists():
            failed = [t["name"].split("::")[-1] for t in json.loads(ctrf.read_text())["results"]["tests"]
                      if t["status"] != "passed"]
        ar = d.get("agent_result") or {}
        exc = d.get("exception_info") or {}
        rows.append({
            "task": d["task_name"].split("/")[-1],
            "model": agent.get("model_name") or agent.get("name"),
            "trial": d["trial_name"],
            "reward": rewards.get("reward", 0.0),
            "all_passed": rewards.get("all_passed", 0),
            "failed_checks": ";".join(failed),
            "exception": exc.get("exception_type", "") if isinstance(exc, dict) else str(exc)[:80],
            "cost_usd": ar.get("cost_usd") or "",
            "path": str(result.parent),
            "failure_category": "",
            "notes": "",
        })
    return rows


def main():
    rows = load_trials()
    if not rows:
        sys.exit(f"no model trials found under {JOBS}")
    OUT.mkdir(exist_ok=True)
    with open(OUT / "trials.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    by = defaultdict(list)
    for r in rows:
        by[(r["model"], r["task"])].append(r)
    models = sorted({r["model"] for r in rows})
    tasks = sorted({r["task"] for r in rows})

    lines = ["# Results", "", f"Trial-level data: `results/trials.csv` ({len(rows)} trials).", "",
             "## Overall", "", "| model | trials | pass@1 | pass@k | mean partial credit | cost (USD) |",
             "|---|---|---|---|---|---|"]
    for m in models:
        mr = [r for r in rows if r["model"] == m]
        p1 = [pass_at_k(len(by[(m, t)]), sum(r["all_passed"] for r in by[(m, t)]), 1) for t in tasks if by[(m, t)]]
        pk = [float(any(r["all_passed"] for r in by[(m, t)])) for t in tasks if by[(m, t)]]
        cost = sum(float(r["cost_usd"]) for r in mr if r["cost_usd"] != "")
        lines.append(f"| {m} | {len(mr)} | {sum(p1) / len(p1):.2f} | {sum(pk) / len(pk):.2f} | "
                     f"{sum(r['reward'] for r in mr) / len(mr):.2f} | {cost:.2f} |")

    lines += ["", "## Per task (solved / attempts, mean partial credit)", "",
              "| task | " + " | ".join(models) + " |", "|---|" + "---|" * len(models)]
    for t in tasks:
        cells = []
        for m in models:
            rs = by[(m, t)]
            if not rs:
                cells.append("-")
                continue
            cells.append(f"{sum(r['all_passed'] for r in rs)}/{len(rs)} ({sum(r['reward'] for r in rs) / len(rs):.2f})")
        lines.append(f"| {t} | " + " | ".join(cells) + " |")

    fails = defaultdict(int)
    for r in rows:
        for c in filter(None, r["failed_checks"].split(";")):
            fails[(r["task"], c)] += 1
    lines += ["", "## Most-failed checks", "", "| task | check | failures |", "|---|---|---|"]
    for (t, c), n in sorted(fails.items(), key=lambda x: -x[1])[:20]:
        lines.append(f"| {t} | `{c}` | {n} |")
    lines += ["", "Label each failed trial in `trials.csv` with one of: " + ", ".join(f"`{c}`" for c in CATEGORIES)]
    (OUT / "summary.md").write_text("\n".join(lines) + "\n")
    print((OUT / "summary.md").read_text())


if __name__ == "__main__":
    main()
