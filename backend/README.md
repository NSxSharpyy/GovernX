# GovernX Backend API

Backend API component of GovernX, an automated NIST Cybersecurity
Framework (CSF) 2.0 Compliance and Risk Quantification Engine.

## Project Overview

The GovernX Backend API is designed to provide a centralized
application interface for communication between the frontend,
compliance assessment modules, cloud ingestion services,
and risk quantification components.

The backend uses FastAPI and follows a modular architecture
to support future service integration, validation, testing,
and security controls.

## Development Status

**Current milestone:** Day 12 - Drift-Triggered Financial Risk Integration

**Application version:** 0.1.0

**Development branch:** `backend-api`

### Implemented Features

- FastAPI application initialization.
- Centralized application configuration.
- Environment-based configuration using Pydantic Settings.
- Strict Pydantic response validation.
- Root welcome endpoint.
- Application health-check endpoint.
- Cross-Origin Resource Sharing (CORS) middleware.
- Explicit development origin allowlist.
- Interactive Swagger UI documentation.
- Custom ReDoc documentation endpoint.
- Machine-readable OpenAPI specification.
- Pinned ReDoc JavaScript for browser compatibility.
- Modular backend directory structure.
- Isolated Python virtual environment.
- Version-pinned direct Python dependencies.
- Resolved dependency snapshot (36 pinned packages).
- Hardened configuration and CORS validation.
- Configuration assignment validation.
- Rejection of noncanonical numeric hostnames and HTML angle brackets in metadata.
- Automated setup verification (21 checks, including all eight direct dependency imports).
- Permanent regression suite (555 tests).
- Dependency auditing, SBOM and coverage evidence.

### Day 2 Database Features

- SQLAlchemy ORM integration.
- Centralized database URL configuration.
- Database engine and session management.
- SQLite foreign key enforcement.
- Explicit transaction management and exception rollback.
- Five relational database models.
- ORM and database-level enum validation.
- Unique constraints and indexed columns.
- Alembic schema migration management.
- Initial database migration.
- Migration downgrade and re-upgrade verification.
- Isolated database testing.
- Database integrity and schema drift verification.
- Local database exclusion from Git.
- Dedicated database architecture documentation.

### Day 3 Matrix Seeding Features

- Versioned NIST matrix JSON data contract.
- Temporary 12-record development matrix.
- Coverage of all six NIST CSF 2.0 functions.
- Strict JSON structure and field validation.
- Duplicate JSON key and subcategory code rejection.
- Function and subcategory prefix consistency validation.
- Target tier and database column length validation.
- Complete input validation before database access.
- Transactional database seeding.
- Idempotent insertion and update by unique subcategory code.
- Preservation of existing primary keys.
- Preservation of records absent from subsequent imports.
- Transaction rollback and session cleanup.
- Command-line validation-only mode.
- Custom matrix file support.
- Bounded JSON input reading with a 5 MiB maximum file size.
- Maximum description length of 4096 characters.
- Strict UTF-8 validation and unsafe text rejection.
- Duplicate JSON key and non-standard numeric constant rejection.
- Controlled file access and JSON parsing error handling.
- Mixed insertion and update transaction rollback testing.
- Isolated automated database testing.
- 101 additional permanent automated test cases.

### Day 4 Scanner Ingestion Features

- Versioned POST ingestion endpoint.
- Strict scanner request and response schemas.
- Maximum batch size of 500 compliance checks.
- Validation against seeded NIST subcategory codes.
- Application-level composite asset identity matching.
- Asset reuse across sequential scan submissions.
- Conflicting and ambiguous asset identity rejection.
- Transactional scan, asset and raw-check persistence.
- Explicit commit and rollback handling.
- Backend-generated UTC ingestion timestamps.
- Sanitized validation and internal error responses.
- Maximum of 50 reported validation errors.
- Synthetic scanner payload for integration testing.
- Explicit OpenAPI success and error response contracts.
- Ten permanent OpenAPI contract verification test cases.
- Shared runtime and OpenAPI validation error limits.
- Database failure and transaction rollback testing.
- SQL-like input preservation and validation testing.
- 187 additional permanent automated test cases.
- 100% measured application statement and branch coverage.
- Complete installed Python package vulnerability audit.

### Planned Features

- Additional versioned business API routes.
- Authentication and authorization.
- Additional database-backed business API endpoints.
- Integration of the final Member 2 NIST CSF 2.0 matrix.
- Production scanner integration and ingestion hardening.
- PostgreSQL compatibility verification.
- Compliance assessment endpoints.
- NIST CSF 2.0 ontology integration.
- Cloud ingestion integration.
- Risk quantification integration.
- Structured logging and error handling.

## Technology Stack

| Technology | Version | Purpose |
|---|---|---|
| Python | 3.11.9 | Verified development runtime |
| FastAPI | 0.168.3 | REST API framework |
| Starlette | 1.11.0 | ASGI framework and middleware |
| Uvicorn | 0.30.6 | ASGI server |
| Pydantic | 2.9.2 | Data validation |
| Pydantic Settings | 2.5.2 | Application configuration |
| Pytest | 9.2.0 | Automated testing |
| HTTPX | 0.27.2 | HTTP client and API testing |
| Setuptools | 84.2.1 | Environment tooling |
| pip | 26.3.1 | Package installation |
| ReDoc | 2.1.5 | Browser-based API documentation |
| SQLAlchemy | 2.0.35 | Database ORM |
| Alembic | 1.13.3 | Database schema migrations |
| SQLite | 3.53.4 | Verified local database |

ReDoc is loaded as an external JavaScript asset rather than
an installed Python package.

## Project Structure

```text
backend/
├── .gitignore
├── README.md
├── requirements.txt
├── requirements.lock.txt
├── alembic.ini
├── alembic/
│   ├── README
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│       └── 85b52c72763d_initial_database_schema.py
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── ingest.py
│   │   └── validation.py
│   ├── core/
│   │   ├── __init__.py
│   │   └── config.py
│   ├── db/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   └── session.py
│   └── models/
│       ├── __init__.py
│       ├── models.py
│       └── schemas.py
├── data/
│   ├── nist_matrix.json
│   └── mock_scan_payload.json
├── docs/
│   ├── database-schema.md
│   ├── nist-matrix-contract.md
│   └── ingestion-contract.md
├── scripts/
│   ├── seed_nist_matrix.py
│   └── verify_setup.py
└── tests/
    ├── test_day1_setup.py
    ├── test_day2_models.py
    ├── test_day2_migrations.py
    ├── test_day2_session.py
    ├── test_day3_seeding.py
    └── test_day4_ingestion.py
```

The local `.venv/` directory is excluded from version control.
The scripts and tests directories contain backend
verification utilities and permanent regression tests.

The local `governx.db` database, SQLite sidecar files,
environment files and generated caches are excluded
from version control.

### Component Responsibilities

| Component | Responsibility |
|---|---|
| `app/main.py` | Application initialization, middleware, routes, and documentation |
| `app/core/config.py` | Centralized application configuration |
| `app/models/schemas.py` | Pydantic request and response schemas |
| `app/api/ingest.py` | Transactional scanner ingestion endpoint |
| `app/api/validation.py` | Sanitized request validation errors |
| `app/models/models.py` | SQLAlchemy ORM models |
| `app/db/base.py` | Shared declarative base |
| `app/db/session.py` | Engine and session management |
| `alembic.ini` | Migration configuration |
| `alembic/env.py` | Migration execution environment |
| `alembic/versions/` | Version-controlled schema migrations |
| `docs/database-schema.md` | Database architecture documentation |
| `docs/nist-matrix-contract.md` | NIST matrix integration contract |
| `data/nist_matrix.json` | Temporary development reference dataset |
| `data/mock_scan_payload.json` | Synthetic scanner integration payload |
| `docs/ingestion-contract.md` | Scanner ingestion API contract |
| `tests/test_day4_ingestion.py` | Ingestion, validation, transaction and security tests |
| `scripts/seed_nist_matrix.py` | Matrix validation and transactional database seeding |
| `tests/test_day3_seeding.py` | Matrix validation, seeding and transaction tests |
| `tests/test_day2_models.py` | ORM and constraint tests |
| `tests/test_day2_migrations.py` | Migration lifecycle tests |
| `tests/test_day2_session.py` | Session management tests |
| `scripts/verify_setup.py` | Automated setup verification |
| `tests/test_day1_setup.py` | Automated backend tests |
| `requirements.txt` | Version-pinned direct Python dependencies |
| `requirements.lock.txt` | Resolved dependency version snapshot |

## Prerequisites

- Python 3.11 with virtual environment support.
- Git.
- Internet access for dependency installation.
- A modern web browser for interactive API documentation.

Development has been verified using Python 3.11.9 on Kali Linux.

## Local Development Setup

### 1. Clone the Repository

```bash
git clone https://github.com/NSxSharpyy/GovernX.git
cd GovernX
git switch backend-api
cd backend
```

The backend files will be available to other contributors
after the approved development changes are pushed.

### 2. Create a Virtual Environment

Linux or macOS:

```bash
python3.11 -m venv .venv
```

Windows:

```powershell
py -3.11 -m venv .venv
```

### 3. Activate the Virtual Environment

Linux or macOS:

```bash
source .venv/bin/activate
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4. Install Dependencies

```bash
python -m pip install pip==26.3.1
python -m pip install --only-binary=:all: -r requirements.txt -r requirements.lock.txt
```

The lock contains 36 pinned packages; with pip, the verified environment contains 37 packages. It was resolved on Kali Linux x86-64 with Python 3.11.9. Other platforms require separately validated resolution. Version pins do not provide package artifact hash verification.

### 5. Verify Dependencies

```bash
python -m pip check
```

Expected result:

```text
No broken requirements found.
```

Dependency consistency does not guarantee the absence
of known security vulnerabilities.

### 6. Initialize the Database

From the backend directory, with the virtual
environment active:

```bash
alembic upgrade head
alembic current
alembic check
```

The initial Day 2 migration revision is:

```text
85b52c72763d
```

The default SQLite database is created at
`backend/governx.db`.

The database contains five application tables and
one internal Alembic version table.

Day 2 established the database schema.
Day 3 introduces reference-data validation and seeding.

Database migrations and reference-data seeding are
separate operations.

For database configuration, table definitions,
relationships and migration safety instructions, see
[Database Architecture](docs/database-schema.md).

### 7. Validate and Seed the NIST Matrix

From the backend directory, with the virtual
environment active:

```bash
python -m scripts.seed_nist_matrix --validate-only
```

The bundled development matrix contains 12 records.

Validation-only mode does not write to the database.

Before seeding, verify the configured database
destination and back up persistent data.

```bash
python -m scripts.seed_nist_matrix
```

Expected result for an empty NIST reference table:

```text
Inserted: 12
Updated: 0
Total processed: 12
Result: SUCCESS
```

Run the same command again to verify idempotency:

```bash
python -m scripts.seed_nist_matrix
```

Expected result when the same 12 codes already exist:

```text
Inserted: 0
Updated: 12
Total processed: 12
Result: SUCCESS
```

The updated counter represents existing records
processed, including records whose values are unchanged.

To validate a custom matrix:

```bash
python -m scripts.seed_nist_matrix path/to/matrix.json --validate-only
```

To import a reviewed custom matrix:

```bash
python -m scripts.seed_nist_matrix path/to/matrix.json
```

The seeder validates the complete input before opening
a database session. Successful imports are committed
as a single transaction.

Invalid input is rejected before database access.
Database transaction failures trigger rollback.

The bundled dataset is illustrative development data,
not an authoritative or complete NIST catalog.

See [NIST Matrix Data Contract](docs/nist-matrix-contract.md)
for the required fields and integration rules.

## Running the Backend

From the `backend/` directory, with the virtual
environment active:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The development server will be available at:

http://127.0.0.1:8000

Keep the server running while testing API endpoints
and browser-based documentation.

Press `Ctrl+C` to stop the server gracefully.

The loopback binding restricts direct network access
to the machine running the application.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Backend welcome endpoint |
| GET | `/health` | Application health check |
| POST | `/api/v1/ingest` | Transactional scanner compliance ingestion |
| GET | `/docs` | Interactive Swagger UI documentation |
| GET | `/redoc` | Custom ReDoc documentation |
| GET | `/openapi.json` | OpenAPI JSON specification |

### Root Endpoint

Request:

```bash
curl http://127.0.0.1:8000/
```

Expected response:

```json
{
  "message": "Welcome to the GovernX Backend API"
}
```

### Health Endpoint

Request:

```bash
curl http://127.0.0.1:8000/health
```

Expected response:

```json
{
  "status": "ok",
  "app_name": "GovernX Backend API",
  "version": "0.1.0"
}
```

The health endpoint currently verifies application
responsiveness. It does not verify database connectivity,
external service availability, or production readiness.

### Health Response Contract

| Field | Type | Validation |
|---|---|---|
| `status` | String | Must equal `ok` |
| `app_name` | String | Required and non-empty |
| `version` | String | Required and non-empty |

Additional response fields are forbidden by the
HealthResponse schema.

## Application Configuration

Application settings are managed in:

```text
app/core/config.py
```

| Setting | Default Value | Description |
|---|---|---|
| `APP_NAME` | GovernX Backend API | Application title |
| `APP_VERSION` | 0.1.0 | Application version |
| `API_PREFIX` | /api/v1 | Prefix for versioned business API routes |
| `CORS_ORIGINS` | Local development origins | Permitted browser origins |
| `DATABASE_URL` | Absolute SQLite URL for backend/governx.db | Database connection URL |

The application supports environment variables and an optional `.env` file at the absolute backend directory path, independent of the working directory. For the documented sources, precedence is constructor arguments, environment variables, `.env`, then defaults. Invalid configuration prevents application initialization.

Example development configuration:

```dotenv
APP_NAME="GovernX Backend API"
APP_VERSION=0.1.0
API_PREFIX=/api/v1
# Optional database override; relative to process working directory:
# DATABASE_URL=sqlite:///./governx.db
CORS_ORIGINS=["http://localhost:3000","http://localhost:5173","http://127.0.0.1:3000","http://127.0.0.1:5173"]
```

The `API_PREFIX` setting is applied to the ingestion
router. The default ingestion endpoint is
`POST /api/v1/ingest`.

The root and health endpoints remain unprefixed.

The `.env` file must not be committed to version control.

## Database Architecture

GovernX uses SQLAlchemy 2.0 ORM and Alembic
for relational database management.

SQLite is the verified development database.

### Database Models

| Model | Table | Purpose |
|---|---|---|
| NISTSubcategory | nist_subcategories | NIST CSF reference data |
| Asset | assets | Discovered infrastructure and identity assets |
| ScanHistory | scan_history | Scan ingestion metadata |
| RawCheck | raw_checks | Individual compliance results |
| RiskMetric | risk_metrics | Calculated maturity and financial risk |

### Entity Relationships

- One asset can have multiple raw checks.
- One NIST subcategory can have multiple raw checks.
- One scan can have multiple raw checks.
- One scan can have zero or one risk metric.

The schema contains 29 application columns, four
foreign keys, three explicit indexes and two
named enum CHECK constraints.

### Database Session Management

The database engine and session factory are defined
in `app/db/session.py`.

The `get_db` dependency provides session cleanup
and rollback on exceptions.

Transactions require explicit commits. The dependency
does not automatically commit changes.

SQLite foreign keys are enabled for each connection
created through the application engine.

### Migration Management

```bash
alembic upgrade head
alembic current
alembic heads
alembic history
alembic check
```

The initial migration creates the complete Day 2
database schema.

Migration downgrade and re-upgrade have been tested
using disposable databases.

**Warning:** Downgrading to base removes application
tables and their data. Never perform destructive
migration testing against a persistent database.

See [Database Architecture](docs/database-schema.md)
for the complete schema and known limitations.

## CORS Configuration

The following development frontend origins are
permitted by default:

- `http://localhost:3000`
- `http://localhost:5173`
- `http://127.0.0.1:3000`
- `http://127.0.0.1:5173`

The current development policy permits credentialed
requests from approved origins and allows supported
standard HTTP methods and requested headers.

CORS is a browser-enforced cross-origin policy.
It is not a replacement for authentication,
authorization, CSRF protection, or network access controls.

### Configuration Validation

The validator rejects wildcard, null and empty origins; non-HTTP(S) schemes; credentials; paths, queries and fragments; invalid ports; malformed, non-ASCII or excessively long hostnames; duplicates; and non-canonical representations covered by the validator. Supported IPv4 and IPv6 origins are accepted. An empty allowlist grants no CORS permissions but does not block direct HTTP requests.

Application metadata must be non-empty, without surrounding whitespace, control characters or HTML angle brackets. API prefixes must contain valid slash-separated segments without a trailing slash.

The validator also rejects noncanonical numeric hostname endings, including hexadecimal IPv4 representations covered by the regression suite.

Assignment validation is enabled for configuration fields. Invalid attribute reassignment is rejected without replacing the previous valid value.

**Known limitation (GOVX-REV-008):** In-place mutation of the `CORS_ORIGINS` list can bypass assignment validation. Treat application settings as read-only after initialization. Full configuration immutability is deferred.

Production CORS permissions and configuration validation must be reviewed before deployment.

## API Documentation

The following documentation interfaces are available
while the development server is running:

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- OpenAPI specification: http://127.0.0.1:8000/openapi.json

The OpenAPI specification provides a machine-readable
contract for frontend and service integration.

Swagger UI and ReDoc depend on external browser assets
by default and may require internet connectivity.

### ReDoc Compatibility Configuration

The application implements a custom ReDoc endpoint
using a fixed JavaScript version.

```text
https://cdn.jsdelivr.net/npm/redoc@2.1.5/bundles/redoc.standalone.js
```

The default ReDoc endpoint is disabled and replaced
with a custom `/redoc` route.

The custom route is excluded from the OpenAPI business
route specification. External Google Fonts are disabled
to reduce unnecessary browser requests.

The pinned JavaScript version resolves the observed
browser compatibility issue. Its security status
requires review before production deployment.

## Manual Verification

### Verify Application Compilation

```bash
python -m compileall -q app alembic scripts tests
```

### Verify Application Import

```bash
python -c "from app.main import app; print(app.title)"
```

### Verify OpenAPI Generation

```bash
python -c "from app.main import app; print(app.openapi()['info'])"
```

### Verify an Allowed CORS Origin

```bash
curl -i \
  -H "Origin: http://localhost:5173" \
  http://127.0.0.1:8000/health
```

The response should contain:

```text
access-control-allow-origin: http://localhost:5173
```

### Verify a Disallowed CORS Origin

```bash
curl -i \
  -H "Origin: https://untrusted.example" \
  http://127.0.0.1:8000/health
```

The response should not contain an
`Access-Control-Allow-Origin` header.

### Verify an Invalid Endpoint

```bash
curl -i http://127.0.0.1:8000/nonexistent
```

Expected HTTP status: `404 Not Found`.

### Verify ReDoc JavaScript Configuration

```bash
curl -fsS http://127.0.0.1:8000/redoc | grep '<script'
```

The JavaScript URL should reference `redoc@2.1.5`
rather than `redoc@next`.

## Testing

Run the permanent regression suite and setup verifier from the backend directory with the virtual environment active:

```bash
python -m pytest -q
python scripts/verify_setup.py
```

Expected complete Day 4 regression baseline: 555 passed,
1 existing Starlette TestClient deprecation warning.

The historical Day 1 setup verifier baseline is
21/21 checks. The verifier is not a substitute for
the Day 2 database test suites.

The regression suite and development verification cover:

- Application initialization.
- Root and health endpoint responses.
- Invalid endpoint handling.
- Unsupported HTTP method handling.
- Pydantic schema validation.
- Allowed and disallowed CORS origins.
- CORS preflight requests.
- OpenAPI metadata and response contracts.
- Swagger UI browser rendering.
- ReDoc browser rendering.
- Post-remediation regression checks.
- Noncanonical numeric hostname rejection.
- HTML metadata rejection.
- Configuration assignment validation.
- Unsafe metadata startup rejection.
- Complete direct dependency import verification.

### Verified Development Results

| Verification | Result |
|---|---|
| Negative Pydantic schema checks | 7/7 passed |
| Consolidated CORS checks | 16/16 passed |
| Live CORS checks | 4/4 passed |
| OpenAPI documentation checks | 8/8 passed |
| ReDoc compatibility regression | 13/13 passed |
| ReDoc browser verification | 6/6 passed |

These results were obtained through preliminary
development verification commands and browser checks.

### Day 1 Final Automated Verification Results

| Verification | Result |
|---|---|
| Permanent regression tests | 177/177 passed |
| Additional final-review regression tests | 33/33 passed |
| Direct dependency imports | 8/8 passed |
| Automated setup verification | 21/21 passed |
| Application statements covered | 116/116 |
| Application branches covered | 44/44 |
| Statement coverage | 100% |
| Branch coverage | 100% |
| Combined application coverage | 100% |
| Missing statements and branches | 0 |
| Broken dependency requirements | 0 |

Coverage.py 7.18.0 was run with branch measurement and `app/` as its source scope, using tooling isolated from the application environment. This does not establish exhaustive input coverage or absence of security defects.

The earlier 144-test baseline covered 113 statements and 42 branches. Final source-review hardening added 33 permanent regression cases while maintaining 100% measured application coverage.

### Day 1 Final Live API Verification

The live verification below was completed before the final configuration hardening. Subsequent automated regression and setup verification passed.

| Verification | Result |
|---|---|
| Live HTTP checks | 18/18 passed |
| Live CORS checks | 11/11 passed |
| Swagger browser checks (developer-confirmed) | 8/8 passed |
| ReDoc browser checks (developer-confirmed) | 8/8 passed |
| Live API contract checks | 20/20 passed |
| Live evidence integrity | 7/7 verified |

### Day 2 Automated Verification Results

| Test suite | Passing tests |
|---|---:|
| Day 1 backend foundation | 177 |
| Day 2 ORM models | 62 |
| Day 2 migrations | 16 |
| Day 2 session management | 12 |
| Complete regression suite | 267 |

Run Day 2 tests independently:

```bash
python -m pytest \
    tests/test_day2_models.py \
    tests/test_day2_migrations.py \
    tests/test_day2_session.py -q
```

| Database verification | Result |
|---|---|
| Initial migration | Passed |
| Migration downgrade | Passed |
| Migration re-upgrade | Passed |
| Migration idempotency | Passed |
| ORM constraints | Passed |
| Session management | Passed |
| Database connectivity | Passed |
| SQLite integrity check | Passed |
| Foreign key violations | 0 |
| Schema drift | None detected |
| Persistent database checksum | Unchanged |
| Application records | 0 |

ORM tests use isolated in-memory databases.

Migration tests use temporary file-based databases.

The historical Day 1 coverage results do not
establish Day 2 code coverage.

### Day 3 Automated Verification Results

| Test suite | Passing tests |
|---|---:|
| Existing Day 1 and Day 2 regression tests | 267 |
| Day 3 matrix validation and seeding | 101 |
| Complete regression suite | 368 |

Run Day 3 tests independently:

```bash
python -m pytest tests/test_day3_seeding.py -q
```

Run transaction and session safety tests:

```bash
python -m pytest tests/test_day3_seeding.py -v -k "rollback or rolls_back or session_closed or never_opens"
```

| Matrix and database verification | Result |
|---|---|
| Mock matrix validation | Passed |
| Development matrix records | 12 |
| NIST function coverage | 6/6 |
| Records per function | 2 |
| First import insertions | 12 |
| Repeated import insertions | 0 |
| Repeated import existing records processed | 12 |
| Duplicate codes | 0 |
| Database field mismatches | 0 |
| Primary key preservation | Passed |
| Invalid input rejected before database access | Passed |
| Transaction rollback of tested insertion failure | Passed |
| Session cleanup | Passed |
| SQLite integrity | Passed |
| Foreign key violations | 0 |
| Persistent NIST records protected during tests | Passed |

Day 3 tests use isolated databases for database
mutation scenarios. The persistent development
database is not the test database.

Passing tests do not establish exhaustive security
coverage or production readiness.

### Day 3 Security Hardening and Coverage

The Day 3 source review introduced 21 additional permanent
security and transaction regression tests.

| Verification | Baseline | Hardened |
| --- | ---: | ---: |
| Day 3 automated tests | 80 | 101 |
| Complete regression suite | 347 | 368 |
| Statement coverage | 97.93% | 99.42% |
| Branch coverage | 97.83% | 98.21% |
| Combined coverage | 97.91% | 99.12% |

Coverage.py 7.18.0 measured the matrix seeder with branch
coverage enabled.

The hardened seeder covered 170 of 171 executable statements
and 55 of 56 branches.

The remaining CLI entry point was separately verified using
direct module execution with the validate-only option.
Automated coverage remains 99.12%.

The complete regression suite passed with one existing
Starlette TestClient deprecation warning.

### Day 3 Security Audit

| Verification | Result |
| --- | --- |
| Dependency audit tool | pip-audit 2.10.1 |
| Python packages audited | 37 |
| Known vulnerabilities reported | 0 |
| Skipped dependencies | 0 |
| Broken requirements | 0 |
| Gitleaks release files scanned | 5 |
| Reported secrets | 0 |
| Gitleaks exit code | 0 |

These results describe the scope and time of the recorded
audits and are not guarantees of complete security.

Secret scanning covers the five Day 3 release files and excludes repository history.

Local verification evidence is retained outside Git under:

`~/GovernX-backups/day03/final-review/`

The audit tools were reused from isolated tooling directories
without adding application dependencies.

### Known Testing Limitation

`GOVX-DEP-005`: Starlette TestClient emits a deprecation warning with HTTPX 0.27.2. All 368 tests passed at the Day 3 milestone. All 555 tests now pass at the Day 4 milestone; the warning is not suppressed. Migration is deferred pending compatibility and security review.

## Troubleshooting

### Address Already in Use

If Uvicorn reports that port 8000 is already in use,
check for an existing listening process:

```bash
ss -ltnp 'sport = :8000'
```

Stop the existing development server gracefully
before starting another instance.

### Documentation Unable to Connect

Ensure Uvicorn is running before opening Swagger UI
or ReDoc.

When using a virtual machine, localhost refers to
the machine where the browser is running.

### ReDoc Blank White Screen

Issue reference: `GOVX-D1-001`

The default FastAPI ReDoc integration loaded the
moving `redoc@next` JavaScript release tag.

The observed release candidate contained module-specific
`import.meta` syntax that failed when executed as
a regular browser script.

The issue was resolved by implementing a custom
ReDoc endpoint with a pinned JavaScript version.

Post-remediation automated regression checks and
manual browser verification passed.

If a blank page occurs again, inspect the browser
developer console and verify CDN connectivity.

## Day 1 Dependency Security Audit

The Python environment was audited using pip-audit 2.10.1 on 2026-12-18 UTC.

| Metric | Initial | Final |
|---|---:|---:|
| Installed packages | 28 | 32 |
| Packages with reported vulnerabilities | 3 | 0 |
| Raw vulnerability records | 25 | 0 |
| Distinct package-advisory records | 13 | 0 |
| Skipped packages | 0 | 0 |
| Broken requirements | 0 | 0 |
| Audit exit code | 1 | 0 |

Initial findings affected Starlette, Setuptools and Pytest. FastAPI and affected dependencies were upgraded in an isolated candidate environment before applying the verified versions. All 32 final package names and versions matched the audited inventory.

### Security Evidence

Local evidence retained outside Git includes audit text and JSON, CycloneDX JSON SBOM, package inventory, JUnit XML regression reports, JSON/HTML/text coverage reports and SHA-256 manifests. All eight final security evidence hashes were verified. The original environment and baseline evidence were preserved for recovery. Hashes detect changes relative to the manifest; they are not digital signatures.

### Final Source-Review Evidence

The final hardening evidence is retained locally outside Git under `~/governx-day1-audit/final-review-hardening/`.

| Evidence | Purpose |
|---|---|
| `backup.sha256` | Pre-hardening backup integrity |
| `config-hardened.sha256` | Hardened configuration integrity |
| `verifier-hardened.sha256` | Updated verifier integrity |
| `tests-hardened.sha256` | Expanded test suite integrity |
| `regression-targeted.xml` | 33 targeted regression cases |
| `regression-expanded.xml` | Complete 177-test regression suite |
| `regression-coverage-hardened.xml` | Coverage-run regression results |
| `coverage-hardened.json` | Machine-readable coverage results |
| `coverage-hardened.txt` | Text coverage report |
| `coverage-html/index.html` | Interactive coverage report |
| `coverage-evidence.sha256` | Five selected coverage evidence hashes |

All four pre-hardening backup hashes and five selected coverage evidence hashes were verified. Historical dependency audit and live API evidence are preserved separately.

### Audit Scope and Limitations

No known vulnerabilities were reported in the 32 audited Python packages at scan time. This is a point-in-time result, not a security guarantee. The audit excludes the OS, interpreter, external browser assets, infrastructure and application-specific weaknesses. The SBOM JSON and CycloneDX format identifier were checked, but full schema validation was not performed.

## Day 2 Dependency Security Audit

The expanded Python environment was audited using
pip-audit 2.10.1 on 2026-12-20.

| Verification | Result |
|---|---|
| Installed packages audited | 37 |
| Pinned dependency versions verified | 36 |
| Dependency version mismatches | 0 |
| Known vulnerabilities reported | 0 |
| Broken dependency requirements | 0 |

SQLAlchemy and Alembic were added without changing
the previously installed Day 1 package versions.

The dependency snapshot includes five additional
packages: SQLAlchemy, Alembic, greenlet, Mako and
MarkupSafe.

The audit is a point-in-time assessment and does not
guarantee the absence of vulnerabilities.

Dependency artifact hash verification remains pending.

## Day 2 Known Limitations

- PostgreSQL compatibility has not been verified.
- SQLite does not enforce declared VARCHAR lengths.
- ORM defaults are not database server defaults.
- Database timestamps represent UTC without timezone metadata.
- Concurrent database performance has not been load tested.
- Risk and maturity business-level validation is pending.
- Scan check counts are managed by application logic.
- Populated database recovery has not been verified.
- Database-backed API routes are not implemented yet.
- The health endpoint does not check database readiness.
- Day 2 code coverage has not been measured.

## Day 3 Integration Handoff

Member 2 provides the final NIST CSF 2.0 matrix.
Member 3 maintains the validation and database
integration workflow.

The incoming matrix must follow the documented
five-field JSON contract:

- code
- function
- category
- description
- target_tier

The final dataset must be reviewed against the
authoritative NIST CSF 2.0 catalog before importing.

The validator checks structural code validity, not
membership in the official NIST catalog.

The target_tier field is a GovernX-specific
application requirement. It does not represent
an official NIST tier assigned to each subcategory.

The seeder inserts missing codes and updates existing
codes without deleting unspecified records.

Replacing the temporary matrix with the final matrix
therefore requires a reviewed reconciliation plan
for obsolete development records.

## Day 3 Known Limitations

- The bundled 12-record matrix is temporary development data.
- The final Member 2 matrix has not been integrated.
- Official NIST catalog membership is not automatically verified.
- Concurrent seeding has not been tested.
- The 5 MiB input limit does not bound total runtime memory consumption.
- PostgreSQL seeding compatibility has not been verified.
- Mixed transaction rollback is verified using isolated SQLite and a simulated commit failure.
- Day 3 automated coverage is limited to the matrix seeder.
- The CLI entry point was verified separately through direct execution.
- Concurrent seeding and hostile local file replacement are not covered.
- The existing Starlette TestClient warning remains.
- The Day 3 dependency audit reported no known vulnerabilities
  at scan time; this does not guarantee absence of vulnerabilities.
- Secret scanning was limited to the five Day 3 release files,
  not the complete repository history.
- The proposed hardened matrix contract requires Member 2 confirmation.

## Security Considerations

- Keep the development server bound to localhost
  unless remote access is explicitly required.
- Never commit credentials, tokens, API keys,
  or `.env` files.
- Maintain explicit CORS origin allowlists.
- Review Python and browser asset vulnerabilities.
- Validate application configuration before deployment.
- Treat initialized application settings as read-only.
- Review and restrict development CORS methods and headers before production.
- Review custom ReDoc GET-only behavior and reverse-proxy path handling before deployment.
- Review external CDN dependencies and asset integrity.
- Review documentation endpoint exposure in production.
- Implement authentication and authorization before
  exposing protected business endpoints.
- Do not treat the health endpoint as a complete
  production readiness check.

Additional database security considerations:

- Never commit local databases or SQLite sidecar files.
- Never commit database credentials.
- Use explicit transaction boundaries.
- Review generated migrations before applying them.
- Back up persistent databases before destructive migrations.
- Run migration lifecycle tests on isolated databases.

This backend foundation is intended for local development
and is not yet production-ready.

## Development Workflow

1. Work on the assigned `backend-api` branch.
2. Implement changes locally.
3. Verify syntax and dependency consistency.
4. Run relevant automated and manual tests.
5. Review security implications and documentation. Re-audit dependencies when versions change.
6. Inspect Git changes before staging.
7. Commit and push only after milestone verification
   and approval.

## Component Ownership

**Member 3 - Backend and API Integration Developer**

Responsibilities include backend application development,
API design, request and response validation, middleware
configuration, service integration, API documentation,
and backend testing.

## Project Repository

https://github.com/NSxSharpyy/GovernX

This backend component is maintained as part of
the collaborative GovernX project.

---

## Day 4 — Transactional Scanner Ingestion API

### Overview

Day 4 introduces the first database-backed versioned business API endpoint for GovernX.

The ingestion service receives structured compliance results from scanner components, validates the submitted data, resolves existing assets and NIST subcategories, and persists the complete scan within a database transaction.

The current scanner integration uses synthetic development data pending confirmation of the final Member 1 scanner contract.

### Ingestion Endpoint

| Property | Value |
|---|---|
| HTTP method | POST |
| Default endpoint | `/api/v1/ingest` |
| Content type | `application/json` |
| Successful status | 201 Created |
| Maximum checks per request | 500 |
| Maximum details length | 4096 characters |
| Maximum reported validation errors | 50 |
| Database transaction | One explicit commit per successful request |
| Authentication | Not yet implemented |

The endpoint path is configurable through the `API_PREFIX` application setting.

### Ingestion Architecture

```text
Scanner / Synthetic Payload
             |
             v
POST /api/v1/ingest
             |
             v
Pydantic Request Validation
             |
             v
NIST Subcategory Resolution
             |
             v
Database Transaction
    |
    +-- Create ScanHistory
    |
    +-- Resolve or Create Assets
    |
    +-- Insert RawCheck Records
    |
    +-- Update Scan Check Count
             |
             v
       Commit Transaction
             |
             v
      HTTP 201 Response
```

Failures during database processing trigger an attempted rollback.

### Request Example

```json
{
  "source": "aws_scanner",
  "checks": [
    {
      "asset_external_id": "demo-account:ap-south-1:ec2:instance-001",
      "asset_name": "governx-demo-web-server",
      "asset_type": "aws_ec2",
      "source_system": "aws",
      "nist_code": "ID.AM-01",
      "status": "pass",
      "details": "Synthetic development inventory check."
    }
  ]
}
```

The NIST subcategory must exist in the seeded reference table.

### Supported Asset Types

| Value | Description |
|---|---|
| `aws_ec2` | AWS EC2 instance |
| `aws_iam_user` | AWS IAM user |
| `aws_s3_bucket` | AWS S3 bucket |
| `ad_user` | Active Directory user |
| `ad_policy` | Active Directory policy |
| `endpoint` | Endpoint device |
| `other` | Other supported asset classification |

### Supported Check Statuses

| Value | Description |
|---|---|
| `pass` | Compliance check passed |
| `fail` | Compliance check failed |
| `not_applicable` | Check is not applicable |
| `error` | Scanner could not complete the check |

### Successful Response

HTTP 201 Created:

```json
{
  "scan_id": 1,
  "raw_check_count": 1,
  "status": "ingested"
}
```

The scan identifier is generated by the database. Actual identifiers depend on existing records.

### Error Responses

| HTTP status | Description |
|---|---|
| 400 | Unknown NIST code or request body parsing failure |
| 409 | Conflicting or ambiguous asset identity |
| 422 | Request validation failure |
| 500 | Internal ingestion or database operation failure |

Example sanitized validation response:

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

Validation responses do not expose submitted input values or exception context.

Malformed JSON returns HTTP 422. Invalid UTF-8 request bodies return a generic HTTP 400 response in the verified development environment.

### Asset Identity and Persistence

Assets are matched using the combination of `source_system` and `asset_external_id`.

Existing matching assets are reused during sequential ingestion requests. Conflicting metadata and ambiguous existing identities are rejected.

The scanner must provide sufficiently namespaced external identifiers to distinguish assets belonging to different accounts, regions, directories or tenants.

Composite identity matching is currently enforced by application logic. Database-enforced composite uniqueness and concurrent ingestion guarantees remain future work.

### Transaction Management

Each successful request creates one scan record and its associated raw compliance checks.

The ingestion transaction:

1. Resolves the requested NIST subcategory codes.
2. Creates a scan history record.
3. Resolves or creates the required assets.
4. Inserts the raw compliance checks.
5. Updates the scan's raw-check count.
6. Commits the complete transaction.
7. Returns the successful response.

Failures before successful commit trigger an attempted rollback.

The original Day 4 implementation did not calculate maturity scores or financial risk metrics during ingestion. Day 8 introduced maturity scoring, and Day 12 introduced drift-triggered synthetic financial risk simulation.

### Timestamp Handling

Scan receipt and raw-check timestamps are generated by the backend using UTC.

The current database convention stores naive UTC datetime values.

The raw-check timestamp represents backend ingestion time rather than the original scanner observation time.

### Replay Behavior

Repeated submissions create new scan history records and raw checks.

Existing assets may be reused, but the endpoint does not currently provide request idempotency or replay protection.

### Synthetic Scanner Payload

The development fixture is available at:

```text
data/mock_scan_payload.json
```

It contains three compliance checks associated with two synthetic assets.

The fixture uses NIST subcategory codes present in the bundled development matrix:

- `ID.AM-01`
- `PR.AA-01`
- `PR.AA-05`

The fixture does not contain real cloud credentials or production scanner evidence.

### Safe Local Ingestion Demonstration

Use a disposable database rather than submitting synthetic records to an existing development database.

From the backend directory, with the virtual environment active:

```bash
DEMO_DIR="$(mktemp -d)"

export DATABASE_URL="sqlite:///$DEMO_DIR/governx-demo.db"

python -m alembic upgrade head

python -m scripts.seed_nist_matrix

python -m uvicorn app.main:app \
    --host 127.0.0.1 \
    --port 8001
```

In another terminal, from the backend directory:

```bash
curl -i \
    -X POST \
    http://127.0.0.1:8001/api/v1/ingest \
    -H "Content-Type: application/json" \
    --data-binary @data/mock_scan_payload.json
```

Expected response for the first successful submission to a fresh demonstration database:

```json
{
  "scan_id": 1,
  "raw_check_count": 3,
  "status": "ingested"
}
```

Stop the server using `Ctrl+C`.

Restore the default database configuration in the server terminal:

```bash
unset DATABASE_URL
```

The disposable database remains in the temporary directory for inspection. Remove it only after confirming that it contains no required data.

### Day 4 Automated Testing

Run the ingestion test suite independently:

```bash
python -m pytest tests/test_day4_ingestion.py -q
```

Run the complete backend regression suite:

```bash
python -m pytest -q
```

### Day 4 Verified Test Results

| Test suite | Passing test cases |
|---|---:|
| Day 1 backend foundation | 177 |
| Day 2 ORM models | 62 |
| Day 2 migrations | 16 |
| Day 2 session management | 12 |
| Day 3 matrix validation and seeding | 101 |
| Day 4 scanner ingestion | 187 |
| Complete backend regression suite | 555 |

The ingestion test suite covers successful persistence, request validation, asset reuse, metadata conflicts, NIST code validation, transaction rollback, controlled database failures, malformed request bodies, sanitized error responses and SQL-like text handling.

Database mutation tests use isolated databases.

### Day 4 Coverage and Dependency Audit

Verification date: 2026-12-24.

| Verification | Result |
|---|---:|
| Application statements covered | 426/426 |
| Application branches covered | 100/100 |
| Statement coverage | 100% |
| Branch coverage | 100% |
| Installed Python packages audited | 37 |
| Known dependency vulnerability findings | 0 reported |
| Broken dependency requirements | 0 |
| Persistent database checksum | Unchanged |
| Foreign key violations | 0 |
| Database schema drift | None detected |

Coverage.py 7.18.0 and pip-audit 2.10.1 were used from isolated audit tooling environments.

The coverage scope is limited to the application source under `app/`. Complete measured coverage does not establish exhaustive input coverage or the absence of security defects.

Dependency audit results reflect the advisory information available at verification time. Version-pinned dependencies are not equivalent to hash-verified package artifacts.

The Starlette TestClient deprecation warning remains documented. Existing dependency versions are retained for this development milestone.

### Security Boundaries and Production Limitations

The ingestion endpoint implements strict request validation, sanitized error responses, ORM-based database operations and transaction rollback handling.

The following controls remain pending:

- Scanner authentication and authorization.
- Tenant-aware access control.
- Production TLS configuration.
- Request body size enforcement before parsing.
- Rate limiting and resource exhaustion protection.
- Request idempotency and replay protection.
- Database-enforced composite asset uniqueness.
- Concurrent ingestion verification.
- Actual PostgreSQL integration testing.
- Scanner evidence authenticity verification.
- Production monitoring and deployment security review.

Field and batch limits apply after request parsing.

CORS does not replace authentication or authorization.

Scanner-provided text must be treated as untrusted data by downstream services and frontend components.

The endpoint must remain restricted to controlled development environments.

### Team Integration Status

| Component | Integration status |
|---|---|
| Member 1 — Cloud scanner | Synthetic contract available; real scanner confirmation pending |
| Member 2 — NIST scoring | Temporary reference matrix available; final matrix pending |
| Member 3 — Backend API | Day 4 ingestion implementation verified |
| Member 4 — Risk quantification | Ingestion data available for future integration |
| Member 5 — Frontend | OpenAPI contract available for future integration |
| Member 6 — QA | Automated ingestion regression suite available |

The current development milestone does not establish completed end-to-end integration with the other GovernX components.

### Related Documentation

- [Scanner Ingestion API Contract](docs/ingestion-contract.md)
- [Database Architecture](docs/database-schema.md)
- [NIST Matrix Data Contract](docs/nist-matrix-contract.md)

## Day 5 - Pillar and Findings APIs

**Status:** Implementation and automated testing complete.

Day 5 introduces read-only dashboard APIs that expose the
current compliance posture of monitored assets.

### New API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/v1/pillars | NIST function-level compliance summaries |
| GET | /api/v1/findings | Filtered and paginated compliance findings |

### Implemented Features

- Latest compliance check selection per asset and NIST subcategory.
- Deterministic timestamp tie-breaking using database record IDs.
- Database-side aggregation using SQLAlchemy.
- Pass, fail, not-applicable and error counts.
- Compliance pass-rate calculation.
- Findings filtering by status, NIST function and asset identifier.
- Server-side pagination with a maximum page size of 500.
- Deterministic findings ordering.
- Sanitized request validation.
- Historical scan data preservation.
- React dashboard integration-ready response schemas.

### Compliance Pass Rate

Pass rate = (Pass / (Pass + Fail)) x 100

Not-applicable and error results are excluded from the
pass-rate denominator. A pillar without scoreable checks
returns a pass rate of 0.0.

### Findings Query Parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| status | Filter by check status | None |
| function | Filter by NIST function | None |
| asset_external_id | Filter by asset identifier | None |
| limit | Maximum results per page (1-500) | 50 |
| offset | Number of results to skip | 0 |

### Example API Requests

    curl http://127.0.0.1:8000/api/v1/pillars

    curl http://127.0.0.1:8000/api/v1/findings

    curl "http://127.0.0.1:8000/api/v1/findings?status=fail"

    curl "http://127.0.0.1:8000/api/v1/findings?function=Protect"

    curl "http://127.0.0.1:8000/api/v1/findings?limit=10&offset=0"

### Day 5 Files

- app/services/__init__.py
- app/services/queries.py
- app/api/dashboard.py
- app/models/schemas.py
- app/main.py
- tests/test_day5_dashboard.py
- tests/test_day1_setup.py

### Testing Results

- New Day 5 automated tests: 16 passed.
- Complete regression suite: 571 passed.
- Failed tests: 0.
- Test pass rate: 100%.
- Existing Starlette dependency deprecation warning: 1.

No additional dependencies or database migrations were required.


## Day 12 - Drift-Triggered Financial Risk Integration

### Current Backend Capabilities

| Day | Implementation |
|---|---|
| 1 | FastAPI application foundation |
| 2 | Database schema and ORM foundation |
| 3 | NIST matrix seeding |
| 4 | Transactional scanner ingestion |
| 5 | Pillar and findings APIs |
| 6 | Mock server and frontend staging dataset |
| 7 | PostgreSQL integration |
| 8 | Maturity scoring |
| 9 | Historical scan and risk metrics |
| 10 | Configuration drift detection |
| 11 | NIST maturity gap analysis |
| 12 | Drift-triggered financial risk simulation |

### Current API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | / | Application information |
| GET | /health | Application health |
| POST | /api/v1/ingest | Transactional scanner ingestion |
| GET | /api/v1/pillars | Compliance summaries |
| GET | /api/v1/findings | Latest compliance findings |
| GET | /api/v1/history | Historical scan and risk metrics |
| GET | /api/v1/drift/{scan_id} | Configuration drift |
| GET | /api/v1/gaps | NIST maturity gap analysis |

### Financial Risk Integration

Day 12 connects the existing drift detector to a deterministic
mock Monte Carlo financial risk simulator.

The simulator runs once per qualifying ingestion when at
least one newly_failed drift event is detected.

Simulation input includes the latest failing controls
across all observed assets and NIST subcategories.

Financial results are persisted in the existing RiskMetric
record before the ingestion transaction commits.

The ingestion response exposes three additional fields:

- risk_recalculated
- annualized_loss_expectancy
- value_at_risk

Financial metrics are synthetic USD estimates.

Null financial metrics indicate that risk was not recalculated,
rather than indicating zero financial risk.

### Day 12 Verification Results

| Verification | Result |
|---|---|
| Unique automated tests passed across runs | 1097 |
| New Day 12 tests | 157 passed |
| Simulator unit tests | 101 passed |
| Orchestration and schema tests | 56 passed |
| PostgreSQL-dependent Day 12 tests | 48 passed |
| Transaction safety tests | 20 passed |
| Live ingestion requests | 106 successful |
| Sequential benchmark requests | 100 successful |
| Overall benchmark p95 | 35.587 ms |
| Dependencies audited | 36 |
| Known vulnerabilities detected | 0 |
| Additional database migrations | None |

### Integration Limitations

- The financial simulator is a development mock.
- Production Member 4 integration remains pending.
- Improvements do not independently trigger recalculation.
- Historical financial estimates may become stale.
- Concurrent ingestion remains unverified.
- Production-scale performance remains unverified.
- Database-level commit failure injection remains untested.
- Dependency auditing does not establish complete application security.
- The backend remains restricted to controlled development environments.

### Day 12 Documentation

- [Risk Simulation Contract](docs/risk-simulation-contract.md)
- [Ingestion API Contract](docs/ingestion-contract.md)
- [Frontend API Guide](docs/frontend-api-guide.md)
- [History API Contract](docs/history-api-contract.md)
- [Day 12 Release Sign-off](docs/day12-signoff.md)
