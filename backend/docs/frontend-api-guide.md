# GovernX Frontend API Integration Guide

## 1. Purpose

This guide helps frontend developers integrate the GovernX
React dashboard with the backend API.

The mock server provides realistic synthetic compliance data
without requiring access to AWS infrastructure or external scanners.

## 2. Prerequisites

- Python 3.11 or a compatible project-supported version
- Configured backend virtual environment (.venv)
- Installed backend dependencies
- Bash and flock
- Available local port 8000

## 3. Start the mock API server

From the backend directory, execute:

    ./scripts/start_mock_server.sh

The launcher automatically:

1. Configures an isolated staging database.
2. Resets the staging database.
3. Applies Alembic migrations.
4. Seeds the NIST CSF 2.0 matrix.
5. Loads 15 synthetic compliance checks.
6. Starts the FastAPI server.

The original governx.db development database is not reset.

To stop the server, press Ctrl+C.

## 4. API URLs

Base URL:

    http://127.0.0.1:8000

| Endpoint | Method | Purpose |
|---|---|---|
| /health | GET | Backend health |
| /docs | GET | Interactive Swagger documentation |
| /openapi.json | GET | OpenAPI specification |
| /api/v1/pillars | GET | NIST function summaries |
| /api/v1/findings | GET | Filterable compliance findings |
| /api/v1/ingest | POST | Scanner result ingestion |
| /api/v1/history | GET | Historical maturity and financial metrics |
| /api/v1/drift/{scan_id} | GET | Configuration drift events |
| /api/v1/gaps | GET | NIST maturity gap analysis |

All dashboard API responses use JSON.

## 5. Synthetic dataset

The staging dataset contains:

- 15 compliance checks
- 6 unique assets
- 5 asset types
- All 6 NIST CSF 2.0 functions
- 8 passing checks
- 5 failing checks
- 1 scanner error
- 1 not-applicable check

All asset identifiers and evidence are synthetic.

### Expected compliance distribution

| Function | Pass | Fail | Error | N/A | Total |
|---|---:|---:|---:|---:|---:|
| Govern | 1 | 0 | 0 | 0 | 1 |
| Identify | 1 | 0 | 1 | 0 | 2 |
| Protect | 3 | 4 | 0 | 0 | 7 |
| Detect | 2 | 0 | 0 | 0 | 2 |
| Respond | 1 | 0 | 0 | 1 | 2 |
| Recover | 0 | 1 | 0 | 0 | 1 |
| Total | 8 | 5 | 1 | 1 | 15 |

## 6. Health endpoint

    GET /health

Example response:

```json
{
  "status": "ok",
  "app_name": "GovernX Backend API",
  "version": "0.1.0"
}
```

Use this endpoint to determine whether the backend is reachable.

## 7. Pillars endpoint

    GET /api/v1/pillars

Returns compliance summaries grouped by NIST function.

### Response fields

| Field | Type | Description |
|---|---|---|
| function | string | NIST function name |
| pass_count | integer | Passing checks |
| fail_count | integer | Failing checks |
| not_applicable_count | integer | Not-applicable checks |
| error_count | integer | Scanner errors |
| total | integer | Total current checks |
| pass_rate | number | Backend-calculated pass percentage |

### Example response entry

```json
{
  "function": "Govern",
  "pass_count": 1,
  "fail_count": 0,
  "not_applicable_count": 0,
  "error_count": 0,
  "total": 1,
  "pass_rate": 100.0
}
```

The endpoint returns an array of pillar summary objects.

Use the returned pass_rate directly rather than recalculating it
in the frontend.

### Suggested dashboard components

- Six NIST function summary cards
- Compliance distribution charts
- Pass-rate indicators
- Failed-check counters
- Scanner error indicators

Suggested pass-rate colors:

- Green: greater than or equal to 80%
- Yellow: 50% to below 80%
- Red: below 50%

These colors are presentation suggestions, not official
NIST compliance classifications.

## 8. Findings endpoint

    GET /api/v1/findings

Returns paginated current compliance findings.

### Supported query parameters

| Parameter | Type | Default |
|---|---|---|
| status | string | None |
| function | string | None |
| asset_external_id | string | None |
| limit | integer | 50 |
| offset | integer | 0 |

The limit must be between 1 and 500.
The offset must be zero or greater.

### Supported statuses

- pass
- fail
- error
- not_applicable

### Supported NIST functions

- Govern
- Identify
- Protect
- Detect
- Respond
- Recover

### Example requests

All findings:

    GET /api/v1/findings

Failed findings:

    GET /api/v1/findings?status=fail

Protect findings:

    GET /api/v1/findings?function=Protect

Combined filters:

    GET /api/v1/findings?status=fail&function=Protect

Asset-specific findings:

    GET /api/v1/findings?asset_external_id=i-mock-web-001

Pagination:

    GET /api/v1/findings?limit=5&offset=0

    GET /api/v1/findings?limit=5&offset=5

### Response structure

The response contains:

- total: total findings matching the filters
- limit: requested page size
- offset: number of matching findings skipped
- results: array of finding objects

### Finding object fields

| Field | Type |
|---|---|
| id | integer |
| asset_name | string |
| asset_external_id | string |
| asset_type | string |
| nist_code | string |
| nist_function | string |
| status | string |
| details | string or null |
| checked_at | datetime string |

Database-generated identifiers and timestamps may change
between mock server runs.

## 9. React integration examples

### Fetch pillar summaries

```javascript
const API_BASE = "http://127.0.0.1:8000";

export async function fetchPillars() {
  const response = await fetch(
    `${API_BASE}/api/v1/pillars`
  );

  if (!response.ok) {
    throw new Error(
      `Pillars request failed: ${response.status}`
    );
  }

  return response.json();
}
```

### Fetch filtered findings

```javascript
export async function fetchFindings({
  status,
  functionName,
  assetExternalId,
  limit = 50,
  offset = 0
} = {}) {
  const params = new URLSearchParams();

  params.set("limit", String(limit));
  params.set("offset", String(offset));

  if (status) {
    params.set("status", status);
  }

  if (functionName) {
    params.set("function", functionName);
  }

  if (assetExternalId) {
    params.set("asset_external_id", assetExternalId);
  }

  const response = await fetch(
    `${API_BASE}/api/v1/findings?${params.toString()}`
  );

  if (!response.ok) {
    throw new Error(
      `Findings request failed: ${response.status}`
    );
  }

  return response.json();
}
```

## 10. CORS configuration

The mock launcher explicitly allows:

- http://localhost:3000
- http://localhost:5173
- http://127.0.0.1:3000
- http://127.0.0.1:5173

These origins support common React and Vite development setups.

Wildcard origins are not permitted.

If a different frontend origin is required, coordinate with
the backend developer.

## 11. Frontend error handling

The dashboard should handle:

- Loading states
- Empty result sets
- Backend connection failures
- Invalid filter parameters
- HTTP validation errors
- Unexpected server errors

An empty findings result is not necessarily an error.

Use the total field to calculate pagination.
Reset offset to zero whenever filters change.

Render finding details as plain text, not raw HTML.

## 12. Current limitations

- Authentication is not implemented yet.
- The mock API is intended for local development only.
- The server binds to 127.0.0.1.
- Staging data resets whenever the launcher is restarted.
- The dataset does not represent a real infrastructure audit.
- Database-generated identifiers should not be hardcoded.
- The mock API must not be exposed publicly.
- Remote frontend access requires separate network configuration.

## 13. Troubleshooting

### Backend connection refused

Ensure the mock server is running on port 8000.

### Port already in use

Stop the existing service using port 8000 before launching.

### CORS error

Confirm that the browser origin exactly matches an allowed origin.

### Empty dashboard

Check the health endpoint and inspect the API response
using Swagger documentation.

### Invalid filters

Check the supported status and function values.

## 14. Frontend development checklist

- [ ] Start the mock API server.
- [ ] Confirm the health endpoint responds.
- [ ] Open Swagger documentation.
- [ ] Fetch all six pillar summaries.
- [ ] Render compliance summary cards.
- [ ] Render the findings table.
- [ ] Implement status and function filters.
- [ ] Implement pagination.
- [ ] Handle loading and error states.
- [ ] Confirm frontend requests work without CORS errors.

## 15. Ownership

Backend and API Integration: Member 3

Frontend Dashboard Integration: Member 5

Project: GovernX - NIST CSF 2.0 Compliance and Risk Engine


## 16. Day 12 Financial Risk Integration

### Ingestion response fields

| Field | Type | Description |
|---|---|---|
| scan_id | integer | Persisted scan identifier |
| raw_check_count | integer | Number of accepted checks |
| status | string | Successful ingestion status |
| maturity_tier | number or null | Maturity score between 0 and 4 |
| risk_recalculated | boolean | Whether financial risk was recalculated |
| annualized_loss_expectancy | number or null | Synthetic ALE in USD |
| value_at_risk | number or null | Synthetic VaR in USD |

### Response without recalculation

```json
{
  "scan_id": 1,
  "raw_check_count": 1,
  "status": "ingested",
  "maturity_tier": 4.0,
  "risk_recalculated": false,
  "annualized_loss_expectancy": null,
  "value_at_risk": null
}
```

### Response with recalculation

```json
{
  "scan_id": 2,
  "raw_check_count": 1,
  "status": "ingested",
  "maturity_tier": 0.0,
  "risk_recalculated": true,
  "annualized_loss_expectancy": 116633.06,
  "value_at_risk": 174562.47
}
```


The examples are illustrative development responses.

### Financial metric presentation

- Label ALE as Annualized Loss Expectancy.
- Label VaR as Value at Risk.
- Display monetary values in USD.
- Label all mock financial estimates as synthetic.
- Display null values as Not recalculated or Unavailable.
- Never convert null financial metrics into zero.
- Preserve valid numeric zero values.
- Display the scan timestamp associated with each estimate.
- Do not present historical estimates as current live risk.

### JavaScript formatting example

```javascript
export function formatRiskMetric(value) {
  if (value === null || value === undefined) {
    return "Not recalculated";
  }

  if (
    typeof value !== "number" ||
    !Number.isFinite(value) ||
    value < 0
  ) {
    return "Unavailable";
  }

  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD"
  }).format(value);
}
```


### Historical risk retrieval

    GET /api/v1/history?limit=100&offset=0

```javascript
export async function fetchHistory({
  limit = 100,
  offset = 0
} = {}) {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset)
  });

  const response = await fetch(
    `${API_BASE}/api/v1/history?${params.toString()}`
  );

  if (!response.ok) {
    throw new Error(
      `History request failed: ${response.status}`
    );
  }

  return response.json();
}
```


The history endpoint returns chronological snapshots
with total, limit, offset and results fields.

Historical records do not contain risk_recalculated.
Use the stored financial values and their nullability
when presenting historical metrics.

Retrieve additional pages when necessary. The first
page does not necessarily contain the latest scan.

### Suggested dashboard components

- Synthetic ALE summary card.
- Synthetic VaR summary card.
- Risk calculation timestamp.
- Historical financial risk chart.
- Recalculation status indicator.
- Stale estimate warning.

Financial charts should preserve missing values as gaps
rather than replacing them with zero.

### Trigger limitations

Risk recalculation occurs only when the Day 10 drift
detector identifies a newly_failed event.

Improved controls do not independently trigger a new
simulation. Consequently, a previous financial estimate
may become stale.

The initial staging scan may contain failing checks
without producing financial risk metrics.

The mock server does not represent a production
financial risk assessment system.

See [Risk Simulation Contract](risk-simulation-contract.md)
and [History API Contract](history-api-contract.md).
