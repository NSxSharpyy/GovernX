#!/usr/bin/env python3
"""GovernX Day 7: PostgreSQL Week 1 integration validator."""

import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import httpx
from sqlalchemy import text
from alembic.config import Config
from alembic.script import ScriptDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.config import settings
from app.db.session import engine
from app.models.schemas import IngestRequest

BASE_URL = "http://127.0.0.1:8007"
REPORT_PATH = ROOT / "logs" / "week1_validation_report.json"
DATASET_PATH = ROOT / "data" / "staging_dataset.json"

EXPECTED_DATABASE = "governx_week1"

EXPECTED_FUNCTIONS = {
    "Govern", "Identify", "Protect",
    "Detect", "Respond", "Recover",
}

RESULTS = []
CONTEXT = {}


def require(condition, message):
    """Raise an explicit validation error."""
    if not condition:
        raise AssertionError(message)


def step(name):
    """Record each validation step."""

    def decorator(function):
        def wrapper():
            print(f"\n[{name}]")

            try:
                detail = function() or {}

                RESULTS.append({
                    "step": name,
                    "passed": True,
                    "error": None,
                    "detail": detail,
                })

                print("  -> PASS")
                return True

            except Exception as exc:
                # Avoid leaking database URLs or SQL parameters.
                error = (
                    str(exc)
                    if isinstance(exc, AssertionError)
                    else type(exc).__name__
                )

                RESULTS.append({
                    "step": name,
                    "passed": False,
                    "error": error,
                    "detail": {},
                })

                print(f"  -> FAIL: {error}")
                return False

        return wrapper

    return decorator


def query(sql, params=None):
    """Execute a read-only database query."""

    with engine.connect() as connection:
        return [
            dict(row)
            for row in connection.execute(
                text(sql), params or {}
            ).mappings()
        ]


def get_json(path, params=None):
    """Retrieve and validate an HTTP JSON response."""

    response = httpx.get(
        BASE_URL + path,
        params=params,
        timeout=10,
        trust_env=False,
    )

    require(
        response.status_code == 200,
        f"Unexpected HTTP status: {response.status_code}",
    )

    return response.json()


@step("1. PostgreSQL connectivity and isolation")
def check_database():

    require(
        engine.dialect.name == "postgresql",
        "Expected PostgreSQL engine",
    )

    require(
        engine.url.host == "127.0.0.1",
        "Expected isolated localhost database",
    )

    require(
        engine.url.database == EXPECTED_DATABASE,
        "Unsafe database destination",
    )

    row = query("""
        SELECT current_database() AS database_name,
               current_user AS database_user,
               version() AS server_version
    """)[0]

    require(
        row["database_name"] == EXPECTED_DATABASE,
        "Connected to incorrect database",
    )

    return row


@step("2. Alembic migration and database schema")
def check_migrations():

    config = Config(str(ROOT / "alembic.ini"))

    config.set_main_option(
        "script_location",
        str(ROOT / "alembic"),
    )

    expected = set(
        ScriptDirectory.from_config(config).get_heads()
    )

    actual = {
        row["version_num"]
        for row in query(
            "SELECT version_num FROM alembic_version"
        )
    }

    require(
        actual == expected,
        "Database migration revision mismatch",
    )

    tables = {
        row["table_name"]
        for row in query("""
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
        """)
    }

    required_tables = {
        "alembic_version",
        "assets",
        "nist_subcategories",
        "scan_history",
        "raw_checks",
        "risk_metrics",
    }

    require(
        required_tables <= tables,
        "Required database tables are missing",
    )

    return {
        "revisions": sorted(actual),
        "required_tables": sorted(required_tables),
    }


@step("3. NIST matrix validation")
def check_nist_matrix():

    rows = query("""
        SELECT code, function
        FROM nist_subcategories
    """)

    functions = Counter(
        row["function"] for row in rows
    )

    require(
        set(functions) == EXPECTED_FUNCTIONS,
        "Incomplete NIST function coverage",
    )

    payload = json.loads(
        DATASET_PATH.read_text(encoding="utf-8")
    )

    IngestRequest.model_validate(payload)

    known_codes = {
        row["code"] for row in rows
    }

    required_codes = {
        check["nist_code"]
        for check in payload["checks"]
    }

    require(
        required_codes <= known_codes,
        "Dataset contains unknown NIST codes",
    )

    CONTEXT["payload"] = payload

    return {
        "subcategory_count": len(rows),
        "functions": dict(functions),
        "dataset_checks": len(payload["checks"]),
    }


@step("4. FastAPI server health")
def check_health():

    body = get_json("/health")

    require(
        body.get("status") == "ok",
        "Backend health check failed",
    )

    require(
        body.get("app_name") == settings.APP_NAME,
        "Application name mismatch",
    )

    require(
        body.get("version") == settings.APP_VERSION,
        "Application version mismatch",
    )

    return body


@step("5. Swagger and OpenAPI documentation")
def check_openapi():

    schema = get_json("/openapi.json")

    require(
        schema.get("openapi", "").startswith("3."),
        "Invalid OpenAPI version",
    )

    expected = {
        "/": ("get", {"200"}),
        "/health": ("get", {"200"}),
        "/api/v1/ingest": (
            "post",
            {"201", "400", "409", "422", "500"},
        ),
        "/api/v1/pillars": ("get", {"200"}),
        "/api/v1/findings": ("get", {"200", "422"}),
    }

    paths = schema.get("paths", {})

    for path, (method, responses) in expected.items():

        require(
            method in paths.get(path, {}),
            f"Missing documented operation: {path}",
        )

        documented = set(
            paths[path][method].get("responses", {})
        )

        require(
            responses <= documented,
            f"Missing response definitions: {path}",
        )

    components = schema.get(
        "components", {}
    ).get("schemas", {})

    required_schemas = {
        "HealthResponse",
        "RawCheckInput",
        "IngestRequest",
        "IngestResponse",
        "PillarSummary",
        "FindingOut",
        "FindingsPage",
        "AssetType",
        "CheckStatus",
    }

    require(
        required_schemas <= components.keys(),
        "Missing required OpenAPI schemas",
    )

    request_schema = paths[
        "/api/v1/ingest"
    ]["post"]["requestBody"]["content"][
        "application/json"
    ]["schema"]

    require(
        request_schema.get("$ref")
        == "#/components/schemas/IngestRequest",
        "Incorrect ingestion request schema",
    )

    docs = httpx.get(
        BASE_URL + "/docs",
        timeout=10,
        trust_env=False,
    )

    require(
        docs.status_code == 200
        and "SwaggerUIBundle" in docs.text,
        "Swagger UI unavailable",
    )

    return {
        "openapi_version": schema["openapi"],
        "documented_paths": sorted(paths),
        "schema_count": len(components),
        "swagger_status": docs.status_code,
    }


@step("6. End-to-end scanner ingestion")
def check_ingestion():

    payload = CONTEXT["payload"]

    # Identify this specific validation run.
    payload["source"] = (
        "week1_validation_" + uuid4().hex
    )

    response = httpx.post(
        BASE_URL + "/api/v1/ingest",
        json=payload,
        timeout=15,
        trust_env=False,
    )

    require(
        response.status_code == 201,
        f"Ingestion returned HTTP {response.status_code}",
    )

    body = response.json()

    require(
        body.get("status") == "ingested",
        "Unexpected ingestion status",
    )

    require(
        body.get("raw_check_count")
        == len(payload["checks"]),
        "Accepted check count mismatch",
    )

    require(
        isinstance(body.get("scan_id"), int)
        and body["scan_id"] > 0,
        "Invalid scan identifier",
    )

    CONTEXT["scan_id"] = body["scan_id"]

    return body


@step("7. PostgreSQL persistence integrity")
def check_persistence():

    scan_id = CONTEXT["scan_id"]
    payload = CONTEXT["payload"]

    scans = query("""
        SELECT source, raw_check_count
        FROM scan_history
        WHERE id = :scan_id
    """, {"scan_id": scan_id})

    require(
        len(scans) == 1,
        "Ingested scan missing from PostgreSQL",
    )

    require(
        scans[0]["source"] == payload["source"],
        "Scan source mismatch",
    )

    require(
        scans[0]["raw_check_count"]
        == len(payload["checks"]),
        "Stored scan count mismatch",
    )

    rows = query("""
        SELECT
            a.external_id AS asset_external_id,
            a.name AS asset_name,
            a.asset_type,
            a.source_system,
            n.code AS nist_code,
            r.status,
            r.details
        FROM raw_checks r
        JOIN assets a ON a.id = r.asset_id
        JOIN nist_subcategories n
            ON n.id = r.subcategory_id
        WHERE r.scan_id = :scan_id
    """, {"scan_id": scan_id})

    fields = (
        "asset_external_id",
        "asset_name",
        "asset_type",
        "source_system",
        "nist_code",
        "status",
        "details",
    )

    def signature(record):
        return tuple(
            record.get(field) for field in fields
        )

    expected = Counter(
        signature(check)
        for check in payload["checks"]
    )

    actual = Counter(
        signature(row) for row in rows
    )

    require(
        actual == expected,
        "Stored checks differ from submitted payload",
    )

    return {
        "scan_id": scan_id,
        "persisted_checks": len(rows),
        "unique_assets": len({
            (
                row["source_system"],
                row["asset_external_id"],
            )
            for row in rows
        }),
        "status_distribution": dict(Counter(
            row["status"] for row in rows
        )),
    }


def current_findings():
    """Independently calculate latest findings."""

    rows = query("""
        SELECT
            r.id,
            r.asset_id,
            r.subcategory_id,
            r.status,
            r.details,
            r.checked_at,
            a.external_id AS asset_external_id,
            a.name AS asset_name,
            a.asset_type,
            n.code AS nist_code,
            n.function AS nist_function
        FROM raw_checks r
        JOIN assets a ON a.id = r.asset_id
        JOIN nist_subcategories n
            ON n.id = r.subcategory_id
        ORDER BY r.checked_at DESC, r.id DESC
    """)

    latest = {}

    for row in rows:

        key = (
            row["asset_id"],
            row["subcategory_id"],
        )

        latest.setdefault(key, row)

    return list(latest.values())


@step("8. Pillar aggregation accuracy")
def check_pillars():

    groups = defaultdict(Counter)

    for row in current_findings():
        groups[row["nist_function"]][row["status"]] += 1

    expected = {}

    for function, counts in groups.items():

        scoreable = counts["pass"] + counts["fail"]

        expected[function] = {
            "function": function,
            "pass_count": counts["pass"],
            "fail_count": counts["fail"],
            "not_applicable_count": counts["not_applicable"],
            "error_count": counts["error"],
            "total": sum(counts.values()),
            "pass_rate": (
                round(counts["pass"] / scoreable * 100, 1)
                if scoreable else 0.0
            ),
        }

    response = get_json("/api/v1/pillars")

    actual = {
        item["function"]: item
        for item in response
    }

    require(
        len(response) == len(actual),
        "Duplicate pillar summaries",
    )

    require(
        set(actual) == EXPECTED_FUNCTIONS,
        "Incomplete pillar coverage",
    )

    require(
        actual == expected,
        "Pillar aggregation differs from database",
    )

    return {
        "pillar_count": len(actual),
        "current_checks": sum(
            item["total"] for item in response
        ),
        "pillars": response,
    }


@step("9. Findings, filtering and pagination")
def check_findings():

    rows = current_findings()

    require(
        bool(rows),
        "No current findings available",
    )

    fields = (
        "id",
        "asset_name",
        "asset_external_id",
        "asset_type",
        "nist_code",
        "nist_function",
        "status",
        "details",
        "checked_at",
    )

    def compare_page(params, expected):

        limit = params.get("limit", 50)
        offset = params.get("offset", 0)

        body = get_json(
            "/api/v1/findings", params=params
        )

        require(
            body["total"] == len(expected),
            "Findings total mismatch",
        )

        require(
            body["limit"] == limit
            and body["offset"] == offset,
            "Pagination metadata mismatch",
        )

        expected_page = []

        for row in expected[offset:offset + limit]:

            item = {
                field: row[field]
                for field in fields
            }

            item["checked_at"] = (
                item["checked_at"].isoformat()
            )

            expected_page.append(item)

        actual_page = body["results"]

        # Normalize timestamp formatting.
        for item in actual_page:
            item["checked_at"] = (
                datetime.fromisoformat(
                    item["checked_at"]
                ).isoformat()
            )

        require(
            actual_page == expected_page,
            "Findings content or ordering mismatch",
        )

    compare_page({"limit": 500}, rows)

    failed = [
        row for row in rows
        if row["status"] == "fail"
    ]

    require(bool(failed), "Expected failed findings")

    compare_page({"status": "fail"}, failed)

    protected = [
        row for row in rows
        if row["nist_function"] == "Protect"
    ]

    compare_page({"function": "Protect"}, protected)

    asset_id = rows[0]["asset_external_id"]

    compare_page(
        {"asset_external_id": asset_id},
        [
            row for row in rows
            if row["asset_external_id"] == asset_id
        ],
    )

    compare_page({"limit": 2, "offset": 0}, rows)
    compare_page({"limit": 2, "offset": 2}, rows)

    compare_page(
        {"limit": 2, "offset": len(rows)},
        rows,
    )

    compare_page(
        {"status": "fail", "function": "Protect"},
        [
            row for row in failed
            if row["nist_function"] == "Protect"
        ],
    )

    return {
        "current_findings": len(rows),
        "failed_findings": len(failed),
        "filters_validated": [
            "status",
            "function",
            "asset_external_id",
            "combined_filters",
        ],
        "pagination_validated": True,
    }


def main():

    RESULTS.clear()
    CONTEXT.clear()

    started = datetime.now(timezone.utc)

    print("=" * 60)
    print("GOVERNX - WEEK 1 INTEGRATION VALIDATION")
    print("=" * 60)
    print("Started:", started.isoformat())

    checks = [
        check_database,
        check_migrations,
        check_nist_matrix,
        check_health,
        check_openapi,
        check_ingestion,
        check_persistence,
        check_pillars,
        check_findings,
    ]

    # Stop on failure to avoid misleading dependent results.
    for check in checks:
        if not check():
            break

    passed = sum(
        result["passed"] for result in RESULTS
    )

    overall = (
        passed == len(checks)
        and len(RESULTS) == len(checks)
    )

    report = {
        "project": "GovernX",
        "milestone": "Day 7 - Week 1 Sync",
        "started_at": started.isoformat(),
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "scanner_mode": "synthetic",
        "real_aws_scanner_integrated": False,
        "overall_result": "PASS" if overall else "FAIL",
        "total_steps": len(checks),
        "passed_steps": passed,
        "failed_steps": len(RESULTS) - passed,
        "skipped_steps": len(checks) - len(RESULTS),
        "steps": RESULTS,
    }

    REPORT_PATH.parent.mkdir(
        parents=True, exist_ok=True
    )

    REPORT_PATH.write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8",
    )

    print("\n" + "=" * 60)
    print(f"PASSED: {passed}/{len(checks)}")
    print("OVERALL:", report["overall_result"])
    print("Report:", REPORT_PATH)
    print("=" * 60)

    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
