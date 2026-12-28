"""Day 9 historical snapshot API integration tests."""

from datetime import datetime, timezone

import pytest

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.session import create_database_engine, get_db
from app.main import app
from app.models.models import (
    NISTSubcategory,
    RawCheck,
    RiskMetric,
    ScanHistory,
)

HISTORY_URL = "/api/v1/history"
INGEST_URL = "/api/v1/ingest"

# ==========================================================
# Isolated test database
# ==========================================================

@pytest.fixture
def history_env():
    """Create an isolated database for each test."""

    engine = create_database_engine(
        "sqlite:///:memory:"
    )

    Base.metadata.create_all(engine)

    TestSession = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    with TestSession() as db:
        db.add(
            NISTSubcategory(
                code="PR.AA-01",
                function="Protect",
                category="Identity Management",
                description="Historical snapshot test control.",
                target_tier=3,
            )
        )
        db.commit()

    def override_get_db():
        with TestSession() as db:
            yield db

    previous_overrides = dict(
        app.dependency_overrides
    )

    app.dependency_overrides[get_db] = (
        override_get_db
    )

    try:
        with TestClient(app) as client:
            yield client, TestSession

    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(
            previous_overrides
        )

        engine.dispose()

# ==========================================================
# Test helpers
# ==========================================================

def ingest(client, check_status="pass"):
    """Ingest one scan through the real Day 8 API."""

    response = client.post(
        INGEST_URL,
        json={
            "source": "aws_scanner",
            "checks": [
                {
                    "asset_external_id": "i-history-001",
                    "asset_name": "history-test-server",
                    "asset_type": "aws_ec2",
                    "source_system": "aws",
                    "nist_code": "PR.AA-01",
                    "status": check_status,
                }
            ],
        },
    )

    assert response.status_code == 201, response.text

    return response.json()

def get_history(client, **params):
    """Retrieve and validate a successful history response."""

    response = client.get(
        HISTORY_URL,
        params=params,
    )

    assert response.status_code == 200, response.text

    return response.json()

def insert_snapshot(
    TestSession,
    received_at,
    maturity_tier=2.0,
    include_metric=True,
    ale=None,
    var=None,
):
    """Insert a snapshot with a controlled timestamp."""

    with TestSession() as db:
        scan = ScanHistory(
            source="aws_scanner",
            received_at=received_at,
            raw_check_count=1,
        )

        db.add(scan)
        db.flush()

        scan_id = scan.id

        if include_metric:
            db.add(
                RiskMetric(
                    scan_id=scan_id,
                    overall_maturity_tier=maturity_tier,
                    annualized_loss_expectancy=ale,
                    value_at_risk=var,
                )
            )

        db.commit()

        return scan_id

# ==========================================================
# Core history behaviour
# ==========================================================

def test_history_empty_initially(history_env):
    client, _ = history_env

    body = get_history(client)

    assert body == {
        "total": 0,
        "limit": 100,
        "offset": 0,
        "results": [],
    }

def test_history_returns_every_scan(history_env):
    client, _ = history_env

    scans = [
        ingest(client, "fail"),
        ingest(client, "pass"),
        ingest(client, "fail"),
    ]

    body = get_history(client)

    assert body["total"] == 3
    assert len(body["results"]) == 3

    assert [
        row["scan_id"]
        for row in body["results"]
    ] == [
        scan["scan_id"]
        for scan in scans
    ]

def test_history_preserves_stored_maturity(history_env):
    client, _ = history_env

    first = ingest(client, "fail")
    second = ingest(client, "pass")
    third = ingest(client, "fail")

    body = get_history(client)

    assert [
        row["maturity_tier"]
        for row in body["results"]
    ] == [
        first["maturity_tier"],
        second["maturity_tier"],
        third["maturity_tier"],
    ]

def test_history_pass_maturity_tier(history_env):
    client, _ = history_env

    scan = ingest(client, "pass")

    result = get_history(client)["results"][0]

    assert result["scan_id"] == scan["scan_id"]
    assert result["maturity_tier"] == 3.0
    assert result["raw_check_count"] == 1
    assert result["source"] == "aws_scanner"

def test_history_chronological_order(history_env):
    client, TestSession = history_env

    late_id = insert_snapshot(
        TestSession,
        datetime(2026, 1, 3),
    )

    early_id = insert_snapshot(
        TestSession,
        datetime(2026, 1, 1),
    )

    middle_id = insert_snapshot(
        TestSession,
        datetime(2026, 1, 2),
    )

    results = get_history(client)["results"]

    assert [
        row["scan_id"]
        for row in results
    ] == [
        early_id,
        middle_id,
        late_id,
    ]

def test_history_identical_timestamp_order(history_env):
    client, TestSession = history_env

    timestamp = datetime(2026, 1, 1)

    ids = [
        insert_snapshot(TestSession, timestamp)
        for _ in range(3)
    ]

    results = get_history(client)["results"]

    assert [
        row["scan_id"]
        for row in results
    ] == sorted(ids)

# ==========================================================
# Pagination
# ==========================================================

def test_history_limit_respected(history_env):
    client, _ = history_env

    for _ in range(5):
        ingest(client)

    body = get_history(client, limit=2)

    assert body["total"] == 5
    assert body["limit"] == 2
    assert len(body["results"]) == 2

def test_history_offset_respected(history_env):
    client, _ = history_env

    scans = [
        ingest(client)
        for _ in range(5)
    ]

    body = get_history(
        client,
        limit=2,
        offset=2,
    )

    assert body["total"] == 5
    assert body["offset"] == 2

    assert [
        row["scan_id"]
        for row in body["results"]
    ] == [
        scans[2]["scan_id"],
        scans[3]["scan_id"],
    ]

def test_history_offset_beyond_total(history_env):
    client, _ = history_env

    ingest(client)

    body = get_history(client, offset=100)

    assert body["total"] == 1
    assert body["results"] == []

def test_history_pages_preserve_all_scans(history_env):
    client, _ = history_env

    scans = [
        ingest(client)
        for _ in range(5)
    ]

    collected = []

    for offset in (0, 2, 4):
        body = get_history(
            client,
            limit=2,
            offset=offset,
        )

        assert body["total"] == 5

        collected.extend(
            row["scan_id"]
            for row in body["results"]
        )

    assert collected == [
        scan["scan_id"]
        for scan in scans
    ]

# ==========================================================
# Date range filtering
# ==========================================================

@pytest.fixture
def dated_history(history_env):
    client, TestSession = history_env

    ids = [
        insert_snapshot(
            TestSession,
            datetime(2026, 1, day, 12, 0),
        )
        for day in (1, 2, 3)
    ]

    return client, ids

def test_history_since_filter(dated_history):
    client, ids = dated_history

    body = get_history(
        client,
        since="2026-01-02T12:00:00",
    )

    assert body["total"] == 2

    assert [
        row["scan_id"]
        for row in body["results"]
    ] == ids[1:]

def test_history_until_filter(dated_history):
    client, ids = dated_history

    body = get_history(
        client,
        until="2026-01-02T12:00:00",
    )

    assert body["total"] == 2

    assert [
        row["scan_id"]
        for row in body["results"]
    ] == ids[:2]

def test_history_combined_date_range(dated_history):
    client, ids = dated_history

    body = get_history(
        client,
        since="2026-01-02T00:00:00",
        until="2026-01-02T23:59:59",
    )

    assert body["total"] == 1
    assert body["results"][0]["scan_id"] == ids[1]

def test_history_equal_date_boundaries(dated_history):
    client, ids = dated_history

    timestamp = "2026-01-02T12:00:00"

    body = get_history(
        client,
        since=timestamp,
        until=timestamp,
    )

    assert body["total"] == 1
    assert body["results"][0]["scan_id"] == ids[1]

def test_history_date_only_since(dated_history):
    client, ids = dated_history

    body = get_history(
        client,
        since="2026-01-02",
    )

    assert body["total"] == 2

    assert [
        row["scan_id"]
        for row in body["results"]
    ] == ids[1:]

def test_history_future_date_filter(dated_history):
    client, _ = dated_history

    body = get_history(
        client,
        since="2099-01-01T00:00:00",
    )

    assert body["total"] == 0
    assert body["results"] == []

def test_history_filtered_total_before_pagination(
    dated_history,
):
    client, ids = dated_history

    body = get_history(
        client,
        since="2026-01-02T00:00:00",
        limit=1,
    )

    assert body["total"] == 2
    assert len(body["results"]) == 1
    assert body["results"][0]["scan_id"] == ids[1]

# ==========================================================
# Timezone handling
# ==========================================================

def test_history_timezone_offset_filter(dated_history):
    client, ids = dated_history

    body = get_history(
        client,
        since="2026-01-02T17:30:00+05:30",
        until="2026-01-02T07:00:00-05:00",
    )

    assert body["total"] == 1
    assert body["results"][0]["scan_id"] == ids[1]

def test_history_response_explicit_utc(dated_history):
    client, _ = dated_history

    results = get_history(client)["results"]

    for row in results:
        timestamp = datetime.fromisoformat(
            row["received_at"].replace(
                "Z", "+00:00"
            )
        )

        assert timestamp.tzinfo is not None
        assert timestamp.utcoffset() == (
            timezone.utc.utcoffset(timestamp)
        )

# ==========================================================
# Legacy and financial risk metrics
# ==========================================================

def test_history_preserves_legacy_scan(history_env):
    client, TestSession = history_env

    scan_id = insert_snapshot(
        TestSession,
        datetime(2026, 1, 1),
        include_metric=False,
    )

    body = get_history(client)

    assert body["total"] == 1

    row = body["results"][0]

    assert row["scan_id"] == scan_id
    assert row["maturity_tier"] is None
    assert row["annualized_loss_expectancy"] is None
    assert row["value_at_risk"] is None

def test_history_financial_metrics(history_env):
    client, TestSession = history_env

    insert_snapshot(
        TestSession,
        datetime(2026, 1, 1),
        maturity_tier=2.5,
        ale=15000.0,
        var=50000.0,
    )

    row = get_history(client)["results"][0]

    assert row["maturity_tier"] == 2.5
    assert row["annualized_loss_expectancy"] == 15000.0
    assert row["value_at_risk"] == 50000.0

def test_history_nullable_financial_metrics(history_env):
    client, _ = history_env

    ingest(client)

    row = get_history(client)["results"][0]

    assert row["annualized_loss_expectancy"] is None
    assert row["value_at_risk"] is None

def test_history_nullable_maturity_metric(history_env):
    client, TestSession = history_env

    insert_snapshot(
        TestSession,
        datetime(2026, 1, 1),
        maturity_tier=None,
    )

    row = get_history(client)["results"][0]

    assert row["maturity_tier"] is None

# ==========================================================
# Invalid query parameters
# ==========================================================

@pytest.mark.parametrize(
    "params",
    [
        {"since": "not-a-date"},
        {"until": "not-a-date"},
        {"limit": 0},
        {"limit": -1},
        {"limit": 1001},
        {"limit": "invalid"},
        {"offset": -1},
        {"offset": "invalid"},
        {
            "since": "2026-01-03T00:00:00",
            "until": "2026-01-01T00:00:00",
        },
    ],
)
def test_history_invalid_parameters(
    history_env,
    params,
):
    client, _ = history_env

    response = client.get(
        HISTORY_URL,
        params=params,
    )

    assert response.status_code == 422

# ==========================================================
# Read-only behaviour
# ==========================================================

def test_history_does_not_modify_database(history_env):
    client, TestSession = history_env

    ingest(client, "fail")
    ingest(client, "pass")

    def snapshot():
        with TestSession() as db:
            scans = db.scalars(
                select(ScanHistory)
                .order_by(ScanHistory.id)
            ).all()

            metrics = db.scalars(
                select(RiskMetric)
                .order_by(RiskMetric.id)
            ).all()

            return {
                "scans": [
                    (
                        row.id,
                        row.source,
                        row.received_at,
                        row.raw_check_count,
                    )
                    for row in scans
                ],
                "metrics": [
                    (
                        row.id,
                        row.scan_id,
                        row.overall_maturity_tier,
                        row.annualized_loss_expectancy,
                        row.value_at_risk,
                        row.computed_at,
                    )
                    for row in metrics
                ],
                "raw_check_count": db.scalar(
                    select(func.count(RawCheck.id))
                ),
            }

    before = snapshot()

    get_history(client)
    get_history(client, limit=1)
    get_history(client, offset=1)

    after = snapshot()

    assert before == after
