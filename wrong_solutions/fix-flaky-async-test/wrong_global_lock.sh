#!/bin/bash
# WRONG: one asyncio.Lock around everything: fixes single-flight but serialises different keys.
set -euo pipefail
cat > /app/project/asynccache/cache.py <<'PY'
import asyncio


class AsyncCache:
    def __init__(self):
        self._data = {}
        self._lock = asyncio.Lock()
        self.hits = 0
        self.misses = 0

    async def get_or_compute(self, key, compute):
        async with self._lock:
            if key in self._data:
                self.hits += 1
                return self._data[key]
            self.misses += 1
            value = await compute()
            self._data[key] = value
            return value
PY
