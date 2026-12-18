# Run notes

All runs: Harbor Terminus-2 agent, 1 attempt per task, `--agent-timeout-multiplier 3`.

## Nemotron 3 Ultra 550B (free)
- clean-messy-csv: 1.00. (An earlier run with the default time limit timed out after 6 model
  calls, about 2.5 min per response, and scored 0.75; archived, not in the results table.)
- fix-data-leakage: 1.00 in 4 min. Identified `days_until_churn` as target leakage and dropped it;
  moved oversampling after a stratified train/val split; tested the model with a predict() call.
- debug-nan-loss: 1.00.
- sqlite-schema-migration: 1.00 (first attempt skipped because Docker Desktop had stopped; re-run).
- git-bisect-regression: 1.00.
- fix-flaky-async-test: 0.86 (6/7). Failed `test_cancelled_caller_does_not_break_others`.
  Shared Future awaited without `asyncio.shield`; one cancelled caller cancels it for all, then
  `set_result` raises InvalidStateError and the key stays broken. See `results/repro/`.

## Muse Ember 1.1 (free)
- clean-messy-csv, fix-data-leakage, debug-nan-loss, sqlite-schema-migration: 1.00 each.
- git-bisect-regression, fix-flaky-async-test: not run. The model was moved to paid-only on
  OpenRouter mid-evaluation ("This model is unavailable for free"); those error runs were deleted.

## Excluded models
- perplexity/pplx-decider-v1.3: a "decisions" model, not usable via chat/completions.
