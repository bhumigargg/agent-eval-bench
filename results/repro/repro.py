"""Reproduce the cancellation bug in Nemotron's fix (model_cache.py).

Run: python3 repro.py
"""
import asyncio

from model_cache import AsyncCache


async def main():
    cache, calls = AsyncCache(), 0

    async def slow():
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.1)
        return "v"

    a = asyncio.create_task(cache.get_or_compute("k", slow))
    await asyncio.sleep(0.01)
    b = asyncio.create_task(cache.get_or_compute("k", slow))
    await asyncio.sleep(0.01)
    a.cancel()  # caller A times out
    try:
        print("caller B got:", await b)
    except asyncio.CancelledError:
        print("caller B got: CancelledError  <- cancelling A broke B")

    await asyncio.sleep(0.2)  # let the background computation finish
    for attempt in (1, 2):
        try:
            print(f"later call #{attempt} got:", await cache.get_or_compute("k", slow))
        except asyncio.CancelledError:
            print(f"later call #{attempt} got: CancelledError  <- key is permanently stuck")
    print("compute calls:", calls)


asyncio.run(main())
