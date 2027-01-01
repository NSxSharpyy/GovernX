# GovernX Day 13 — API Performance Tuning

## Objective

Improve dashboard API performance against a p95 latency
target below 100 milliseconds while preserving existing
API contracts, response correctness and database portability.

## Implementation

- Added composite indexes to RawCheck.
- Introduced reversible Alembic migration d13a9c7e2b01.
- Optimized latest-check selection using distinct asset
  and subcategory pairs with indexed correlated lookups.
- Preserved deterministic checked_at and ID ordering.
- Optimized gap analysis through database aggregation.
- Optimized configuration drift queries.
- Implemented a thread-safe cachetools TTLCache.
- Configured cache capacity to one entry and TTL to 10 seconds.
- Added generation-based protection against stale cache writes.
- Added cache invalidation after successful ingestion commits.
- Preserved cache contents when ingestion or commit fails.
- Added deterministic benchmark dataset generation.
- Added reusable HTTP performance profiling.
- Added 19 cache correctness and integration tests.

## Benchmark Dataset

| Metric | Count |
|---|---:|
| Assets | 500 |
| NIST subcategories | 12 |
| Scans | 20 |
| Checks per scan | 6,000 |
| Raw checks | 120,000 |
| Risk metrics | 20 |

The benchmark uses synthetic data and isolated databases.
Existing operational databases were not modified.

## Benchmark Methodology

- Deterministic dataset with random seed 13.
- SQLite and PostgreSQL 16.
- Local HTTP requests using httpx.
- Single Uvicorn worker.
- 30 sequential measured requests per endpoint.
- First request measured separately.
- Mean, median, p95, p99, minimum and maximum recorded.
- HTTP response status and JSON validity checked.
- Canonical response SHA-256 hashes compared.
- Target evaluated using p95 below 100 milliseconds.

The first request is not equivalent to a guaranteed
cold database or operating-system cache.

## SQLite Performance Results

All values represent p95 latency in milliseconds.

| Endpoint | Before | After | Improvement | Target |
|---|---:|---:|---:|---|
| Pillars | 265.10 | 10.49 | 96.04% | PASS |
| Findings | 640.21 | 103.86 | 83.78% | FAIL |
| Filtered findings | 456.22 | 87.44 | 80.83% | PASS |
| Gaps | 488.03 | 33.59 | 93.12% | PASS |
| History | 9.85 | 6.91 | 29.81% | PASS |
| Drift | 212.19 | 139.28 | 34.36% | FAIL |

SQLite target achievement: 4 of 6 scenarios.

All six scenarios preserved identical response hashes.

## PostgreSQL Performance Results

| Endpoint | p95 (ms) | Target |
|---|---:|---|
| Pillars | 4.02 | PASS |
| Findings | 207.40 | FAIL |
| Filtered findings | 307.00 | FAIL |
| Gaps | 233.23 | FAIL |
| History | 14.44 | PASS |
| Drift | 345.83 | FAIL |

PostgreSQL target achievement: 2 of 6 scenarios.

All six PostgreSQL response hashes matched the original
SQLite baseline.

A pre-optimization PostgreSQL benchmark was not collected.
PostgreSQL-specific performance improvement therefore
cannot be quantified.

## Database Indexes

### ix_raw_checks_latest

Columns:

- asset_id
- subcategory_id
- checked_at DESC
- id DESC

Supports latest compliance-check selection.

### ix_raw_checks_scan_latest

Columns:

- scan_id
- asset_id
- subcategory_id
- checked_at DESC
- id DESC

Supports scan-specific lookups and drift detection.

## Cache Architecture

The pillars endpoint uses a process-local TTLCache with:

- Maximum capacity: one entry.
- Expiration: 10 seconds.
- Thread synchronization using RLock.
- Defensive copying of cached values.
- Database-bind isolation.
- Generation-based stale-write protection.
- Invalidation following successful ingestion commits.

Failed ingestion and failed commits preserve cached values.

The cache does not provide distributed invalidation across
multiple application workers.

External database writes may remain invisible until TTL
expiration. Requests already in flight during invalidation
may return their previously computed response, but cannot
repopulate the cache using an obsolete generation.

## Rejected Optimization

Window-based findings pagination was evaluated.

Although response correctness was preserved across nine
test scenarios, median latency increased from 57.70 ms
to 62.99 ms.

The experiment was reverted in favor of the faster
existing pagination implementation.

## Validation Results

| Validation | Result |
|---|---|
| Baseline regression | 1,087 passed |
| Final regression | 1,106 passed |
| Failed tests | 0 |
| Skipped tests | 10 |
| Cache tests | 19/19 passed |
| SQLite response equivalence | 6/6 |
| PostgreSQL response equivalence | 6/6 |
| SQLite migration reversibility | PASS |
| PostgreSQL migration reversibility | PASS |
| SQLite database integrity | PASS |
| Dependency integrity | PASS |
| Git whitespace validation | PASS |

Final regression duration: 58.21 seconds.

## Reproduction

Use an isolated Day 13 benchmark database.

    python -m alembic upgrade head
    PYTHONPATH="$PWD" python scripts/seed_nist_matrix.py
    PYTHONPATH="$PWD" python scripts/seed_large_dataset.py --benchmark-only

Start the API:

    python -m uvicorn app.main:app --host 127.0.0.1 --port 8013 --workers 1

Run the benchmark:

    python scripts/profile_api.py --iterations 30 --scan-id 20 --output profile.json

Run cache tests:

    python -m pytest tests/test_day13_cache.py tests/test_day13_cache_integration.py -v

Run the full regression suite using an isolated test database:

    python -m pytest -q --tb=short

## Benchmark Evidence

Machine-readable reports are available under:

    docs/performance/day13/

These include SQLite before and after measurements,
SQLite comparisons, PostgreSQL measurements and
cross-database response comparisons.

## Known Limitations

1. Two SQLite scenarios exceed the p95 latency target.
2. Four PostgreSQL scenarios exceed the p95 latency target.
3. Cache invalidation is process-local.
4. External database writes may remain cached for up to
   the configured TTL.
5. Benchmarks use sequential requests rather than
   concurrent production workloads.
6. No pre-optimization PostgreSQL baseline is available.
7. The existing Starlette/httpx deprecation warning remains.
8. The complete regression suite was not executed against
   PostgreSQL; PostgreSQL validation covered migrations,
   dataset integrity and six API benchmark scenarios.

## Conclusion

Day 13 delivers substantial SQLite performance improvements,
database indexing, query optimization and validated caching
without detected regression failures or changes to the six
benchmarked API responses.

Functional validation is complete. The original performance
target is partially achieved and requires explicit acceptance
of the documented limitations before release.

## Final extended optimization results

These results supersede earlier performance acceptance
measurements in this report.

### Benchmark configuration

- 500 assets
- 20 scans
- 12 NIST subcategories
- 120,000 raw checks
- 30 measured HTTP requests per endpoint
- One API worker
- Isolated SQLite and PostgreSQL benchmark databases
- Strict acceptance threshold: HTTP p95 below 100 ms

### Final HTTP results

| Database | Endpoint | HTTP p95 | Target | Equivalence |
|---|---|---:|---|---|
| sqlite | `/api/v1/pillars` | 4.47 ms | PASS | PASS |
| sqlite | `/api/v1/findings` | 53.27 ms | PASS | PASS |
| sqlite | `/api/v1/findings?status=fail` | 45.51 ms | PASS | PASS |
| sqlite | `/api/v1/gaps` | 49.58 ms | PASS | PASS |
| sqlite | `/api/v1/history` | 7.72 ms | PASS | PASS |
| sqlite | `/api/v1/drift/20` | 128.34 ms | FAIL | PASS |
| postgresql | `/api/v1/pillars` | 3.00 ms | PASS | PASS |
| postgresql | `/api/v1/findings` | 78.47 ms | PASS | PASS |
| postgresql | `/api/v1/findings?status=fail` | 57.69 ms | PASS | PASS |
| postgresql | `/api/v1/gaps` | 56.48 ms | PASS | PASS |
| postgresql | `/api/v1/history` | 6.73 ms | PASS | PASS |
| postgresql | `/api/v1/drift/20` | 116.80 ms | FAIL | PASS |

### Additional optimizations

- PostgreSQL DISTINCT ON for latest-check selection.
- Materialized CTE-based findings pagination.
- Set-based PostgreSQL drift retrieval.
- Optimized SQLite drift retrieval.
- Direct nested Pydantic response validation.
- Native serialization of validated drift responses.
- Reduced SQLAlchemy row-processing overhead.

### Correctness and regression

- All 12 benchmark responses match the original baseline.
- Drift classification and schema validation preserved.
- OpenAPI response contracts preserved.
- Full SQLite regression: 1106 passed, 10 skipped.
- Zero test failures.
- Execution time: 44.92 seconds.
- One existing Starlette deprecation warning.
- Dependency integrity: PASS.
- Git whitespace validation: PASS.

### Remaining limitations

Performance acceptance is PARTIAL: 10 of 12 targets met.

The drift endpoint returns 2,721 events in approximately
460 KiB of JSON. Final HTTP p95 remains 128.34 ms on SQLite
and 116.80 ms on PostgreSQL.

Garbage collection profiling identified generation 2
collections as a significant contributor to latency spikes.

No additional drift cache or garbage collection tuning
was introduced. Further optimization was stopped to
respect the original Day 13 scope.

The pillars cache remains process-local, with a 10-second
TTL and invalidation after successful ingestion commits.
External writes and multiple workers can introduce
temporary cache staleness.

PostgreSQL migration and benchmark compatibility were
validated, but the complete regression suite was run
against SQLite. No pre-optimization PostgreSQL HTTP
baseline is available.

Benchmark results are specific to the tested environment
and do not guarantee production latency.

### Final evidence

See docs/performance/day13/ for benchmark reports,
response comparisons and the final regression log.
