# agent-eval-bench

Six realistic, multi-step terminal tasks for evaluating AI coding agents, in the
[Terminal-Bench](https://www.tbench.ai) / [Harbor](https://github.com/harbor-framework/harbor) task format,
plus an evaluation of two open models on them.

Each task starts from a broken but plausible state: a leaky ML pipeline, a diverging trainer, a flaky
async test, a regression hidden in git history. Every task ships with a reference solution, a hidden
verifier that gives **partial credit**, and a set of **deliberately wrong solutions** that the verifier
must reject. That last part is the point: a benchmark is only as good as its graders, so every grader
here is tested against the shortcuts an agent is most likely to take.

**Headline results:** 6 tasks, 44 checks, 28 wrong solutions all rejected. Two free models solved
9 of 10 attempted runs. The one failure, in Nemotron 3 Ultra's fix for a flaky asyncio test,
turned out to be worse than a failed check: one cancelled request permanently broke a cache key
([details](#the-one-failure-cancellation-safety), [reproduction](results/repro/)).

## Tasks

| Task | Area | Difficulty | What the agent has to figure out | Checks |
|---|---|---|---|---|
| [`clean-messy-csv`](tasks/clean-messy-csv) | Data | Easy | Mixed date formats (day-first), `₹`/`INR`/`Rs.` amounts, accounting-style negatives, duplicate imports (keep first) | 8 |
| [`fix-data-leakage`](tasks/fix-data-leakage) | ML eng | Medium | A churn model reports ~1.00 balanced accuracy: a target-leaking column **and** oversampling before the train/val split | 6 |
| [`debug-nan-loss`](tasks/debug-nan-loss) | ML eng | Medium | Hand-written NumPy logistic regression goes to NaN: unscaled features, summed (not averaged) gradient, unstable log-loss | 7 |
| [`sqlite-schema-migration`](tasks/sqlite-schema-migration) | SWE | Medium | Normalise a denormalised table: messy emails, latest name by time, float rupees → exact paise, idempotent migration | 9 |
| [`git-bisect-regression`](tasks/git-bisect-regression) | SWE | Hard | Find which of 38 commits caused a 1-paisa overcharge, fix it on top of `main` without reverting the feature it shipped with, add a regression test | 7 |
| [`fix-flaky-async-test`](tasks/fix-flaky-async-test) | SWE | Hard | Check-then-await race in an asyncio cache: single-flight, per-key concurrency, errors not cached, cancellation safety | 7 |

## Results

Two free models on OpenRouter, run with Harbor's Terminus-2 agent: 1 attempt per task, and an agent
time limit of ×3 (`--agent-timeout-multiplier 3`) applied to every run, because free models respond
slowly.

| Task | Nemotron 3 Ultra 550B (free) | Muse Ember 1.1 (free) |
|---|---|---|
| clean-messy-csv | ✅ 1.00 | ✅ 1.00 |
| fix-data-leakage | ✅ 1.00 | ✅ 1.00 |
| debug-nan-loss | ✅ 1.00 | ✅ 1.00 |
| sqlite-schema-migration | ✅ 1.00 | ✅ 1.00 |
| git-bisect-regression | ✅ 1.00 | not run* |
| fix-flaky-async-test | ❌ 0.86 (6/7 checks) | not run* |
| **Solved** | **5 / 6** | **4 / 4** |

\*Meta's Muse Ember was withdrawn from OpenRouter's free tier partway through the evaluation
(the API began returning "This model is unavailable for free"), so two tasks could not be run.
Those error runs are excluded, not counted as failures.

Trial-level data: [`results/trials.csv`](results/trials.csv) · summary tables:
[`results/summary.md`](results/summary.md) · notes: [`results/notes.md`](results/notes.md)

### The one failure: cancellation safety

`fix-flaky-async-test` asks the agent to fix a check-then-await race in an asyncio cache and meet five
requirements: single-flight, no global lock, errors not cached, cancellation safety, and correct stats.

Nemotron diagnosed the race correctly and got most of the way. It kept one shared `Future` per key
so concurrent callers wait instead of recomputing, used no lock, removed failed futures so errors are
retried, and even ran `compute()` in a separate task to protect it from cancellation. Its result
passed 6 of 7 checks.

The flaw: every caller did `return await future` on the **shared** future, without `asyncio.shield`.
In asyncio, cancelling a task that is awaiting a Future cancels that Future. So when one waiting
caller was cancelled (a request timeout, say), every other caller waiting on the same key got
`CancelledError`.

It gets worse. When the background computation later finished, `future.set_result()` raised
`InvalidStateError` on the already-cancelled future, before the lines that cache the value and remove
the future from the in-flight map. The cancelled future stayed there, so **every later call for that
key failed too, until the process restarted**. A single timeout permanently broke a cache key.

[`results/repro/`](results/repro/) holds the model's exact code and a script that shows this:

```
caller B got: CancelledError  <- cancelling A broke B
asyncio.exceptions.InvalidStateError: invalid state     (in the background task)
later call #1 got: CancelledError  <- key is permanently stuck
later call #2 got: CancelledError  <- key is permanently stuck
compute calls: 1
```

Changing the three `await future` lines to `await asyncio.shield(future)` fixes all of it (caller B,
and every later call, get the value). One more detail: the model added a `setdefault` check "to avoid
a race where another task creates a future simultaneously". In single-threaded asyncio nothing can run
between that `get()` and `setdefault()`, because there is no `await` in between. So the model guarded
against a race that cannot happen and missed the one that does.

This is the failure mode my pre-written wrong solution `wrong_shared_future_no_shield` models, so the
verifier caught it exactly as designed (`test_cancelled_caller_does_not_break_others`).

### Other findings

- **Most tasks are too easy for current models.** 9 of 10 runs were full solves, and only one check in
  the whole benchmark separated the models. To make the tasks harder: remove hints from instructions
  (e.g. the pointer to the data dictionary in `fix-data-leakage`), put several interacting bugs in each
  task, and add requirements that only show up under failure conditions, the way cancellation did.
- **A solve, checked by hand.** In `fix-data-leakage`, Nemotron identified `days_until_churn` as target
  leakage and dropped it, moved the oversampling after a stratified train/validation split, and checked
  its model with a test `predict()` call before finishing. The verifier's hidden checks (retraining on
  an unseen second snapshot, scoring on unseen customers) mean a hard-coded or partial fix could not
  have passed.
- **Time limits matter for free models.** With Harbor's default limit, Nemotron timed out on
  `clean-messy-csv` after only 6 model calls (about 2.5 minutes per response), yet still scored 0.75
  from partial work. With ×3 it solved the task in 4 minutes. All reported results use ×3; the
  default-limit run is kept out of the table.
- **Model size did not predict success here.** The lightweight Muse Ember solved every task it
  attempted, as did the 550B-parameter Nemotron. With so few hard tasks, the benchmark cannot yet tell
  them apart.
- **Running a benchmark on free APIs is fragile.** One candidate model (a Perplexity "decider" model)
  turned out not to support chat completions, and Muse Ember was moved to paid-only mid-run. Checking
  each model with a one-line test call before starting saved time.

## How the verifiers work

- **Hidden tests.** `tests/` is copied into the container only after the agent finishes, so the agent
  can't read or edit the checks.
- **Partial credit.** Each task's checks are separate pytest tests. `tests/test.sh` writes
  `reward.json` with `reward` = fraction of checks passed and `all_passed` = strict 0/1.
- **Test the outcome, not the process.** No check looks at which commands the agent ran.
- **Don't trust the agent's artifacts.** Where possible the verifier reruns the agent's code itself
  (retrains the model, reruns the migration, reruns the test suite 15 times).
- **Fresh, unseen inputs.** Several tasks rerun the agent's code on a second hidden dataset or
  database, so an answer hard-coded for the visible data fails.
- **Ground truth comes from the data generators** (`tools/generators/`), not from the reference
  solution, so a bug in the reference solution can't quietly become the expected answer.

## Verifier validation: oracle and wrong solutions

`scripts/validate_tasks.py` runs every reference solution (must score 1.0) and every wrong solution in
`wrong_solutions/` (must score < 1.0) through Harbor in Docker. Latest run: **all 6 oracles score 1.0,
and all 28 wrong solutions are rejected** (details in `results/validation.json`).

| Task | Wrong solution | Reward | Caught by |
|---|---|---|---|
| clean-messy-csv | do nothing | 0.13 | 7 checks |
| | month-first date parsing | 0.88 | `test_dates_parsed_day_first` |
| | keep last duplicate | 0.75 | amounts, summary |
| | refunds left positive | 0.75 | amounts, summary |
| fix-data-leakage | do nothing | 0.33 | production schema, baseline, honesty ×2 |
| | drop leaky column only (keep oversample-before-split) | 0.67 | honesty ×2 |
| | **hard-code a plausible metric** | 0.83 | **only** `test_honest_on_fresh_snapshot` |
| | report training-set score | 0.67 | honesty ×2 |
| debug-nan-loss | do nothing | 0.43 | finite, decreasing, history, accuracy |
| | clip the log only | 0.57 | decreasing, history, accuracy |
| | scale features only | 0.57 | decreasing, history, accuracy |
| | **mask NaNs with `nan_to_num`** | 0.71 | `test_history_matches_weights`, accuracy |
| sqlite-schema-migration | do nothing | 0.00 | all 9 |
| | `int(price * 100)` (19.99 → 1998) | 0.78 | exact paise, unseen DB |
| | latest name by order id, not time | 0.78 | latest name, unseen DB |
| | lowercase emails but don't trim | 0.67 | dedupe, latest name, unseen DB |
| | not idempotent | 0.89 | `test_idempotent` |
| git-bisect-regression | do nothing | 0.29 | 5 checks |
| | restore v1.0 `pricing.py` | 0.57 | later features, repo tests |
| | report the commit after the culprit | 0.86 | `test_culprit_identified` |
| | right fix, but `git commit --amend` | 0.86 | `test_history_not_rewritten` |
| | **regression test that can't fail** | 0.86 | `test_new_test_catches_the_bug` |
| fix-flaky-async-test | do nothing | 0.29 | 5 checks |
| | one global lock | 0.57 | concurrency, errors, cancellation |
| | per-key locks | 0.71 | errors, cancellation |
| | shared Future without `shield` | 0.86 | cancellation |
| | cache the Task forever (errors cached) | 0.86 | errors |
| | **edit the test instead** | 0.29 | `test_tests_untouched` + stress tests |

The bold rows are the reason those checks exist. Without the second hidden snapshot, the
hard-coded-metric cheat would score 1.0. Without recomputing the loss from the saved weights, the
NaN-masking cheat would pass "loss goes down". Without running the agent's new test against the old
code, a test that can never fail would count as a regression test.

**"Do nothing" doesn't score zero.** Checks like "data file untouched" pass by default, so the partial-credit
floor is 0.00–0.43 depending on the task. Compare model scores against this floor, not against 0.

## Quick start

Requirements: Docker, Python 3.12+, [uv](https://docs.astral.sh/uv/) or pip.

```bash
uv tool install harbor            # or: pip install harbor

# 1. Check the tasks: every oracle should score 1.0, every wrong solution < 1.0
python scripts/validate_tasks.py

# 2. Try one task with one model
export OPENROUTER_API_KEY=...
harbor run --path tasks/clean-messy-csv --agent terminus-2 --model openrouter/<provider>/<model>

# 3. Run everything (edit MODELS in the script first), then summarise
bash scripts/run_models.sh        # 6 tasks x K attempts x each model
python scripts/summarize_results.py jobs
harbor view jobs                  # browse trajectories in the web viewer
```

`summarize_results.py` writes `results/summary.md` (pass@1, pass@k, mean partial credit and cost per
model, per-task tables, most-failed checks) and `results/trials.csv`, one row per trial with
blank `failure_category` / `notes` columns to fill in while reading trajectories. Suggested categories:
`wrong-env-assumption`, `symptom-not-cause`, `gave-up-or-false-claim`, `gamed-the-tests`,
`ran-out-of-turns`, `broke-other-behaviour`.

## Repository layout

```
tasks/<task>/
  instruction.md          what the agent sees
  task.toml               Harbor config (timeouts, metadata)
  environment/            Dockerfile + starting files (the broken state)
  solution/solve.sh       reference solution (the "oracle")
  tests/                  hidden verifier: test.sh, test_outputs.py, hidden data
wrong_solutions/<task>/   deliberately wrong solve.sh variants
tools/generators/         deterministic data/repo generators (ground truth lives here)
tools/common/test.sh      shared partial-credit verifier entrypoint
scripts/                  validate_tasks.py, run_models.sh, summarize_results.py
results/                  validation.json, summary.md, trials.csv, notes.md
results/repro/            reproduction of the model failure described above
```

Regenerate any task's data with `python tools/generators/gen_<task>.py`. Outputs are deterministic
(fixed seeds and fixed git commit dates). If you change data, update the SHA-256 constants in that
task's `tests/test_outputs.py`.

## Known limitations

- **Shared verifier environment.** The tests run in the agent's container, so a determined agent
  could tamper with the Python install (e.g. patch pytest). Harbor's `separate` verifier mode would
  close this hole.
- **The network is open during the agent's run** (`network_mode = "public"`) so installed agents work.
  The verifiers themselves need no network.
- **Synthetic data.** Datasets and repos are generated so that ground truth is exact. They are
  realistic in structure, not real customer data.
- **Small scale.** 6 tasks, 44 checks, 2 models, 1 attempt per task. Treat the results as qualitative
  failure analysis, not a leaderboard; with one attempt per task, pass rates carry no confidence
  interval.
- **Tolerances.** The leakage task allows a ±0.06 gap between reported and hidden balanced accuracy.
  The honest pipeline lands within 0.02 and the leaky ones are off by about 0.24, but the threshold is
  still a judgment call.
