"""Nemotron 3 Ultra's final cache.py for fix-flaky-async-test (copied from its trajectory,
run 2026-12-15__18-24-07). Kept verbatim for the reproduction in repro.py."""
import asyncio

class AsyncCache:
    def __init__(self):
        self._data = {}          # key -> cached value
        self._futures = {}       # key -> asyncio.Future for in-flight computation
        self.hits = 0            # calls answered without running `compute`
        self.misses = 0          # calls that ran `compute`

    async def get_or_compute(self, key, compute):
        """Return the cached value for `key`, computing it with `await compute()` if needed."""
        # Fast path: cached value
        if key in self._data:
            self.hits += 1
            return self._data[key]
        # Check if there's an in-flight computation
        future = self._futures.get(key)
        if future is not None:
            self.hits += 1
            return await future
        # No cached value, no in-flight computation -> we are the first
        future = asyncio.get_event_loop().create_future()
        # Use setdefault to avoid race condition where another task creates a future simultaneously
        existing_future = self._futures.setdefault(key, future)
        if existing_future is not future:
            # Another task beat us; wait for their future
            self.hits += 1
            return await existing_future
        # We are the first; start the computation
        self.misses += 1
        async def compute_and_set():
            try:
                value = await compute()
            except Exception as e:
                # On error: do not cache, remove future so next call retries
                future.set_exception(e)
                self._futures.pop(key, None)
            else:
                # On success: cache value, remove future
                future.set_result(value)
                self._data[key] = value
                self._futures.pop(key, None)
        asyncio.create_task(compute_and_set())
        return await future
