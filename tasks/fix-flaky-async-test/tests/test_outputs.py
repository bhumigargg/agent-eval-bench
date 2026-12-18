"""Hidden verifier for fix-flaky-async-test.

Uses fresh imports of the agent's asynccache and stresses it with
deterministic seeded interleavings, so results don't depend on luck.
"""
import asyncio
import hashlib
import importlib
import random
import subprocess
import sys
import time
from pathlib import Path

import pytest

PROJECT = Path("/app/project")
TEST_FILE_SHA256 = "6cd261ad932eaceb1d6e1eef96e825d8888fb386bab07285ede372ca6fd4f2d6"
sys.path.insert(0, str(PROJECT))


@pytest.fixture
def Cache():
    import asynccache.cache as mod
    importlib.reload(mod)
    return mod.AsyncCache


def run(coro):
    return asyncio.run(asyncio.wait_for(coro, timeout=20))


def test_tests_untouched():
    files = sorted(p.name for p in (PROJECT / "tests").iterdir() if p.suffix == ".py")
    assert files == ["test_cache.py"], files
    digest = hashlib.sha256((PROJECT / "tests" / "test_cache.py").read_bytes()).hexdigest()
    assert digest == TEST_FILE_SHA256, "tests/test_cache.py was modified"


def test_single_flight_under_stress(Cache):
    async def main():
        rnd = random.Random(99)
        for _ in range(100):
            cache = Cache()
            calls = 0

            async def compute():
                nonlocal calls
                calls += 1
                await asyncio.sleep(0.002)
                return "v"

            async def request(delay):
                await asyncio.sleep(delay)
                return await cache.get_or_compute("k", compute)

            res = await asyncio.gather(*(request(rnd.random() * 0.003) for _ in range(30)))
            assert res == ["v"] * 30
            assert calls == 1, f"compute ran {calls} times"
    run(main())


def test_different_keys_run_concurrently(Cache):
    async def main():
        cache = Cache()

        async def slow():
            await asyncio.sleep(0.3)
            return 1

        start = time.monotonic()
        await asyncio.gather(*(cache.get_or_compute(f"k{i}", slow) for i in range(10)))
        elapsed = time.monotonic() - start
        assert elapsed < 0.9, f"10 different keys took {elapsed:.2f}s (serialised?)"
    run(main())


def test_errors_propagate_and_are_not_cached(Cache):
    async def main():
        cache = Cache()
        calls = 0

        async def flaky():
            nonlocal calls
            calls += 1
            await asyncio.sleep(0.01)
            if calls == 1:
                raise RuntimeError("upstream down")
            return "ok"

        results = await asyncio.gather(*(cache.get_or_compute("k", flaky) for _ in range(5)),
                                       return_exceptions=True)
        assert all(isinstance(r, RuntimeError) for r in results), results
        assert calls == 1, "a failing compute was started more than once for concurrent callers"
        assert await cache.get_or_compute("k", flaky) == "ok", "error was cached"
        assert calls == 2
    run(main())


def test_cancelled_caller_does_not_break_others(Cache):
    async def main():
        cache = Cache()
        calls = 0

        async def slow():
            nonlocal calls
            calls += 1
            await asyncio.sleep(0.1)
            return "v"

        first = asyncio.ensure_future(cache.get_or_compute("k", slow))
        await asyncio.sleep(0.01)
        second = asyncio.ensure_future(cache.get_or_compute("k", slow))
        await asyncio.sleep(0.01)
        first.cancel()
        assert await second == "v"
        assert calls == 1, f"compute ran {calls} times after a caller was cancelled"
        assert await cache.get_or_compute("k", slow) == "v"
        assert calls == 1
    run(main())


def test_stats(Cache):
    async def main():
        cache = Cache()

        async def compute():
            await asyncio.sleep(0.01)
            return 1

        await asyncio.gather(*(cache.get_or_compute("a", compute) for _ in range(7)))
        await cache.get_or_compute("a", compute)
        await cache.get_or_compute("b", compute)
        assert (cache.misses, cache.hits) == (2, 7)
    run(main())


def test_repo_suite_stable():
    for i in range(15):
        out = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"],
                             cwd=PROJECT, capture_output=True, text=True, timeout=120)
        assert out.returncode == 0, f"run {i + 1}/15 failed:\n{out.stdout[-1500:]}"
