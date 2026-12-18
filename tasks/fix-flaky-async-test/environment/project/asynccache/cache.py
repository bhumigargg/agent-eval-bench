"""A tiny in-memory cache for expensive async lookups (e.g. calls to a pricing API)."""


class AsyncCache:
    def __init__(self):
        self._data = {}
        self.hits = 0     # calls answered without running `compute`
        self.misses = 0   # calls that ran `compute`

    async def get_or_compute(self, key, compute):
        """Return the cached value for `key`, computing it with `await compute()` if needed."""
        if key in self._data:
            self.hits += 1
            return self._data[key]
        self.misses += 1
        value = await compute()
        self._data[key] = value
        return value
