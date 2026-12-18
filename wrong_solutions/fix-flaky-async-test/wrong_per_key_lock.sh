#!/bin/bash
# WRONG: per-key locks: concurrent and single-flight, but a cancelled lock holder cancels compute and the next waiter recomputes.
set -euo pipefail
cat > /app/project/asynccache/cache.py <<'PY'
import asyncio
from collections import defaultdict


class AsyncCache:
    def __init__(self):
        self._data = {}
        self._locks = defaultdict(asyncio.Lock)
        self.hits = 0
        self.misses = 0

    async def get_or_compute(self, key, compute):
        async with self._locks[key]:
            if key in self._data:
                self.hits += 1
                return self._data[key]
            self.misses += 1
            value = await compute()
            self._data[key] = value
            return value
PY
