"""Day 10 configuration drift unit and integration tests."""

from datetime import datetime, timedelta
from itertools import product
from unittest.mock import patch

import pytest

from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.session import (
    create_database_engine,
    get_db,
)
from app.main import app
from app.models.models import (
    Asset,
    CheckStatus,
    NISTSubcategory,
    RawCheck,
    ScanHistory,
)
from app.models.schemas import (
    DriftEvent,
    DriftResponse,
)
from app.services.drift_detector import (
    ScanNotFoundError,
    classify_transition,
    detect_drift,
    get_previous_scan,
)


API_PREFIX = "/api/v1"

BASE_TIME = datetime(
    2026, 1, 1, 10, 0, 0
)


# ==========================================================
# Test fixtures
# ==========================================================


@pytest.fixture
def drift_env():
    """Create an isolated database and API client."""

    engine = create_database_engine(
        "sqlite:///:memory:"
    )

    Base.metadata.create_all(bind=engine)

    testing_session = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    previous_overrides = dict(
        app.dependency_overrides
    )

    def override_get_db():

        with testing_session() as db:

            try:
                yield db

            except Exception:
                db.rollback()
                raise

    try:

        with testing_session() as db:

            db.add_all([
                NISTSubcategory(
                    code="PR.AA-01",
                    function="Protect",
                    category="Identity Management",
                    description="Test identity control",
                    target_tier=3,
                ),
                NISTSubcategory(
                    code="DE.CM-01",
                    function="Detect",
                    category="Continuous Monitoring",
                    description="Test monitoring control",
                    target_tier=3,
                ),
            ])

            db.commit()

        app.dependency_overrides[
            get_db
        ] = override_get_db

        with TestClient(app) as client:

            yield client, testing_session

    finally:

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            previous_overrides
        )

        engine.dispose()


# ==========================================================
# Test helpers
# ==========================================================


def make_check(
    status="pass",
    asset_external_id="i-drift-001",
    nist_code="PR.AA-01",
):
    """Create a valid ingestion check."""

    return {
        "asset_external_id": asset_external_id,
        "asset_name": (
            f"Drift Server {asset_external_id}"
        ),
        "asset_type": "aws_ec2",
        "source_system": "aws",
        "nist_code": nist_code,
        "status": status,
        "details": "Synthetic drift test",
    }


def ingest_scan(
    client,
    checks,
    source="aws_scanner",
):
    """Ingest a scan through the real API."""

    response = client.post(
        f"{API_PREFIX}/ingest",
        json={
            "source": source,
            "checks": checks,
        },
    )

    assert response.status_code == 201, (
        response.text
    )

    return response.json()["scan_id"]


def fetch_drift(client, scan_id):
    """Retrieve drift through the real API."""

    response = client.get(
        f"{API_PREFIX}/drift/{scan_id}"
    )

    assert response.status_code == 200, (
        response.text
    )

    return response.json()


def valid_event():
    """Return a valid drift event dictionary."""

    return {
        "asset_id": 1,
        "asset_name": "Drift Test Server",
        "nist_code": "PR.AA-01",
        "nist_function": "Protect",
        "previous_status": "pass",
        "current_status": "fail",
        "drift_type": "newly_failed",
    }


def valid_response():
    """Return a valid drift response dictionary."""

    return {
        "scan_id": 2,
        "total_changes": 1,
        "newly_failed_count": 1,
        "events": [valid_event()],
    }


# ==========================================================
# Transition classification tests
# ==========================================================


EXPECTED_TRANSITIONS = {
    ("pass", "pass"): None,
    ("pass", "fail"): "newly_failed",
    ("pass", "not_applicable"): "changed",
    ("pass", "error"): "changed",

    ("fail", "pass"): "improved",
    ("fail", "fail"): None,
    ("fail", "not_applicable"): "changed",
    ("fail", "error"): "changed",

    ("not_applicable", "pass"): "changed",
    ("not_applicable", "fail"): "changed",
    ("not_applicable", "not_applicable"): None,
    ("not_applicable", "error"): "changed",

    ("error", "pass"): "changed",
    ("error", "fail"): "changed",
    ("error", "not_applicable"): "changed",
    ("error", "error"): None,
}


@pytest.mark.parametrize(
    "previous,current",
    list(product(CheckStatus, repeat=2)),
)
def test_classify_all_status_transitions(
    previous,
    current,
):

    expected = EXPECTED_TRANSITIONS[
        (previous.value, current.value)
    ]

    assert classify_transition(
        previous,
        current,
    ) == expected


@pytest.mark.parametrize(
    "previous,current",
    list(product(CheckStatus, repeat=2)),
)
def test_schema_and_service_classification_agree(
    previous,
    current,
):

    classification = classify_transition(
        previous,
        current,
    )

    payload = {
        **valid_event(),
        "previous_status": previous.value,
        "current_status": current.value,
        "drift_type": (
            classification or "changed"
        ),
    }

    if classification is None:

        with pytest.raises(ValidationError):
            DriftEvent.model_validate(payload)

    else:

        event = DriftEvent.model_validate(
            payload
        )

        assert event.drift_type == classification


# ==========================================================
# Core API integration tests
# ==========================================================


def test_first_scan_has_no_drift(drift_env):

    client, _ = drift_env

    scan_id = ingest_scan(
        client,
        [make_check("pass")],
    )

    result = fetch_drift(
        client,
        scan_id,
    )

    assert result == {
        "scan_id": scan_id,
        "total_changes": 0,
        "newly_failed_count": 0,
        "events": [],
    }


def test_newly_failed_control(drift_env):

    client, _ = drift_env

    ingest_scan(
        client,
        [make_check("pass")],
    )

    scan_id = ingest_scan(
        client,
        [make_check("fail")],
    )

    result = fetch_drift(
        client,
        scan_id,
    )

    assert result["scan_id"] == scan_id
    assert result["total_changes"] == 1
    assert result["newly_failed_count"] == 1

    event = result["events"][0]

    assert event["asset_id"] > 0
    assert event["asset_name"] == (
        "Drift Server i-drift-001"
    )
    assert event["nist_code"] == "PR.AA-01"
    assert event["nist_function"] == "Protect"
    assert event["previous_status"] == "pass"
    assert event["current_status"] == "fail"
    assert event["drift_type"] == "newly_failed"


def test_improved_control(drift_env):

    client, _ = drift_env

    ingest_scan(
        client,
        [make_check("fail")],
    )

    scan_id = ingest_scan(
        client,
        [make_check("pass")],
    )

    result = fetch_drift(
        client,
        scan_id,
    )

    assert result["total_changes"] == 1
    assert result["newly_failed_count"] == 0

    event = result["events"][0]

    assert event["previous_status"] == "fail"
    assert event["current_status"] == "pass"
    assert event["drift_type"] == "improved"


@pytest.mark.parametrize(
    "status",
    ["pass", "fail", "not_applicable", "error"],
)
def test_unchanged_control(
    drift_env,
    status,
):

    client, _ = drift_env

    ingest_scan(
        client,
        [make_check(status)],
    )

    scan_id = ingest_scan(
        client,
        [make_check(status)],
    )

    result = fetch_drift(
        client,
        scan_id,
    )

    assert result["total_changes"] == 0
    assert result["newly_failed_count"] == 0
    assert result["events"] == []


def test_new_control_is_not_drift(drift_env):

    client, _ = drift_env

    ingest_scan(
        client,
        [make_check("pass")],
    )

    scan_id = ingest_scan(
        client,
        [
            make_check("pass"),
            make_check(
                "fail",
                nist_code="DE.CM-01",
            ),
        ],
    )

    result = fetch_drift(
        client,
        scan_id,
    )

    assert result["total_changes"] == 0
    assert result["newly_failed_count"] == 0


def test_new_asset_is_not_drift(drift_env):

    client, _ = drift_env

    ingest_scan(
        client,
        [make_check("pass")],
    )

    scan_id = ingest_scan(
        client,
        [
            make_check("pass"),
            make_check(
                "fail",
                asset_external_id="i-drift-002",
            ),
        ],
    )

    result = fetch_drift(
        client,
        scan_id,
    )

    assert result["total_changes"] == 0
    assert result["events"] == []


def test_removed_control_is_not_drift(drift_env):

    client, _ = drift_env

    ingest_scan(
        client,
        [
            make_check("pass"),
            make_check(
                "fail",
                nist_code="DE.CM-01",
            ),
        ],
    )

    scan_id = ingest_scan(
        client,
        [make_check("pass")],
    )

    result = fetch_drift(
        client,
        scan_id,
    )

    assert result["total_changes"] == 0


def test_immediate_predecessor_only(drift_env):

    client, _ = drift_env

    first = ingest_scan(
        client,
        [make_check("pass")],
    )

    second = ingest_scan(
        client,
        [make_check("fail")],
    )

    third = ingest_scan(
        client,
        [make_check("fail")],
    )

    assert fetch_drift(
        client, first
    )["total_changes"] == 0

    assert fetch_drift(
        client, second
    )["newly_failed_count"] == 1

    result = fetch_drift(
        client, third
    )

    assert result["total_changes"] == 0
    assert result["newly_failed_count"] == 0


def test_multiple_drift_types(drift_env):

    client, _ = drift_env

    ingest_scan(
        client,
        [
            make_check(
                "pass",
                asset_external_id="i-drift-001",
            ),
            make_check(
                "fail",
                asset_external_id="i-drift-002",
            ),
            make_check(
                "pass",
                asset_external_id="i-drift-003",
            ),
        ],
    )

    scan_id = ingest_scan(
        client,
        [
            make_check(
                "fail",
                asset_external_id="i-drift-001",
            ),
            make_check(
                "pass",
                asset_external_id="i-drift-002",
            ),
            make_check(
                "error",
                asset_external_id="i-drift-003",
            ),
        ],
    )

    result = fetch_drift(
        client,
        scan_id,
    )

    assert result["total_changes"] == 3
    assert result["newly_failed_count"] == 1

    assert {
        event["drift_type"]
        for event in result["events"]
    } == {
        "newly_failed",
        "improved",
        "changed",
    }


def test_multiple_controls_same_asset(drift_env):

    client, _ = drift_env

    ingest_scan(
        client,
        [
            make_check("pass"),
            make_check(
                "fail",
                nist_code="DE.CM-01",
            ),
        ],
    )

    scan_id = ingest_scan(
        client,
        [
            make_check("fail"),
            make_check(
                "pass",
                nist_code="DE.CM-01",
            ),
        ],
    )

    result = fetch_drift(
        client,
        scan_id,
    )

    assert result["total_changes"] == 2
    assert result["newly_failed_count"] == 1

    assert {
        event["nist_code"]
        for event in result["events"]
    } == {
        "PR.AA-01",
        "DE.CM-01",
    }


@pytest.mark.parametrize(
    "previous,current",
    [
        ("pass", "error"),
        ("pass", "not_applicable"),
        ("fail", "error"),
        ("fail", "not_applicable"),
        ("error", "pass"),
        ("error", "fail"),
        ("error", "not_applicable"),
        ("not_applicable", "pass"),
        ("not_applicable", "fail"),
        ("not_applicable", "error"),
    ],
)
def test_other_status_changes(
    drift_env,
    previous,
    current,
):

    client, _ = drift_env

    ingest_scan(
        client,
        [make_check(previous)],
    )

    scan_id = ingest_scan(
        client,
        [make_check(current)],
    )

    result = fetch_drift(
        client,
        scan_id,
    )

    assert result["total_changes"] == 1
    assert result["newly_failed_count"] == 0

    event = result["events"][0]

    assert event["previous_status"] == previous
    assert event["current_status"] == current
    assert event["drift_type"] == "changed"


# ==========================================================
# Direct database service tests
# ==========================================================


def test_service_missing_scan(drift_env):

    _, session_factory = drift_env

    with session_factory() as db:

        with pytest.raises(ScanNotFoundError):

            detect_drift(
                db,
                999999,
            )


def test_first_scan_has_no_predecessor(drift_env):

    client, session_factory = drift_env

    scan_id = ingest_scan(
        client,
        [make_check("pass")],
    )

    with session_factory() as db:

        scan = db.get(
            ScanHistory,
            scan_id,
        )

        assert get_previous_scan(
            db,
            scan,
        ) is None


def test_previous_scan_timestamp_tie(drift_env):

    client, session_factory = drift_env

    first = ingest_scan(
        client,
        [make_check("pass")],
    )

    second = ingest_scan(
        client,
        [make_check("fail")],
    )

    with session_factory() as db:

        first_scan = db.get(
            ScanHistory, first
        )

        second_scan = db.get(
            ScanHistory, second
        )

        first_scan.received_at = BASE_TIME
        second_scan.received_at = BASE_TIME

        db.commit()

        predecessor = get_previous_scan(
            db,
            second_scan,
        )

        assert predecessor.id == first

        events = detect_drift(
            db,
            second,
        )

        assert len(events) == 1

        assert events[0]["drift_type"] == (
            "newly_failed"
        )


def test_timestamp_order_precedes_id_order(
    drift_env,
):

    client, session_factory = drift_env

    first = ingest_scan(
        client,
        [make_check("pass")],
    )

    second = ingest_scan(
        client,
        [make_check("fail")],
    )

    with session_factory() as db:

        first_scan = db.get(
            ScanHistory, first
        )

        second_scan = db.get(
            ScanHistory, second
        )

        first_scan.received_at = (
            BASE_TIME + timedelta(minutes=1)
        )

        second_scan.received_at = BASE_TIME

        db.commit()

        predecessor = get_previous_scan(
            db,
            first_scan,
        )

        assert predecessor.id == second

        events = detect_drift(
            db,
            first,
        )

        assert len(events) == 1

        assert events[0]["drift_type"] == (
            "improved"
        )


def test_service_matches_api_response(drift_env):

    client, session_factory = drift_env

    ingest_scan(
        client,
        [make_check("pass")],
    )

    scan_id = ingest_scan(
        client,
        [make_check("fail")],
    )

    with session_factory() as db:

        events = detect_drift(
            db,
            scan_id,
        )

    result = fetch_drift(
        client,
        scan_id,
    )

    assert result["events"] == events


def test_historical_drift_ignores_future_scans(
    drift_env,
):

    client, _ = drift_env

    ingest_scan(
        client,
        [make_check("pass")],
    )

    historical_scan = ingest_scan(
        client,
        [make_check("fail")],
    )

    before = fetch_drift(
        client,
        historical_scan,
    )

    ingest_scan(
        client,
        [make_check("pass")],
    )

    after = fetch_drift(
        client,
        historical_scan,
    )

    assert before == after
    assert after["newly_failed_count"] == 1


# ==========================================================
# Response schema validation tests
# ==========================================================


def test_valid_response_serialization():

    payload = valid_response()

    response = DriftResponse.model_validate(
        payload
    )

    assert response.model_dump(
        mode="json"
    ) == payload


def test_valid_empty_response():

    response = DriftResponse(
        scan_id=1,
        total_changes=0,
        newly_failed_count=0,
        events=[],
    )

    assert response.events == []


@pytest.mark.parametrize(
    "changes",
    [
        {"asset_id": 0},
        {"asset_id": -1},
        {"asset_id": True},
        {"asset_name": ""},
        {"nist_code": "INVALID"},
        {"nist_function": ""},
        {"previous_status": "unknown"},
        {"current_status": "unknown"},
        {"drift_type": "unknown"},
        {"current_status": "pass"},
        {"drift_type": "improved"},
        {"unexpected": "value"},
    ],
)
def test_invalid_event_schema(changes):

    payload = {
        **valid_event(),
        **changes,
    }

    with pytest.raises(ValidationError):

        DriftEvent.model_validate(
            payload
        )


@pytest.mark.parametrize(
    "changes",
    [
        {"scan_id": 0},
        {"scan_id": -1},
        {"scan_id": "2"},
        {"total_changes": -1},
        {"newly_failed_count": -1},
        {"total_changes": 2},
        {"newly_failed_count": 0},
        {"newly_failed_count": 2},
        {
            "total_changes": 2,
            "newly_failed_count": 2,
            "events": [
                valid_event(),
                valid_event(),
            ],
        },
        {"unexpected": "value"},
    ],
)
def test_invalid_response_schema(changes):

    payload = {
        **valid_response(),
        **changes,
    }

    with pytest.raises(ValidationError):

        DriftResponse.model_validate(
            payload
        )


# ==========================================================
# API security and error-handling tests
# ==========================================================


def test_missing_scan_returns_404(drift_env):

    client, _ = drift_env

    response = client.get(
        f"{API_PREFIX}/drift/999999"
    )

    assert response.status_code == 404

    assert response.json() == {
        "detail": "Requested scan does not exist."
    }


@pytest.mark.parametrize(
    "scan_id",
    [
        "0",
        "-1",
        "abc",
        "1.5",
        "2147483648",
        "999999999999999999999999",
        "SENSITIVE_TEST_INPUT",
    ],
)
def test_invalid_scan_ids_rejected(
    drift_env,
    scan_id,
):

    client, _ = drift_env

    with patch(
        "app.api.drift.detect_drift"
    ) as detector:

        response = client.get(
            f"{API_PREFIX}/drift/{scan_id}"
        )

        assert response.status_code == 422

        detector.assert_not_called()

        assert (
            "SENSITIVE_TEST_INPUT"
            not in response.text
        )

        for error in response.json()["detail"]:

            assert "input" not in error
            assert "ctx" not in error


def test_maximum_scan_id_accepted(drift_env):

    client, _ = drift_env

    response = client.get(
        f"{API_PREFIX}/drift/2147483647"
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "method",
    ["POST", "PUT", "PATCH", "DELETE"],
)
def test_unsupported_http_methods(
    drift_env,
    method,
):

    client, _ = drift_env

    response = client.request(
        method,
        f"{API_PREFIX}/drift/1",
    )

    assert response.status_code == 405


@pytest.mark.parametrize(
    "exception",
    [
        SQLAlchemyError(
            "SENSITIVE_DATABASE_ERROR"
        ),
        RuntimeError(
            "SENSITIVE_INTERNAL_ERROR"
        ),
    ],
)
def test_internal_errors_are_sanitized(
    drift_env,
    exception,
):

    client, _ = drift_env

    with patch(
        "app.api.drift.detect_drift",
        side_effect=exception,
    ):

        response = client.get(
            f"{API_PREFIX}/drift/1"
        )

        assert response.status_code == 500

        assert response.json() == {
            "detail": (
                "Unable to retrieve "
                "configuration drift."
            )
        }

        assert "SENSITIVE_" not in response.text


def test_invalid_service_output_is_rejected(
    drift_env,
):

    client, _ = drift_env

    invalid_event = {
        **valid_event(),
        "drift_type": "improved",
    }

    with patch(
        "app.api.drift.detect_drift",
        return_value=[invalid_event],
    ):

        response = client.get(
            f"{API_PREFIX}/drift/1"
        )

        assert response.status_code == 500

        assert response.json() == {
            "detail": (
                "Unable to retrieve "
                "configuration drift."
            )
        }


# ==========================================================
# Database integrity and repeatability tests
# ==========================================================


def database_snapshot(session_factory):
    """Capture persisted values from all mapped tables."""

    with session_factory() as db:

        snapshot = {}

        for table in Base.metadata.sorted_tables:

            primary_keys = list(
                table.primary_key.columns
            )

            statement = select(table)

            if primary_keys:

                statement = statement.order_by(
                    *primary_keys
                )

            snapshot[table.name] = [
                tuple(row)
                for row in db.execute(
                    statement
                ).all()
            ]

        return snapshot


def test_drift_endpoint_is_read_only(drift_env):

    client, session_factory = drift_env

    ingest_scan(
        client,
        [make_check("pass")],
    )

    scan_id = ingest_scan(
        client,
        [make_check("fail")],
    )

    before = database_snapshot(
        session_factory
    )

    result = fetch_drift(
        client,
        scan_id,
    )

    after = database_snapshot(
        session_factory
    )

    assert result["newly_failed_count"] == 1

    assert before == after


def test_repeated_requests_are_deterministic(
    drift_env,
):

    client, _ = drift_env

    ingest_scan(
        client,
        [
            make_check("pass"),
            make_check(
                "pass",
                nist_code="DE.CM-01",
            ),
        ],
    )

    scan_id = ingest_scan(
        client,
        [
            make_check("fail"),
            make_check(
                "error",
                nist_code="DE.CM-01",
            ),
        ],
    )

    expected = fetch_drift(
        client,
        scan_id,
    )

    for _ in range(5):

        assert fetch_drift(
            client,
            scan_id,
        ) == expected


def test_drift_does_not_create_new_records(
    drift_env,
):

    client, session_factory = drift_env

    ingest_scan(
        client,
        [make_check("pass")],
    )

    scan_id = ingest_scan(
        client,
        [make_check("fail")],
    )

    def counts():

        with session_factory() as db:

            return {
                model.__tablename__: db.scalar(
                    select(func.count()).select_from(
                        model
                    )
                )
                for model in [
                    Asset,
                    RawCheck,
                    ScanHistory,
                    NISTSubcategory,
                ]
            }

    before = counts()

    fetch_drift(
        client,
        scan_id,
    )

    after = counts()

    assert before == after


# ==========================================================
# Advanced duplicate-check resolution tests
# ==========================================================


def add_duplicate_check(
    db,
    original,
    status,
    checked_at,
):
    """Insert another check for the same scan and control."""

    duplicate = RawCheck(
        asset_id=original.asset_id,
        subcategory_id=original.subcategory_id,
        scan_id=original.scan_id,
        status=CheckStatus(status),
        details="Synthetic duplicate check",
        checked_at=checked_at,
    )

    db.add(duplicate)
    db.flush()

    return duplicate


def get_scan_checks(db, scan_id):
    """Return checks in deterministic ID order."""

    return db.scalars(
        select(RawCheck)
        .where(RawCheck.scan_id == scan_id)
        .order_by(RawCheck.id.asc())
    ).all()


def test_duplicate_previous_scan_latest_check_wins(
    drift_env,
):

    client, session_factory = drift_env

    previous = ingest_scan(
        client,
        [make_check("fail")],
    )

    current = ingest_scan(
        client,
        [make_check("fail")],
    )

    with session_factory() as db:

        original = get_scan_checks(
            db, previous
        )[0]

        add_duplicate_check(
            db,
            original,
            "pass",
            original.checked_at + timedelta(seconds=1),
        )

        db.commit()

    result = fetch_drift(client, current)

    assert result["total_changes"] == 1
    assert result["newly_failed_count"] == 1

    assert result["events"][0]["previous_status"] == "pass"
    assert result["events"][0]["current_status"] == "fail"


def test_duplicate_current_scan_latest_check_wins(
    drift_env,
):

    client, session_factory = drift_env

    ingest_scan(
        client,
        [make_check("pass")],
    )

    current = ingest_scan(
        client,
        [make_check("pass")],
    )

    with session_factory() as db:

        original = get_scan_checks(
            db, current
        )[0]

        add_duplicate_check(
            db,
            original,
            "fail",
            original.checked_at + timedelta(seconds=1),
        )

        db.commit()

    result = fetch_drift(client, current)

    assert result["total_changes"] == 1
    assert result["newly_failed_count"] == 1


def test_duplicate_checks_in_both_scans(
    drift_env,
):

    client, session_factory = drift_env

    previous = ingest_scan(
        client,
        [make_check("fail")],
    )

    current = ingest_scan(
        client,
        [make_check("pass")],
    )

    with session_factory() as db:

        previous_check = get_scan_checks(
            db, previous
        )[0]

        current_check = get_scan_checks(
            db, current
        )[0]

        add_duplicate_check(
            db,
            previous_check,
            "pass",
            previous_check.checked_at + timedelta(seconds=1),
        )

        add_duplicate_check(
            db,
            current_check,
            "fail",
            current_check.checked_at + timedelta(seconds=1),
        )

        db.commit()

    result = fetch_drift(client, current)

    assert result["total_changes"] == 1
    assert result["newly_failed_count"] == 1
    assert len(result["events"]) == 1


def test_duplicate_check_timestamp_tie_uses_id(
    drift_env,
):

    client, session_factory = drift_env

    ingest_scan(
        client,
        [make_check("pass")],
    )

    current = ingest_scan(
        client,
        [make_check("pass")],
    )

    with session_factory() as db:

        original = get_scan_checks(
            db, current
        )[0]

        duplicate = add_duplicate_check(
            db,
            original,
            "fail",
            original.checked_at,
        )

        assert duplicate.id > original.id

        db.commit()

    result = fetch_drift(client, current)

    assert result["total_changes"] == 1
    assert result["newly_failed_count"] == 1


def test_check_timestamp_precedes_check_id(
    drift_env,
):

    client, session_factory = drift_env

    ingest_scan(
        client,
        [make_check("pass")],
    )

    current = ingest_scan(
        client,
        [make_check("fail")],
    )

    with session_factory() as db:

        original = get_scan_checks(
            db, current
        )[0]

        duplicate = add_duplicate_check(
            db,
            original,
            "pass",
            original.checked_at - timedelta(seconds=1),
        )

        assert duplicate.id > original.id

        db.commit()

    result = fetch_drift(client, current)

    assert result["total_changes"] == 1
    assert result["newly_failed_count"] == 1

    assert result["events"][0]["current_status"] == "fail"


def test_duplicate_checks_do_not_create_false_drift(
    drift_env,
):

    client, session_factory = drift_env

    ingest_scan(
        client,
        [make_check("pass")],
    )

    current = ingest_scan(
        client,
        [make_check("fail")],
    )

    with session_factory() as db:

        original = get_scan_checks(
            db, current
        )[0]

        add_duplicate_check(
            db,
            original,
            "pass",
            original.checked_at + timedelta(seconds=1),
        )

        db.commit()

    result = fetch_drift(client, current)

    assert result["total_changes"] == 0
    assert result["newly_failed_count"] == 0
    assert result["events"] == []


# ==========================================================
# Advanced scan history tests
# ==========================================================


def test_completely_unrelated_assets(
    drift_env,
):

    client, _ = drift_env

    ingest_scan(
        client,
        [
            make_check(
                "pass",
                asset_external_id="i-unrelated-001",
            ),
        ],
    )

    current = ingest_scan(
        client,
        [
            make_check(
                "fail",
                asset_external_id="i-unrelated-002",
            ),
        ],
    )

    result = fetch_drift(client, current)

    assert result["total_changes"] == 0
    assert result["events"] == []


def test_interleaved_scanners_use_global_predecessor(
    drift_env,
):

    client, session_factory = drift_env

    first = ingest_scan(
        client,
        [make_check("pass")],
        source="aws_scanner",
    )

    middle = ingest_scan(
        client,
        [
            make_check(
                "pass",
                asset_external_id="i-unrelated-002",
            ),
        ],
        source="secondary_scanner",
    )

    current = ingest_scan(
        client,
        [make_check("fail")],
        source="aws_scanner",
    )

    with session_factory() as db:

        scan = db.get(
            ScanHistory,
            current,
        )

        predecessor = get_previous_scan(
            db,
            scan,
        )

        assert predecessor.id == middle
        assert predecessor.id != first

    result = fetch_drift(client, current)

    assert result["total_changes"] == 0
    assert result["events"] == []


def test_empty_previous_scan(
    drift_env,
):

    client, session_factory = drift_env

    with session_factory() as db:

        empty_scan = ScanHistory(
            source="synthetic_empty_scan",
            received_at=BASE_TIME,
            raw_check_count=0,
        )

        db.add(empty_scan)
        db.commit()

        empty_id = empty_scan.id

    current = ingest_scan(
        client,
        [make_check("fail")],
    )

    with session_factory() as db:

        scan = db.get(
            ScanHistory,
            current,
        )

        predecessor = get_previous_scan(
            db,
            scan,
        )

        assert predecessor.id == empty_id

    result = fetch_drift(client, current)

    assert result["total_changes"] == 0
    assert result["events"] == []


def test_empty_current_scan(
    drift_env,
):

    client, session_factory = drift_env

    previous = ingest_scan(
        client,
        [make_check("pass")],
    )

    with session_factory() as db:

        previous_scan = db.get(
            ScanHistory,
            previous,
        )

        empty_scan = ScanHistory(
            source="synthetic_empty_scan",
            received_at=(
                previous_scan.received_at
                + timedelta(seconds=1)
            ),
            raw_check_count=0,
        )

        db.add(empty_scan)
        db.commit()

        current = empty_scan.id

    result = fetch_drift(client, current)

    assert result["total_changes"] == 0
    assert result["events"] == []


def test_multiple_identical_scan_timestamps(
    drift_env,
):

    client, session_factory = drift_env

    scan_ids = [
        ingest_scan(
            client,
            [make_check(status)],
        )
        for status in [
            "pass",
            "fail",
            "fail",
            "pass",
        ]
    ]

    with session_factory() as db:

        for scan_id in scan_ids:

            scan = db.get(
                ScanHistory,
                scan_id,
            )

            scan.received_at = BASE_TIME

        db.commit()

        for index in range(1, len(scan_ids)):

            scan = db.get(
                ScanHistory,
                scan_ids[index],
            )

            predecessor = get_previous_scan(
                db,
                scan,
            )

            assert predecessor.id == scan_ids[index - 1]

    results = [
        fetch_drift(client, scan_id)
        for scan_id in scan_ids
    ]

    assert results[0]["total_changes"] == 0
    assert results[1]["newly_failed_count"] == 1
    assert results[2]["total_changes"] == 0
    assert results[3]["total_changes"] == 1

    assert results[3]["events"][0]["drift_type"] == "improved"


def test_long_scan_history_uses_immediate_predecessor(
    drift_env,
):

    client, _ = drift_env

    for _ in range(20):

        ingest_scan(
            client,
            [make_check("pass")],
        )

    ingest_scan(
        client,
        [make_check("fail")],
    )

    current = ingest_scan(
        client,
        [make_check("fail")],
    )

    result = fetch_drift(client, current)

    assert result["total_changes"] == 0
    assert result["newly_failed_count"] == 0


# ==========================================================
# Batch boundary and data exposure tests
# ==========================================================


def test_maximum_ingestion_batch_drift(
    drift_env,
):

    client, _ = drift_env

    previous_checks = [
        make_check(
            "pass",
            asset_external_id=f"i-batch-{index:04d}",
        )
        for index in range(500)
    ]

    current_checks = [
        make_check(
            "fail",
            asset_external_id=f"i-batch-{index:04d}",
        )
        for index in range(500)
    ]

    ingest_scan(
        client,
        previous_checks,
    )

    current = ingest_scan(
        client,
        current_checks,
    )

    result = fetch_drift(client, current)

    assert result["total_changes"] == 500
    assert result["newly_failed_count"] == 500
    assert len(result["events"]) == 500

    identities = {
        (
            event["asset_id"],
            event["nist_code"],
        )
        for event in result["events"]
    }

    assert len(identities) == 500

    assert all(
        event["drift_type"] == "newly_failed"
        for event in result["events"]
    )

    asset_ids = [
        event["asset_id"]
        for event in result["events"]
    ]

    assert asset_ids == sorted(asset_ids)


def test_mixed_maximum_batch_counts(
    drift_env,
):

    client, _ = drift_env

    previous_checks = []
    current_checks = []

    transitions = [
        ("pass", "fail"),
        ("fail", "pass"),
        ("pass", "error"),
        ("pass", "pass"),
    ]

    for index in range(500):

        previous, current = transitions[
            index % 4
        ]

        asset = f"i-mixed-{index:04d}"

        previous_checks.append(
            make_check(
                previous,
                asset_external_id=asset,
            )
        )

        current_checks.append(
            make_check(
                current,
                asset_external_id=asset,
            )
        )

    ingest_scan(
        client,
        previous_checks,
    )

    scan_id = ingest_scan(
        client,
        current_checks,
    )

    result = fetch_drift(client, scan_id)

    assert result["total_changes"] == 375
    assert result["newly_failed_count"] == 125

    counts = {
        "newly_failed": 0,
        "improved": 0,
        "changed": 0,
    }

    for event in result["events"]:

        counts[event["drift_type"]] += 1

    assert counts == {
        "newly_failed": 125,
        "improved": 125,
        "changed": 125,
    }


def test_raw_check_details_are_not_exposed(
    drift_env,
):

    client, _ = drift_env

    previous = make_check("pass")
    current = make_check("fail")

    previous["details"] = (
        "SENSITIVE_PREVIOUS_CHECK_DETAILS"
    )

    current["details"] = (
        "SENSITIVE_CURRENT_CHECK_DETAILS"
    )

    ingest_scan(client, [previous])

    scan_id = ingest_scan(
        client,
        [current],
    )

    response = client.get(
        f"{API_PREFIX}/drift/{scan_id}"
    )

    assert response.status_code == 200

    assert "SENSITIVE_PREVIOUS" not in response.text
    assert "SENSITIVE_CURRENT" not in response.text

    event = response.json()["events"][0]

    assert set(event) == {
        "asset_id",
        "asset_name",
        "nist_code",
        "nist_function",
        "previous_status",
        "current_status",
        "drift_type",
    }


# ==========================================================
# Database query efficiency tests
# ==========================================================


@pytest.mark.parametrize(
    "asset_count",
    [1, 10, 100],
)
def test_drift_query_count_remains_bounded(
    drift_env,
    asset_count,
):

    from sqlalchemy import event

    client, session_factory = drift_env

    previous_checks = [
        make_check(
            "pass",
            asset_external_id=f"i-query-{index:04d}",
        )
        for index in range(asset_count)
    ]

    current_checks = [
        make_check(
            "fail",
            asset_external_id=f"i-query-{index:04d}",
        )
        for index in range(asset_count)
    ]

    ingest_scan(
        client,
        previous_checks,
    )

    scan_id = ingest_scan(
        client,
        current_checks,
    )

    with session_factory() as db:

        engine = db.get_bind()

        statements = []

        def record_statement(
            conn,
            cursor,
            statement,
            parameters,
            context,
            executemany,
        ):

            statements.append(statement)

        event.listen(
            engine,
            "before_cursor_execute",
            record_statement,
        )

        try:

            events = detect_drift(
                db,
                scan_id,
            )

        finally:

            event.remove(
                engine,
                "before_cursor_execute",
                record_statement,
            )

        assert len(events) == asset_count

        print(
            f"\nAssets: {asset_count}; "
            f"SQL statements: {len(statements)}"
        )

        assert len(statements) == 3

        assert all(
            statement.lstrip().upper().startswith("SELECT")
            for statement in statements
        )


# ==========================================================
# OpenAPI and validation sanitizer regression tests
# ==========================================================


@pytest.mark.parametrize(
    "invalid_id",
    [
        "0",
        "-1",
        "abc",
        "1.5",
        "2147483648",
        "999999999999999999999999",
        "SENSITIVE_TEST_INPUT",
    ],
)
def test_drift_validation_reports_path_location(
    drift_env,
    invalid_id,
):

    client, _ = drift_env

    response = client.get(
        f"{API_PREFIX}/drift/{invalid_id}"
    )

    assert response.status_code == 422

    errors = response.json()["detail"]

    assert len(errors) >= 1

    for error in errors:

        assert error["loc"] == ["path", "scan_id"]

        assert set(error) == {
            "type",
            "loc",
            "msg",
        }

    assert "SENSITIVE_TEST_INPUT" not in response.text


@pytest.mark.parametrize(
    "location,expected",
    [
        (
            ["path", "scan_id"],
            ["path", "scan_id"],
        ),
        (
            ["path", "SENSITIVE_FIELD"],
            ["body"],
        ),
        (
            ["path", "scan_id", "SENSITIVE_FIELD"],
            ["body"],
        ),
        (
            ["body", "source"],
            ["body", "source"],
        ),
        (
            ["body", "checks", 0, "status"],
            ["body", "checks", 0, "status"],
        ),
        (
            ["body", "password"],
            ["body"],
        ),
        (
            ["query", "SENSITIVE_FIELD"],
            ["body"],
        ),
    ],
)
def test_drift_sanitizer_location_allowlist(
    location,
    expected,
):

    from app.api.validation import sanitize_location

    assert sanitize_location(location) == expected


def test_drift_openapi_success_contract(
    drift_env,
):

    client, _ = drift_env

    response = client.get("/openapi.json")

    assert response.status_code == 200

    spec = response.json()

    path = f"{API_PREFIX}/drift/{{scan_id}}"

    operation = spec["paths"][path]["get"]

    parameter = operation["parameters"][0]

    assert parameter["name"] == "scan_id"
    assert parameter["in"] == "path"
    assert parameter["required"] is True

    assert parameter["schema"]["type"] == "integer"
    assert parameter["schema"]["exclusiveMinimum"] == 0
    assert parameter["schema"]["maximum"] == 2147483647

    assert (
        operation["responses"]["200"]
        ["content"]["application/json"]
        ["schema"]["$ref"]
    ) == "#/components/schemas/DriftResponse"

    assert {
        "200", "404", "422", "500"
    }.issubset(operation["responses"])


def test_drift_openapi_validation_contract(
    drift_env,
):

    client, _ = drift_env

    spec = client.get("/openapi.json").json()

    path = f"{API_PREFIX}/drift/{{scan_id}}"

    schema = (
        spec["paths"][path]["get"]
        ["responses"]["422"]
        ["content"]["application/json"]
        ["schema"]
    )

    assert schema["required"] == ["detail"]

    assert schema["additionalProperties"] is False

    detail = schema["properties"]["detail"]

    assert detail["type"] == "array"
    assert detail["minItems"] == 1
    assert detail["maxItems"] == 50

    item = detail["items"]

    assert set(item["required"]) == {
        "type",
        "loc",
        "msg",
    }

    assert set(item["properties"]) == {
        "type",
        "loc",
        "msg",
    }

    assert item["additionalProperties"] is False


def test_drift_openapi_response_fields(
    drift_env,
):

    client, _ = drift_env

    spec = client.get("/openapi.json").json()

    schemas = spec["components"]["schemas"]

    response = schemas["DriftResponse"]
    event = schemas["DriftEvent"]

    response_fields = {
        "scan_id",
        "total_changes",
        "newly_failed_count",
        "events",
    }

    event_fields = {
        "asset_id",
        "asset_name",
        "nist_code",
        "nist_function",
        "previous_status",
        "current_status",
        "drift_type",
    }

    assert set(response["properties"]) == response_fields
    assert set(response["required"]) == response_fields

    assert set(event["properties"]) == event_fields
    assert set(event["required"]) == event_fields

    assert response["additionalProperties"] is False
    assert event["additionalProperties"] is False

    assert set(
        event["properties"]["drift_type"]["enum"]
    ) == {
        "newly_failed",
        "improved",
        "changed",
    }

    assert set(schemas["CheckStatus"]["enum"]) == {
        "pass",
        "fail",
        "not_applicable",
        "error",
    }
