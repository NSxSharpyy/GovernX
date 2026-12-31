
# GovernX Scanner Ingestion API Contract

## 1. Purpose

The GovernX ingestion API receives raw compliance check
results from infrastructure and identity scanners.

The backend validates incoming data, resolves asset
identities, associates checks with seeded NIST CSF 2.0
subcategories, and stores each scan atomically.

Day 8 introduced maturity scoring. Day 12 extends ingestion
with drift-triggered synthetic financial risk simulation.
Both operations execute within the ingestion transaction.

## 2. Ownership and Contract Status

- Data provider: Member 1 - Scanner Development
- Data consumer: Member 3 - Backend and API Integration
- Downstream consumer: Member 2 - NIST Compliance Scoring
- Contract version: 1.0 (proposed hardened contract)
- Provider confirmation: Pending
- Development database: SQLite
- Implementation framework: FastAPI and SQLAlchemy

The contract remains provisional until the scanner
development team confirms compatibility.

## 3. Endpoint

    POST /api/v1/ingest

The route uses the configured API_PREFIX setting.

The default API prefix is /api/v1.

Request content type:

    application/json

Successful response status:

    HTTP 201 Created

## 4. Request Structure

The request must contain a source identifier and a
non-empty array of compliance checks.

Example:

```json
{
  "source": "aws_scanner",
  "checks": [
    {
      "asset_external_id": "i-mock-001",
      "asset_name": "Development EC2 Instance",
      "asset_type": "aws_ec2",
      "source_system": "aws",
      "nist_code": "ID.AM-01",
      "status": "pass",
      "details": "Instance recorded in asset inventory."
    }
  ]
}
```

The example contains synthetic development data.

## 5. Request Fields

### 5.1 Top-Level Fields

| Field | Type | Required | Constraints |
|---|---|---|---|
| source | string | Yes | 1-100 characters |
| checks | array | Yes | 1-500 check objects |

### 5.2 Individual Check Fields

| Field | Type | Required | Constraints |
|---|---|---|---|
| asset_external_id | string | Yes | 1-255 characters |
| asset_name | string | Yes | 1-255 characters |
| asset_type | string | Yes | Supported asset type |
| source_system | string | Yes | 1-100 characters |
| nist_code | string | Yes | Valid code structure, maximum 20 characters |
| status | string | Yes | Supported check status |
| details | string or null | No | Maximum 4096 characters |

An omitted details field is stored as null.

Additional fields are not permitted at either level.

Database-generated identifiers and timestamps must not
be supplied by the scanner.

## 6. Supported Asset Types

The ingestion API reuses the existing AssetType enum.

Supported values:

- aws_ec2
- aws_iam_user
- aws_s3_bucket
- ad_user
- ad_policy
- endpoint
- other

Values are case-sensitive.

Unsupported values must be rejected.

## 7. Supported Check Statuses

The ingestion API reuses the existing CheckStatus enum.

Supported values:

| Status | Meaning |
|---|---|
| pass | The individual check passed |
| fail | The individual check failed |
| not_applicable | The check does not apply |
| error | The scanner could not evaluate the check |

Values are case-sensitive.

A failed compliance check is valid ingestion data.

The fail status must not be confused with an ingestion
transaction failure.

## 8. Text and Input Validation

The API must reject:

1. Missing required fields.
2. Null values in required fields.
3. Unexpected fields.
4. Incorrect field types.
5. Empty required strings.
6. Whitespace-only required strings.
7. Leading or trailing whitespace in required strings.
8. Strings exceeding permitted character lengths.
9. Unsupported asset types.
10. Unsupported check statuses.
11. Empty check arrays.
12. Arrays containing more than 500 checks.
13. Invalid NIST subcategory code structures.
14. Embedded null characters.
15. Unpaired Unicode surrogate characters.
16. Control characters in required identifier and name fields.

Required text fields must support strict UTF-8 encoding.

Valid international Unicode text is supported.

Optional details may contain ordinary multiline text,
including newline and tab characters.

Details must not contain embedded null characters,
unpaired Unicode surrogates, or other unsupported
control characters.

Text lengths are measured in Unicode characters.

Numeric and boolean values must not be silently
converted into strings.

The API must preserve valid field values without
silently changing identifier case or trimming whitespace.

## 9. NIST Subcategory Validation

NIST codes must follow the structural pattern:

    ^(GV|ID|PR|DE|RS|RC)\.[A-Z]{2}-[0-9]{2}$

The code must also exist in the nist_subcategories table.

Structural validation alone does not prove that a
subcategory exists in the official NIST catalog.

The currently seeded database contains a temporary
12-subcategory development matrix.

Example supported development codes:

- ID.AM-01
- PR.AA-01
- PR.AA-05

The ingestion endpoint must not create missing NIST
reference records automatically.

Unknown but structurally valid codes must cause
HTTP 400 and prevent ingestion of the complete scan.

Structurally invalid codes must cause HTTP 422.

The final reference matrix remains the responsibility
of the NIST compliance scoring team.

## 10. Asset Identity

Assets are matched using the composite identity:

    (source_system, external_id)

The request field asset_external_id maps to the
database field external_id.

The source_system value represents the asset identity
namespace supplied by the scanner.

The top-level source identifies the reporting scanner.

These fields serve different purposes.

Scanner providers must ensure that external identifiers
are unique within their declared source_system namespace.

Where required, identifiers must include sufficient
account, region, tenant, or directory information to
avoid collisions.

### 10.1 New Assets

If no matching asset exists, create an Asset record
using the supplied identity and metadata.

### 10.2 Existing Assets

If exactly one matching asset exists, reuse its
database identifier.

The existing name, asset type, source system, and
creation timestamp must not be silently overwritten.

Conflicting asset names or asset types must cause
HTTP 409 and roll back the complete scan.

Asset metadata updates are outside Day 4 scope.

### 10.3 Repeated Assets Within a Request

Multiple checks may reference the same asset.

Consistent references must reuse one Asset record.

Conflicting metadata for the same composite identity
must cause HTTP 409.

### 10.4 Cross-Source Identity

The same external identifier may belong to different
source systems.

These references must be treated as separate assets.

### 10.5 Ambiguous Existing Assets

If multiple database records match the same composite
identity, the endpoint must reject the request with
HTTP 409.

The endpoint must not arbitrarily select one record.

### 10.6 Concurrency Limitation

The existing database schema does not enforce a
composite unique constraint for asset identity.

Application-level matching supports sequential
ingestion but cannot guarantee uniqueness under
concurrent requests.

A database uniqueness constraint, migration, and
concurrency-safe conflict handling are required before
production deployment.

Concurrent ingestion is outside the verified Day 4 scope.

## 11. Database Mapping

### Scan History

| Request or generated value | Database column |
|---|---|
| source | scan_history.source |
| Backend UTC timestamp | scan_history.received_at |
| Number of accepted checks | scan_history.raw_check_count |

### Assets

| Request field | Database column |
|---|---|
| asset_external_id | assets.external_id |
| asset_name | assets.name |
| asset_type | assets.asset_type |
| source_system | assets.source_system |

### Raw Checks

| Request or resolved value | Database column |
|---|---|
| Resolved asset identifier | raw_checks.asset_id |
| Resolved NIST identifier | raw_checks.subcategory_id |
| Generated scan identifier | raw_checks.scan_id |
| status | raw_checks.status |
| details | raw_checks.details |
| Backend UTC timestamp | raw_checks.checked_at |

### Risk Metrics

| Generated value | Database column |
|---|---|
| Generated scan identifier | risk_metrics.scan_id |
| Calculated maturity tier | risk_metrics.overall_maturity_tier |
| Synthetic ALE | risk_metrics.annualized_loss_expectancy |
| Synthetic VaR | risk_metrics.value_at_risk |

Each successful ingestion creates one RiskMetric record.

Financial metrics remain null unless simulation is triggered.
Existing historical metrics are not modified.

No additional database migration is required.

## 12. Transaction Management

Each request represents one complete scan.

The ingestion process must:

1. Validate the request structure and field values.
2. Resolve all referenced NIST subcategories.
3. Create a ScanHistory record.
4. Resolve or create referenced assets.
5. Create the associated RawCheck records.
6. Set the scan raw_check_count.
7. Calculate the maturity tier.
8. Create the RiskMetric record.
9. Flush pending database changes.
10. Evaluate configuration drift.
11. Load current failing controls if simulation is triggered.
12. Calculate and validate financial risk metrics when triggered.
13. Persist financial metrics when recalculated.
14. Validate the ingestion response.
15. Commit the complete transaction once.
16. Return the successful response.

Any error before a successful commit must trigger
rollback of all pending ingestion changes.

The existing get_db dependency provides session
cleanup and exception rollback.

The ingestion implementation is responsible for the
explicit transaction commit.

No intermediate commits are permitted.

Database-generated identifiers may be obtained through
flush operations without committing the transaction.

## 13. Timestamp Handling

Timestamps are generated by the backend.

The implementation preserves the existing ORM convention
of timezone-naive datetime values representing UTC.

The scanner must not supply created_at, received_at,
or checked_at fields.

The checked_at value represents backend ingestion time,
not independently verified scanner execution time.

## 14. Successful Response

HTTP status:

    201 Created

Response example:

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

| Field | Type | Description |
|---|---|---|
| scan_id | integer | Generated scan identifier |
| raw_check_count | integer | Number of persisted checks |
| status | string | Literal value ingested |
| maturity_tier | number or null | Calculated maturity between 0 and 4 |
| risk_recalculated | boolean | Whether financial risk was recalculated |
| annualized_loss_expectancy | number or null | Synthetic ALE in USD |
| value_at_risk | number or null | Synthetic VaR in USD |

When risk_recalculated is true, both financial metrics
must contain finite, non-negative numeric values.

When risk_recalculated is false, both financial metrics
must be null. Null does not represent zero financial risk.

The response example is illustrative.

The response must be returned only after a successful
database commit.

## 15. Error Handling

| HTTP Status | Condition |
|---|---|
| 400 | Structurally valid but unknown NIST code |
| 409 | Ambiguous asset identity or conflicting metadata |
| 422 | Request structure or field validation failure |
| 500 | Unexpected database or internal processing failure |

Errors must not expose database credentials, SQL
parameters, stack traces, or internal filesystem paths.

Database failure responses must use controlled,
generic error messages.

Request validation responses should identify invalid
fields without unnecessarily reflecting submitted
sensitive values.

The implementation must verify the actual error
response behavior through automated tests.

## 16. Duplicate Requests and Replay Behavior

Each successful request creates a new ScanHistory record.

Existing assets are reused when their identities and
metadata match.

Each accepted check is stored as an individual RawCheck.

Repeated submissions are not automatically deduplicated.

The current contract does not provide an idempotency key,
scanner-generated scan identifier, or replay protection.

Clients must not assume that retrying a request after a
connection failure is safe.

Production integration requires an agreed idempotency
and retry strategy.

## 17. Security Boundaries

Day 4 implements:

- Strict request validation.
- Field length restrictions.
- Batch size restrictions.
- ORM-based parameterized database operations.
- Foreign key enforcement.
- Transaction atomicity.
- Controlled database error responses.
- Isolated automated testing.
- Application-level asset identity checks.

Day 4 does not provide:

- Scanner authentication.
- Scanner authorization.
- Cryptographic request signatures.
- Replay protection.
- Rate limiting.
- Transport-level request body size enforcement.
- Production-grade concurrent ingestion.
- Multi-tenant authorization.
- Verification of scanner evidence authenticity.

The batch and field limits apply after request parsing.
They do not constitute a transport-level body size limit.

Standard JSON parsing does not guarantee rejection of
duplicate JSON object keys.

Scanner-supplied source identifiers are unverified
metadata and must not be treated as authenticated identity.

The development API must remain bound to localhost.

CORS configuration is not an authentication mechanism.

Scanner payloads must not contain passwords, access
tokens, private keys, or other sensitive credentials.

Stored scanner text must be treated as untrusted data
by downstream applications.

## 18. Development Mock Data

Until Member 1 provides the final scanner implementation,
the backend uses synthetic scanner data.

Default mock payload:

    data/mock_scan_payload.json

The mock payload should contain:

- At least two distinct assets.
- At least three compliance checks.
- Repeated references to one asset.
- Valid supported asset types.
- Valid supported check statuses.
- NIST codes present in the development matrix.
- Synthetic descriptions without sensitive information.

The mock payload is intended for development and
integration testing, not authoritative compliance
assessment.

## 19. Automated Testing Requirements

Automated ingestion tests must use isolated databases.

Tests must cover:

- Successful single-check ingestion.
- Successful multi-check ingestion.
- Correct scan and raw-check counts.
- Existing asset reuse.
- Repeated assets within a request.
- Cross-source asset identity separation.
- Conflicting asset metadata.
- Ambiguous existing asset identities.
- All supported asset types.
- All supported check statuses.
- Missing required fields.
- Unknown additional fields.
- Invalid field types.
- Empty and oversized check arrays.
- String length boundaries.
- Unsafe text and Unicode values.
- Optional details handling.
- Unknown NIST codes.
- Invalid NIST code structures.
- Foreign key integrity.
- Transaction rollback after flushed database writes.
- Controlled database failure responses.
- Timestamp generation.
- Repeated request behavior.
- Preservation of existing database records.
- Exactly one RiskMetric record per successful ingestion.
- Correct conditional financial risk persistence.
- Rollback when risk simulation or validation fails.

Existing Day 1-3 regression tests must continue to pass.

The verified pre-implementation baseline contains
368 passing automated tests.

## 20. Acceptance Criteria

Day 4 is considered complete when:

1. The ingestion endpoint is available under the
   configured API prefix.
2. Valid scanner payloads return HTTP 201.
3. Invalid payloads receive controlled error responses.
4. Scan counts match the number of persisted checks.
5. Asset identity resolution behaves as documented.
6. Unknown NIST codes prevent partial ingestion.
7. Database failures roll back pending changes.
8. Automated tests use isolated databases.
9. Existing regression tests continue to pass.
10. Mock scanner integration is verified.
11. Coverage and dependency audits are reviewed.
12. Database integrity remains valid.
13. Documentation reflects the implemented behavior.
14. Source changes receive explicit release approval.

## 21. Integration Handoff

Member 1 must confirm:

- Request field names and data types.
- Supported asset types.
- Supported check statuses.
- Asset identity namespace conventions.
- NIST CSF 2.0 code mappings.
- Maximum batch size.
- Maximum text field lengths.
- Asset metadata conflict behavior.
- Retry and duplicate submission expectations.

Any incompatible changes must be coordinated between
the scanner and backend development teams.

Authentication, transport security, concurrency-safe
asset uniqueness, and idempotency must be addressed
before production deployment.

Git commit and push remain subject to explicit approval.

## 22. Final Day 4 Implementation Clarifications

### 22.1 HTTP Parsing and Validation

The ingestion endpoint applies strict request schema validation.

- Invalid request field values return HTTP 422.
- Malformed JSON returns HTTP 422.
- Invalid UTF-8 request bodies return HTTP 400 with a generic parsing error in the verified development environment.
- Required text fields reject surrounding whitespace, whitespace-only values, invalid Unicode and control characters.
- Optional details permit newline, carriage return and horizontal tab characters.
- A maximum of 500 compliance checks is permitted per request.
- Optional details are limited to 4096 characters.

These field and batch limits apply after request parsing. They do not constitute transport-level request body size enforcement.

### 22.2 Sanitized Validation Errors

The ingestion route uses a dedicated validation error handler.

A maximum of 50 validation errors is returned per response.

Example:

```json
{
  "detail": [
    {
      "type": "missing",
      "loc": ["body", "checks", 0, "status"],
      "msg": "Required field is missing."
    }
  ]
}
```

Validation responses exclude raw input values, exception context, request bodies and arbitrary attacker-controlled field names.

Error locations are restricted to recognized request fields and valid check indices.

### 22.3 HTTP Response Summary

| Status | Meaning |
|---|---|
| 201 | Scanner submission successfully committed |
| 400 | Unknown NIST subcategory or request body parsing failure |
| 409 | Conflicting or ambiguous asset identity |
| 422 | Request validation failure |
| 500 | Internal ingestion or database operation failure |

HTTP 400, 409 and controlled 500 responses use a JSON object containing a string-valued `detail` field.

### 22.4 Transaction Failure Boundaries

The ingestion endpoint explicitly commits once after successful validation and database processing.

Failures before successful commit trigger an attempted rollback. Automated tests verify rollback for database insertion failures, metadata conflicts and simulated pre-commit failures.

Rollback failures are handled with a generic internal error. An uncertain commit outcome caused by connection loss or infrastructure failure is not covered by the current development guarantees.

### 22.5 Verified Development Results

Verification date: 2026-12-24.

| Verification | Result |
|---|---:|
| Day 4 automated test cases | 187 passed |
| Complete backend regression suite | 555 passed |
| Application statements covered | 426/426 |
| Application branches covered | 100/100 |
| Statement coverage | 100% |
| Branch coverage | 100% |
| Installed Python packages audited | 37 |
| Known dependency vulnerability findings | 0 reported |
| Broken dependency requirements | 0 |
| Persistent development database checksum | Unchanged |

Coverage measurement is restricted to the application source under `app/`. It does not establish exhaustive input coverage, production readiness or the absence of security defects.

Dependency audit results reflect the advisory information available at the time of verification.

### 22.6 Remaining Integration and Security Limitations

The scanner contract remains provisional until confirmed by Member 1.

The bundled NIST matrix remains temporary development reference data pending Member 2 integration.

Production deployment requires additional controls, including:

- Scanner authentication and authorization.
- Tenant-aware access control.
- Transport security and request body size enforcement.
- Rate limiting and replay protection.
- Database-enforced composite asset uniqueness.
- Concurrent ingestion verification.
- Production-scale PostgreSQL and concurrency testing.
- Monitoring and operational security review.

Repeated submissions create new scan records. The ingestion endpoint does not currently provide idempotency guarantees.

The existing Starlette TestClient deprecation warning remains documented. Dependency versions are retained to preserve the verified development environment.

The endpoint must remain restricted to controlled development environments until the required production security controls are implemented.


## 23. Day 12 Financial Risk Integration

### Trigger conditions

Financial risk is recalculated only when the existing
Day 10 drift detector identifies at least one newly_failed
event between the current scan and its immediate predecessor.

Initial scans, unchanged failures, improved controls and
newly observed controls without a matching previous check
do not independently trigger simulation.

The simulator runs once per qualifying ingestion.

### Simulation input

The risk orchestrator uses the latest failing checks
across all observed assets and NIST subcategories.

Historical failures superseded by newer non-failing
observations are excluded.

### Example recalculated response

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


These financial values are synthetic development estimates.

### Transaction and error behaviour

Risk calculation executes before the ingestion commit.

Simulation failures, invalid simulation outputs and
risk orchestration failures cause an attempted rollback
and a sanitized HTTP 500 response.

The risk orchestrator does not independently commit
or roll back the database transaction.

### Integration status

The Day 12 implementation has been validated using
isolated SQLite and PostgreSQL databases.

Scanner provider confirmation remains pending.

The production Member 4 financial engine is not yet integrated.

Concurrent ingestion, production-scale performance and
database-level commit failure injection remain unverified.

See [Risk Simulation Contract](risk-simulation-contract.md)
for the complete simulator interface and limitations.
