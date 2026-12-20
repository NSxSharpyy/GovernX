
# GovernX Database Architecture

## 1. Overview

GovernX is an automated NIST CSF 2.0 Compliance and Risk
Quantification Engine.

The backend uses SQLAlchemy ORM for database access and
Alembic for database schema version control.

Day 2 establishes the database foundation required for
asset ingestion, compliance assessment, scan tracking,
and risk quantification.

## 2. Technology Stack

| Component | Version |
|---|---|
| Python | 3.11.9 |
| SQLAlchemy | 2.0.35 |
| Alembic | 1.13.3 |
| SQLite | 3.53.4 |
| Pytest | 9.2.0 |

SQLite is the verified local development database.

PostgreSQL compatibility has not yet been validated.

## 3. Database Configuration

The default database is:

    backend/governx.db

The database path is resolved relative to the backend
directory rather than the current working directory.

The database URL is configured through DATABASE_URL.

Example:

    DATABASE_URL=sqlite:///./governx.db

Relative override paths are resolved from the process
working directory. Absolute paths are recommended.

The local database and environment files must not be
committed to version control.

## 4. Database Architecture

```mermaid
erDiagram
    ASSETS ||--o{ RAW_CHECKS : contains
    NIST_SUBCATEGORIES ||--o{ RAW_CHECKS : evaluates
    SCAN_HISTORY ||--o{ RAW_CHECKS : records
    SCAN_HISTORY ||--o| RISK_METRICS : produces
```

The schema contains five application tables.

Alembic maintains an additional internal table named
alembic_version.

## 5. Database Tables

### 5.1 NIST Subcategories

Table: nist_subcategories

Stores NIST CSF 2.0 subcategory reference information.

| Column | Type | Constraints |
|---|---|---|
| id | Integer | Primary key |
| code | String(20) | Required, unique, indexed |
| function | String(50) | Required |
| category | String(100) | Required |
| description | Text | Required |
| target_tier | Integer | Required, ORM default 3 |

Example subcategory code: PR.AA-01.

Reference data will be populated during a subsequent
development phase.

### 5.2 Assets

Table: assets

Stores assets received from supported scanning systems.

| Column | Type | Constraints |
|---|---|---|
| id | Integer | Primary key |
| external_id | String(255) | Required, indexed |
| name | String(255) | Required |
| asset_type | Enum | Required, CHECK constraint |
| source_system | String(100) | Required |
| created_at | DateTime | Required, ORM UTC default |

Supported asset types:

- aws_ec2
- aws_iam_user
- aws_s3_bucket
- ad_user
- ad_policy
- endpoint
- other

The external_id field is indexed but is not globally unique.

### 5.3 Scan History

Table: scan_history

Stores metadata associated with incoming scans.

| Column | Type | Constraints |
|---|---|---|
| id | Integer | Primary key |
| source | String(100) | Required |
| received_at | DateTime | Required, indexed, ORM UTC default |
| raw_check_count | Integer | Required, ORM default 0 |

The raw_check_count field is managed by application logic.
It is not automatically synchronized by the database.

### 5.4 Raw Checks

Table: raw_checks

Stores individual compliance assessment results.

| Column | Type | Constraints |
|---|---|---|
| id | Integer | Primary key |
| asset_id | Integer | Required, foreign key |
| subcategory_id | Integer | Required, foreign key |
| scan_id | Integer | Required, foreign key |
| status | Enum | Required, CHECK constraint |
| details | Text | Nullable |
| checked_at | DateTime | Required, ORM UTC default |

Supported check statuses:

- pass
- fail
- not_applicable
- error

Each raw check belongs to one asset, one NIST subcategory,
and one scan.

### 5.5 Risk Metrics

Table: risk_metrics

Stores calculated risk and maturity results.

| Column | Type | Constraints |
|---|---|---|
| id | Integer | Primary key |
| scan_id | Integer | Required, unique, foreign key |
| overall_maturity_tier | Float | Nullable |
| annualized_loss_expectancy | Float | Nullable |
| value_at_risk | Float | Nullable |
| computed_at | DateTime | Required, ORM UTC default |

Each scan can have zero or one associated risk metric.

Risk calculation and business-level validation are outside
the Day 2 implementation scope.

## 6. Database Relationships

| Parent | Child | Relationship |
|---|---|---|
| Asset | RawCheck | One-to-many |
| NISTSubcategory | RawCheck | One-to-many |
| ScanHistory | RawCheck | One-to-many |
| ScanHistory | RiskMetric | One-to-zero-or-one |

Foreign key enforcement is enabled on every SQLite
connection created through the application engine.

Automatic cascading deletion is not configured.

## 7. Indexes and Constraints

Explicit indexes:

- ix_assets_external_id
- ix_nist_subcategories_code
- ix_scan_history_received_at

Named enum CHECK constraints:

- asset_type_enum
- check_status_enum

Additional uniqueness constraint:

- risk_metrics.scan_id

Enum values are stored as lowercase strings.

Invalid enum values are rejected during ORM persistence
and by database-level CHECK constraints.

## 8. Session Management

Database session management is implemented in:

    app/db/session.py

The implementation provides:

- SQLAlchemy engine creation.
- Connection pre-ping.
- SQL parameter hiding in SQLAlchemy error messages.
- SQLite foreign key enforcement.
- SessionLocal session factory.
- get_db dependency generator.
- Exception rollback and session cleanup.

Transactions require explicit commits.

Uncommitted changes are discarded when the session closes.

The get_db dependency does not automatically commit.

In-memory SQLite databases use StaticPool for testing.

File-based SQLite databases use QueuePool.

## 9. Migration Management

Alembic configuration:

    alembic.ini

Migration environment:

    alembic/env.py

Initial migration:

    alembic/versions/85b52c72763d_initial_database_schema.py

Initial revision:

    85b52c72763d

### Apply migrations

    alembic upgrade head

### Inspect the applied revision

    alembic current

### Inspect migration history

    alembic history

### Inspect migration heads

    alembic heads

### Check for schema drift

    alembic check

### Generate offline migration SQL

    alembic upgrade head --sql

### Migration downgrade

    alembic downgrade base

WARNING: Downgrading the initial migration removes all
application tables and their data.

Only perform downgrade testing against an explicitly
isolated disposable database.

Do not downgrade the persistent development database
without authorization and a verified backup.

## 10. Database Verification

From the backend directory:

    sqlite3 -readonly governx.db ".tables"

    sqlite3 -readonly governx.db "PRAGMA integrity_check;"

    sqlite3 -readonly governx.db "PRAGMA foreign_key_check;"

Expected integrity result:

    ok

Expected foreign key check result:

    No returned rows.

## 11. Automated Testing

| Test suite | Passing tests |
|---|---:|
| Day 1 backend foundation | 177 |
| Day 2 ORM models | 62 |
| Day 2 migrations | 16 |
| Day 2 session management | 12 |
| Total | 267 |

Run the complete test suite:

    python -m pytest -q

Run only Day 2 tests:

    python -m pytest \
        tests/test_day2_models.py \
        tests/test_day2_migrations.py \
        tests/test_day2_session.py -q

ORM tests use isolated in-memory databases.

Migration tests use temporary file-based databases.

Persistent database checksums were verified before and
after testing.

Migration downgrade and re-upgrade operations were
successfully verified on disposable databases.

## 12. Security and Integrity Controls

- Foreign key enforcement.
- Required column constraints.
- Unique NIST subcategory codes.
- Unique risk metric per scan.
- ORM enum validation.
- Database enum CHECK constraints.
- Explicit transaction management.
- Rollback on exceptions.
- Session cleanup.
- SQL parameter hiding.
- Local database exclusion from Git.
- Isolated automated test databases.

## 13. Known Limitations

- PostgreSQL has not been tested.
- SQLite does not enforce declared VARCHAR lengths.
- ORM defaults are not database server defaults.
- Timestamps represent UTC without timezone metadata.
- Concurrent database workloads have not been load tested.
- Risk value and maturity tier business validation is pending.
- Downgrade testing does not verify populated database recovery.
- The existing Starlette HTTPX deprecation warning remains.
- Authentication and authorization are outside Day 2 scope.

## 14. Day 2 Completion Status

The database implementation and automated verification
are complete.

Verified results:

- Five application tables.
- Twenty-nine application columns.
- Four foreign keys.
- Three explicit indexes.
- Two named enum CHECK constraints.
- Zero application records.
- Zero detected foreign key violations.
- No detected schema drift.
- 267 passing automated tests.

The database is ready for subsequent reference-data
seeding and backend API integration.

Git release remains subject to explicit approval.
