import asyncio
import random

from asynccache import AsyncCache


def test_basic_caching():
    async def main():
        cache = AsyncCache()
        calls = 0

        async def compute():
            nonlocal calls
            calls += 1
            return 42

        assert await cache.get_or_compute("a", compute) == 42
        assert await cache.get_or_compute("a", compute) == 42
        assert calls == 1
        assert (cache.hits, cache.misses) == (1, 1)

    asyncio.run(main())


def test_single_flight():
    """Many concurrent requests for the same key must trigger only one upstream call."""
    async def main():
        cache = AsyncCache()
        calls = 0

        async def compute():
            nonlocal calls
            calls += 1
            await asyncio.sleep(0.005)
            return "price"

        async def request():
            await asyncio.sleep(random.random() * 0.05)  # requests arrive at different times
            return await cache.get_or_compute("sku-1", compute)

        results = await asyncio.gather(*(request() for _ in range(10)))
        assert results == ["price"] * 10
        assert calls == 1

    asyncio.run(main())
