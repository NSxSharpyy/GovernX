"""Day 5 dashboard API tests."""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.session import create_database_engine, get_db
from app.main import app
from app.models.models import NISTSubcategory, RawCheck
from app.services.queries import latest_raw_check_ids


PILLARS_URL = "/api/v1/pillars"
FINDINGS_URL = "/api/v1/findings"
INGEST_URL = "/api/v1/ingest"


# ==========================================================
# Test database and API client
# ==========================================================


@pytest.fixture
def dashboard_env():
    """Provide an isolated database and dashboard API client."""

    engine = create_database_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    TestSession = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    with TestSession() as db:
        db.add_all([
            NISTSubcategory(
                code="PR.AC-01",
                function="Protect",
                category="IAM",
                description="Access control test",
                target_tier=3,
            ),
            NISTSubcategory(
                code="PR.DS-01",
                function="Protect",
                category="Data",
                description="Data security test",
                target_tier=3,
            ),
            NISTSubcategory(
                code="DE.CM-01",
                function="Detect",
                category="Monitoring",
                description="Monitoring test",
                target_tier=3,
            ),
        ])
        db.commit()

    def override_get_db():
        with TestSession() as db:
            yield db

    previous_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            yield client, TestSession
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)
        engine.dispose()


@pytest.fixture
def client(dashboard_env):
    return dashboard_env[0]


# ==========================================================
# Test helpers
# ==========================================================


def check(asset_id, code, status):
    """Build a valid scanner check."""

    return {
        "asset_external_id": asset_id,
        "asset_name": asset_id,
        "asset_type": "aws_ec2",
        "source_system": "aws",
        "nist_code": code,
        "status": status,
    }


def ingest(client, checks):
    """Submit checks through the real ingestion endpoint."""

    response = client.post(
        INGEST_URL,
        json={
            "source": "aws_scanner",
            "checks": checks,
        },
    )

    assert response.status_code == 201, response.text

    return response.json()


def pillars(client):
    """Return pillar summaries indexed by function."""

    response = client.get(PILLARS_URL)
    assert response.status_code == 200

    return {
        item["function"]: item
        for item in response.json()
    }


def findings(client, **params):
    """Return a successful findings response."""

    response = client.get(
        FINDINGS_URL,
        params=params,
    )

    assert response.status_code == 200, response.text

    return response.json()


# ==========================================================
# Pillar aggregation tests
# ==========================================================


def test_pillars_empty(client):
    assert pillars(client) == {}


def test_pillars_aggregation(client):
    ingest(client, [
        check("i-1", "PR.AC-01", "fail"),
        check("i-2", "PR.DS-01", "pass"),
        check("i-3", "DE.CM-01", "pass"),
    ])

    body = pillars(client)

    assert body["Protect"]["pass_count"] == 1
    assert body["Protect"]["fail_count"] == 1
    assert body["Protect"]["total"] == 2
    assert body["Protect"]["pass_rate"] == 50.0

    assert body["Detect"]["pass_count"] == 1
    assert body["Detect"]["total"] == 1
    assert body["Detect"]["pass_rate"] == 100.0


def test_pillars_excludes_na_and_error(client):
    ingest(client, [
        check("i-1", "PR.AC-01", "pass"),
        check("i-2", "PR.DS-01", "not_applicable"),
        check("i-3", "PR.AC-01", "error"),
    ])

    protect = pillars(client)["Protect"]

    assert protect["pass_count"] == 1
    assert protect["not_applicable_count"] == 1
    assert protect["error_count"] == 1
    assert protect["total"] == 3
    assert protect["pass_rate"] == 100.0


def test_pillars_no_scoreable_checks(client):
    ingest(client, [
        check("i-1", "PR.AC-01", "not_applicable"),
        check("i-2", "PR.DS-01", "error"),
    ])

    protect = pillars(client)["Protect"]

    assert protect["total"] == 2
    assert protect["pass_rate"] == 0.0


def test_pillars_latest_scan_only(client):
    ingest(client, [
        check("i-1", "PR.AC-01", "fail"),
    ])

    ingest(client, [
        check("i-1", "PR.AC-01", "pass"),
    ])

    protect = pillars(client)["Protect"]

    assert protect["pass_count"] == 1
    assert protect["fail_count"] == 0
    assert protect["total"] == 1
    assert protect["pass_rate"] == 100.0


# ==========================================================
# Findings tests
# ==========================================================


def test_findings_empty(client):
    assert findings(client) == {
        "total": 0,
        "limit": 50,
        "offset": 0,
        "results": [],
    }


def test_findings_returns_all(client):
    ingest(client, [
        check("i-1", "PR.AC-01", "fail"),
        check("i-2", "PR.DS-01", "pass"),
    ])

    body = findings(client)

    assert body["total"] == 2
    assert len(body["results"]) == 2


def test_findings_status_filter(client):
    ingest(client, [
        check("i-1", "PR.AC-01", "fail"),
        check("i-2", "PR.DS-01", "pass"),
    ])

    body = findings(client, status="fail")

    assert body["total"] == 1
    assert body["results"][0]["status"] == "fail"


def test_findings_function_filter(client):
    ingest(client, [
        check("i-1", "PR.AC-01", "fail"),
        check("i-2", "DE.CM-01", "fail"),
    ])

    body = findings(client, function="Detect")

    assert body["total"] == 1
    assert body["results"][0]["nist_function"] == "Detect"


def test_findings_asset_filter(client):
    ingest(client, [
        check("i-1", "PR.AC-01", "fail"),
        check("i-2", "PR.DS-01", "fail"),
    ])

    body = findings(client, asset_external_id="i-1")

    assert body["total"] == 1
    assert body["results"][0]["asset_external_id"] == "i-1"


def test_findings_pagination(client):
    ingest(client, [
        check(f"i-{n}", "PR.AC-01", "fail")
        for n in range(10)
    ])

    page1 = findings(client, limit=4, offset=0)
    page2 = findings(client, limit=4, offset=4)
    page3 = findings(client, limit=4, offset=8)

    assert page1["total"] == 10
    assert page2["total"] == 10
    assert len(page1["results"]) == 4
    assert len(page2["results"]) == 4
    assert len(page3["results"]) == 2

    ids = [
        row["id"]
        for page in (page1, page2, page3)
        for row in page["results"]
    ]

    assert len(ids) == len(set(ids)) == 10


def test_findings_latest_scan_only(client):
    ingest(client, [
        check("i-1", "PR.AC-01", "fail"),
    ])

    ingest(client, [
        check("i-1", "PR.AC-01", "pass"),
    ])

    body = findings(client)

    assert body["total"] == 1
    assert body["results"][0]["status"] == "pass"

    # Historical failures must not appear after filtering.
    assert findings(client, status="fail")["total"] == 0


def test_latest_check_timestamp_tie(dashboard_env):
    client, TestSession = dashboard_env

    ingest(client, [
        check("i-1", "PR.AC-01", "fail"),
    ])

    ingest(client, [
        check("i-1", "PR.AC-01", "pass"),
    ])

    # Force identical timestamps to test deterministic selection.
    with TestSession() as db:
        rows = db.scalars(
            select(RawCheck).order_by(RawCheck.id)
        ).all()

        assert len(rows) == 2

        for row in rows:
            row.checked_at = datetime(2026, 1, 1)

        expected_id = rows[-1].id
        db.commit()

        assert latest_raw_check_ids(db) == [expected_id]

    body = findings(client)

    assert body["total"] == 1
    assert body["results"][0]["id"] == expected_id
    assert body["results"][0]["status"] == "pass"

    protect = pillars(client)["Protect"]

    assert protect["total"] == 1
    assert protect["pass_count"] == 1


# ==========================================================
# Query parameter validation
# ==========================================================


def test_invalid_status_rejected(client):
    response = client.get(
        FINDINGS_URL,
        params={"status": "invalid"},
    )

    assert response.status_code == 422


def test_excessive_limit_rejected(client):
    response = client.get(
        FINDINGS_URL,
        params={"limit": 99999},
    )

    assert response.status_code == 422


def test_negative_offset_rejected(client):
    response = client.get(
        FINDINGS_URL,
        params={"offset": -5},
    )

    assert response.status_code == 422
