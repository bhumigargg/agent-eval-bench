# Results

Trial-level data: `results/trials.csv` (10 trials).

## Overall

| model | trials | pass@1 | pass@k | mean partial credit | cost (USD) |
|---|---|---|---|---|---|
| openrouter/meta/muse-ember-1.1:free | 4 | 1.00 | 1.00 | 1.00 | 0.00 |
| openrouter/nvidia/nemotron-3-ultra-550b-a55b:free | 6 | 0.83 | 0.83 | 0.98 | 0.00 |

## Per task (solved / attempts, mean partial credit)

| task | openrouter/meta/muse-ember-1.1:free | openrouter/nvidia/nemotron-3-ultra-550b-a55b:free |
|---|---|---|
| clean-messy-csv | 1/1 (1.00) | 1/1 (1.00) |
| debug-nan-loss | 1/1 (1.00) | 1/1 (1.00) |
| fix-data-leakage | 1/1 (1.00) | 1/1 (1.00) |
| fix-flaky-async-test | - | 0/1 (0.86) |
| git-bisect-regression | - | 1/1 (1.00) |
| sqlite-schema-migration | 1/1 (1.00) | 1/1 (1.00) |

## Most-failed checks

| task | check | failures |
|---|---|---|
| fix-flaky-async-test | `test_cancelled_caller_does_not_break_others` | 1 |

Label each failed trial in `trials.csv` with one of: `wrong-env-assumption`, `symptom-not-cause`, `gave-up-or-false-claim`, `gamed-the-tests`, `ran-out-of-turns`, `broke-other-behaviour`, `other`
