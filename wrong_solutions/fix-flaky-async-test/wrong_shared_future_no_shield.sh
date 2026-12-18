#!/bin/bash
# WRONG: first caller computes inline and shares a Future; if that caller is cancelled, every waiter is cancelled too.
set -euo pipefail
cat > /app/project/asynccache/cache.py <<'PY'
import asyncio


class AsyncCache:
    def __init__(self):
        self._data = {}
        self._inflight = {}
        self.hits = 0
        self.misses = 0

    async def get_or_compute(self, key, compute):
        if key in self._data:
            self.hits += 1
            return self._data[key]
        if key in self._inflight:
            self.hits += 1
            return await self._inflight[key]
        self.misses += 1
        fut = asyncio.get_running_loop().create_future()
        self._inflight[key] = fut
        try:
            value = await compute()
        except asyncio.CancelledError:
            fut.cancel()
            raise
        except Exception as exc:
            fut.set_exception(exc)
            raise
        finally:
            self._inflight.pop(key, None)
        self._data[key] = value
        fut.set_result(value)
        return value
PY
