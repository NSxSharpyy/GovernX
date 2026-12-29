# GovernX - Configuration Drift API Contract

## 1. Purpose

The Configuration Drift API identifies compliance status
changes between a requested scan and its immediately
preceding scan.

It enables frontend dashboards to highlight newly failed
controls, improved controls, and other status changes.

## 2. Implementation

Service:

    app/services/drift_detector.py

API endpoint:

    app/api/drift.py

Response schemas:

    app/models/schemas.py

Automated tests:

    tests/test_day10_drift.py

## 3. Endpoint

    GET /api/v1/drift/{scan_id}

The endpoint is read-only and does not modify database
records.

## 4. Path Parameter

| Parameter | Type | Constraints |
|-----------|------|-------------|
| scan_id | Integer | 1 to 2147483647 |

## 5. Previous Scan Selection

The previous scan is selected globally from ScanHistory.

Scans are ordered by:

1. received_at
2. id

The scan ID provides deterministic ordering when multiple
scans have identical timestamps.

The previous scan must occur before the requested scan
according to this ordering.

The first scan returns an empty drift result.

## 6. Comparison Rules

Checks are matched using:

    (asset_id, subcategory_id)

Only matching asset and NIST subcategory pairs present
in both scans are compared.

New pairs and removed pairs are not classified as drift.

If multiple checks exist for the same pair within a scan,
the latest check is selected using:

1. checked_at descending
2. id descending

Unchanged statuses do not generate drift events.

## 7. Drift Classification

| Previous Status | Current Status | Drift Type |
|-----------------|----------------|------------|
| pass | fail | newly_failed |
| fail | pass | improved |
| Different status | Different status | changed |
| Same status | Same status | No event |

The changed classification applies to differing statuses
that do not qualify as newly_failed or improved.

Supported compliance statuses:

- pass
- fail
- not_applicable
- error

## 8. Successful Response

HTTP 200 OK

Example:

    {
        "scan_id": 2,
        "total_changes": 1,
        "newly_failed_count": 1,
        "events": [
            {
                "asset_id": 1,
                "asset_name": "Example Server",
                "nist_code": "PR.AA-01",
                "nist_function": "Protect",
                "previous_status": "pass",
                "current_status": "fail",
                "drift_type": "newly_failed"
            }
        ]
    }

## 9. Response Fields

| Field | Type | Description |
|-------|------|-------------|
| scan_id | Integer | Requested scan identifier |
| total_changes | Integer | Total number of drift events |
| newly_failed_count | Integer | Number of newly failed controls |
| events | Array | Detected configuration drift events |

Each event contains:

| Field | Type |
|-------|------|
| asset_id | Integer |
| asset_name | String |
| nist_code | String |
| nist_function | String |
| previous_status | String enum |
| current_status | String enum |
| drift_type | String enum |

The response counters must match the event collection.

Duplicate asset and NIST control pairs are rejected by
response validation.

## 10. Empty Drift Response

The first scan, unchanged scans, or scans without
comparable asset-control pairs return HTTP 200.

Example:

    {
        "scan_id": 1,
        "total_changes": 0,
        "newly_failed_count": 0,
        "events": []
    }

## 11. Error Responses

| HTTP Status | Description |
|-------------|-------------|
| 404 | Requested scan does not exist |
| 405 | Unsupported HTTP method |
| 422 | Invalid scan identifier |
| 500 | Internal processing or database failure |

Example HTTP 404:

    {
        "detail": "Requested scan does not exist."
    }

Example HTTP 500:

    {
        "detail": "Unable to retrieve configuration drift."
    }

HTTP 422 responses use sanitized validation errors.

The permitted path validation location is:

    ["path", "scan_id"]

Raw input values, internal exception messages, and
validation context are excluded.

## 12. Frontend Integration

Example request:

    curl http://127.0.0.1:8000/api/v1/drift/2

Suggested frontend display:

- newly_failed: critical compliance regression
- improved: recovered compliance control
- changed: other compliance status transition

The frontend should handle empty event collections as
valid successful responses.

The total_changes field represents all drift events.

The newly_failed_count field represents only pass-to-fail
transitions.

## 13. Database Behaviour

The implementation uses SQLAlchemy ORM expressions,
window functions, and relational joins.

The endpoint performs read-only database operations.

No database migration or additional dependency is
required for Day 10.

Query-count testing observed three SQL SELECT statements
for comparable scans containing 1, 10, and 100 assets.

## 14. Security Controls

- Positive bounded scan identifier validation.
- Parameterized SQLAlchemy query expressions.
- Sanitized HTTP validation errors.
- Generic internal error responses.
- Strict response schema validation.
- No raw check details exposed in drift events.
- Read-only endpoint behaviour.
- Deterministic duplicate check handling.

## 15. Known Limitations

- Previous scan selection is global, not source-specific.
- Interleaved scanner sources can prevent comparisons
  against the previous scan from the same source.
- Added and removed asset-control pairs are not classified.
- Historical events use current asset and NIST metadata.
- Authentication and authorization are outside the
  current implementation scope.
- Drift events are calculated on demand rather than
  persisted as immutable historical records.
- Production-scale concurrency has not been validated.

## 16. Compatibility

The implementation preserves the existing ingestion,
pillars, findings, history, and health endpoints.

The existing Day 8 maturity scoring contract remains
unchanged.

The Day 7 PostgreSQL ingestion test has been updated
to validate the current maturity scoring contract.

