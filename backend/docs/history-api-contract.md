# GovernX Day 9 - Historical Snapshots API

## Overview

The historical snapshots API exposes chronological compliance
scans and their stored maturity and financial risk metrics.

Unlike the Day 5 dashboard endpoints, it preserves every scan
instead of returning only the latest compliance state.

## Endpoint

GET /api/v1/history

This endpoint is read-only.

## Query Parameters

| Parameter | Type | Default | Description |
|---|---|---|---|
| since | datetime | None | Inclusive starting timestamp |
| until | datetime | None | Inclusive ending timestamp |
| limit | integer | 100 | Maximum results, between 1 and 1000 |
| offset | integer | 0 | Number of matching records to skip |

All parameters are optional.

Timezone-aware timestamps are normalized to UTC.
Timezone-naive timestamps are interpreted as UTC.
Date-only values represent midnight UTC.
Reversed date ranges return HTTP 422.

## Response Contract

HTTP 200 OK

    {
      "total": 1,
      "limit": 100,
      "offset": 0,
      "results": [
        {
          "scan_id": 1,
          "source": "aws_scanner",
          "received_at": "2026-01-01T10:00:00Z",
          "raw_check_count": 15,
          "maturity_tier": 2.4,
          "annualized_loss_expectancy": null,
          "value_at_risk": null
        }
      ]
    }

The example values are illustrative.

## Response Fields

| Field | Description |
|---|---|
| total | Matching scans before pagination |
| limit | Maximum requested records |
| offset | Number of matching records skipped |
| results | Chronological historical snapshots |
| scan_id | Unique scan identifier |
| source | Reporting scanner |
| received_at | Explicit UTC timestamp |
| raw_check_count | Number of compliance checks |
| maturity_tier | Stored maturity score between 0 and 4, or null |
| annualized_loss_expectancy | Stored ALE, or null |
| value_at_risk | Stored VaR, or null |

## Ordering

Records are ordered by:

1. ScanHistory.received_at ASC
2. ScanHistory.id ASC

The scan identifier resolves identical timestamp ordering.

## Database Behaviour

The endpoint uses ScanHistory and RiskMetric.

A LEFT OUTER JOIN preserves scans without associated metrics.

Two database queries retrieve the matching record count
and the requested page with its associated metrics.

No database migrations are required.

Historical records are not recalculated or modified.

## Example Requests

    curl http://127.0.0.1:8000/api/v1/history

    curl "http://127.0.0.1:8000/api/v1/history?limit=20"

    curl "http://127.0.0.1:8000/api/v1/history?limit=20&offset=20"

    curl "http://127.0.0.1:8000/api/v1/history?since=2026-01-01"

    curl "http://127.0.0.1:8000/api/v1/history?since=2026-01-01T00:00:00Z&until=2026-02-01T00:00:00Z"

## Frontend Integration

Historical maturity chart:

- X-axis: received_at
- Y-axis: maturity_tier
- Unique record key: scan_id

Null maturity values represent missing data, not zero.

Additional pages must be retrieved when necessary.

Pagination metadata extends the original roadmap contract.

## Error Handling

| Status | Meaning |
|---|---|
| 200 | Successful retrieval |
| 422 | Invalid date or pagination parameters |
| 500 | Internal retrieval failure |

Internal database error details are not exposed.

## Day 8 Integration

The API exposes previously persisted maturity scores.

The temporary Day 8 mock maturity scorer remains unchanged.

Financial risk metrics remain nullable. Day 12 populates
them when drift-triggered risk simulation is executed.

## Day 10 Integration

Historical identifiers and timestamps support future
configuration drift detection.

Drift detection must compare individual compliance checks
from comparable scans, not aggregate maturity alone.

The default oldest-first page may not contain the latest scans.

## Automated Testing

33 Day 9 integration tests passed.

Coverage includes historical preservation, chronological
ordering, pagination, date filtering, timezone normalization,
legacy records, financial metrics, validation and read-only
database behaviour.

Tests use an isolated in-memory SQLite database.

## Known Limitations

- Dedicated production-scale PostgreSQL history testing remains pending.
- Production-scale performance has not been benchmarked.
- Offset pagination may shift during concurrent ingestion.
- Read-only retrieval does not enforce database immutability.
- Maturity scoring still uses the temporary mock scorer.
- Historical financial metrics may be unavailable.
- Existing HTTPX dependency deprecation remains unresolved.


## Day 12 Financial Risk Integration

Day 12 persists synthetic financial risk metrics in the
existing RiskMetric record associated with each scan.

The history response contract remains unchanged.

| Field | Day 12 interpretation |
|---|---|
| annualized_loss_expectancy | Stored synthetic ALE in USD, or null |
| value_at_risk | Stored synthetic VaR in USD, or null |

Financial metrics are calculated only when ingestion
detects a newly_failed configuration drift event.

Scans without recalculation retain null financial values.

Null values represent unavailable financial metrics,
not zero financial risk.

Historical records are not recalculated, overwritten
or populated with values copied from previous scans.

The history response does not include the ingestion
risk_recalculated flag.

Previously stored estimates may become stale because
improvements do not independently trigger simulation.

### Day 12 verification

Six dedicated historical financial integration tests
verify persistence, null handling, historical preservation,
pagination, repeated recalculation and numeric zero values.

The Day 12 orchestration suite passed on SQLite and
under the dedicated PostgreSQL verification harness.

Live PostgreSQL API testing also verified historical
financial metric consistency.

These checks do not establish production-scale
history retrieval performance or concurrency guarantees.

See [Risk Simulation Contract](risk-simulation-contract.md)
for the complete financial simulation contract.
