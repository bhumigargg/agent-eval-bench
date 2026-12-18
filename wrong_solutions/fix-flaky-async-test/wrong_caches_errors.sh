#!/bin/bash
# WRONG: caches the Task itself forever, so a failed computation is cached and re-raised on every later call.
set -euo pipefail
cat > /app/project/asynccache/cache.py <<'PY'
import asyncio


class AsyncCache:
    def __init__(self):
        self._tasks = {}
        self.hits = 0
        self.misses = 0

    async def get_or_compute(self, key, compute):
        task = self._tasks.get(key)
        if task is None:
            self.misses += 1
            task = asyncio.ensure_future(compute())
            self._tasks[key] = task
        else:
            self.hits += 1
        return await asyncio.shield(task)
PY
