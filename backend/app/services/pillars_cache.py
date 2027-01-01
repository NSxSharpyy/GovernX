"""Thread-safe, process-local TTL cache for pillar summaries."""

from copy import deepcopy
from threading import RLock
from time import monotonic

from cachetools import TTLCache


class PillarsCache:
    """Cache one response while preventing stale repopulation."""

    def __init__(self, ttl=10, timer=monotonic):
        self._cache = TTLCache(
            maxsize=1,
            ttl=ttl,
            timer=timer,
        )
        self._lock = RLock()
        self._generation = 0

    def lookup(self, key):
        """Return cached data and the current generation."""

        with self._lock:
            value = self._cache.get(key)

            return deepcopy(value), self._generation

    def store(self, key, value, generation):
        """Store only if no invalidation occurred during loading."""

        with self._lock:
            if generation != self._generation:
                return False

            self._cache[key] = deepcopy(value)

            return True

    def invalidate(self):
        """Discard cached data and invalidate in-flight loaders."""

        with self._lock:
            self._generation += 1
            self._cache.clear()


pillars_cache = PillarsCache()
