#!/bin/bash
# Reference solution for fix-flaky-async-test.
# Root cause: check-then-await race. Between `if key in self._data` and storing the
# value, the coroutine awaits `compute()`, so other callers see a miss and compute too.
# Fix: keep one in-flight Task per key and let every caller await it. The Task runs
# independently of any caller; asyncio.shield stops a cancelled caller from
# cancelling the shared computation.
set -euo pipefail
cat > /app/project/asynccache/cache.py <<'PY'
"""A tiny in-memory cache for expensive async lookups (e.g. calls to a pricing API)."""
import asyncio


class AsyncCache:
    def __init__(self):
        self._data = {}
        self._inflight = {}  # key -> asyncio.Task computing that key
        self.hits = 0     # calls answered without running `compute`
        self.misses = 0   # calls that ran `compute`

    async def get_or_compute(self, key, compute):
        """Return the cached value for `key`, computing it with `await compute()` if needed."""
        if key in self._data:
            self.hits += 1
            return self._data[key]
        task = self._inflight.get(key)
        if task is None:
            self.misses += 1
            task = asyncio.ensure_future(self._compute(key, compute))
            self._inflight[key] = task
        else:
            self.hits += 1
        # shield: cancelling this caller must not cancel the shared computation
        return await asyncio.shield(task)

    async def _compute(self, key, compute):
        try:
            value = await compute()
            self._data[key] = value  # only successful results are cached
            return value
        finally:
            self._inflight.pop(key, None)
PY
cd /app/project && for i in 1 2 3 4 5; do python -m pytest -q -p no:cacheprovider tests; done
