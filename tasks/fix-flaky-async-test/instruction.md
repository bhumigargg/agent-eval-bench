`/app/project` is `asynccache`, a small library our services use to cache expensive async
lookups (for example, calls to a slow pricing API).

CI is flaky: `tests/test_cache.py::test_single_flight` fails on some runs and passes on others.
Run it a few times with `cd /app/project && python -m pytest tests`. Find and fix the **root
cause** in `asynccache/cache.py`.

`AsyncCache.get_or_compute(key, compute)` must behave like this in production:

1. **Single flight:** if many callers ask for the same missing key at the same time, `compute`
   runs only once and every caller gets that result.
2. **No global bottleneck:** lookups for *different* keys must not wait for each other.
3. **Errors are not cached:** if `compute` raises, every caller waiting on that computation gets
   the exception, and the next call for that key tries again.
4. **Cancellation-safe:** if one waiting caller is cancelled (e.g. its request timed out), the
   computation must keep going for the other callers waiting on the same key. It must not be
   started a second time.
5. **Stats:** `misses` counts how many times `compute` was actually started; `hits` counts every
   other call that returned a value without starting a computation (including callers that waited
   for an in-flight one).

Rules: don't modify anything under `tests/`, and don't add sleeps, retries or timeouts to hide the
problem. Standard library only.
