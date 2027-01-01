"""Day 13 TTL cache correctness and concurrency tests."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event

from app.services.pillars_cache import PillarsCache


class ManualClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def test_initial_cache_miss():
    cache = PillarsCache()

    value, generation = cache.lookup("db")

    assert value is None
    assert generation == 0


def test_cache_hit():
    cache = PillarsCache()

    _, generation = cache.lookup("db")

    assert cache.store("db", [1, 2], generation)
    assert cache.lookup("db")[0] == [1, 2]


def test_empty_response_is_cached():
    cache = PillarsCache()

    _, generation = cache.lookup("db")

    assert cache.store("db", [], generation)
    assert cache.lookup("db")[0] == []


def test_real_ttl_expiration():
    clock = ManualClock()
    cache = PillarsCache(ttl=10, timer=clock)

    _, generation = cache.lookup("db")
    cache.store("db", [1], generation)

    clock.advance(9.99)
    assert cache.lookup("db")[0] == [1]

    clock.advance(0.02)
    assert cache.lookup("db")[0] is None


def test_maximum_capacity_one():
    cache = PillarsCache()

    _, generation = cache.lookup("db1")
    cache.store("db1", [1], generation)

    _, generation = cache.lookup("db2")
    cache.store("db2", [2], generation)

    assert cache.lookup("db1")[0] is None
    assert cache.lookup("db2")[0] == [2]


def test_database_key_isolation():
    cache = PillarsCache()

    _, generation = cache.lookup("db1")
    cache.store("db1", [1], generation)

    assert cache.lookup("db2")[0] is None


def test_invalidation():
    cache = PillarsCache()

    _, generation = cache.lookup("db")
    cache.store("db", [1], generation)

    cache.invalidate()

    assert cache.lookup("db")[0] is None


def test_stale_generation_rejected():
    cache = PillarsCache()

    _, generation = cache.lookup("db")

    cache.invalidate()

    assert not cache.store("db", [1], generation)
    assert cache.lookup("db")[0] is None


def test_new_generation_accepted():
    cache = PillarsCache()

    cache.invalidate()

    _, generation = cache.lookup("db")

    assert cache.store("db", [2], generation)
    assert cache.lookup("db")[0] == [2]


def test_input_mutation_isolation():
    cache = PillarsCache()
    payload = [{"pass": 10}]

    _, generation = cache.lookup("db")
    cache.store("db", payload, generation)

    payload[0]["pass"] = 99

    assert cache.lookup("db")[0] == [{"pass": 10}]


def test_output_mutation_isolation():
    cache = PillarsCache()

    _, generation = cache.lookup("db")
    cache.store("db", [{"pass": 10}], generation)

    payload, _ = cache.lookup("db")
    payload[0]["pass"] = 99

    assert cache.lookup("db")[0] == [{"pass": 10}]


def test_concurrent_invalidation_blocks_stale_loader():
    cache = PillarsCache()

    started = Event()
    release = Event()

    def stale_loader():
        _, generation = cache.lookup("db")
        started.set()

        assert release.wait(timeout=5)

        return cache.store("db", ["stale"], generation)

    with ThreadPoolExecutor(max_workers=2) as executor:
        future = executor.submit(stale_loader)

        try:
            assert started.wait(timeout=5)

            cache.invalidate()

            _, generation = cache.lookup("db")

            assert cache.store(
                "db", ["fresh"], generation
            )

        finally:
            release.set()

        assert future.result(timeout=5) is False

    assert cache.lookup("db")[0] == ["fresh"]


def test_concurrent_cache_access():
    cache = PillarsCache()

    def worker(number):
        for _ in range(100):
            _, generation = cache.lookup("db")
            cache.store("db", [number], generation)

            if number % 3 == 0:
                cache.invalidate()

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(worker, range(8)))

    _, generation = cache.lookup("db")

    assert cache.store("db", ["final"], generation)
    assert cache.lookup("db")[0] == ["final"]
