"""Day 11 maturity gap analysis regression tests."""

import json
import os

from datetime import datetime
from pathlib import Path

import pytest

from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.session import (
    create_database_engine,
    get_db,
)
from app.main import app
from app.models.models import (
    Asset,
    NISTSubcategory,
    RawCheck,
    RiskMetric,
    ScanHistory,
)
from app.models.schemas import GapEntry
from app.services.gap_analyzer import (
    NIST_FUNCTIONS,
    analyze_gaps,
    validate_maturity_score,
)


GAPS_URL = "/api/v1/gaps"
INGEST_URL = "/api/v1/ingest"

MATRIX_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "nist_matrix.json"
)

EXPECTED_TARGETS = {
    "Govern": 3.0,
    "Identify": 3.0,
    "Protect": 4.0,
    "Detect": 3.0,
    "Respond": 3.5,
    "Recover": 3.0,
}


@pytest.fixture
def gap_env(monkeypatch):
    """Provide an isolated database and API client."""

    database_url = os.getenv(
        "GOVERNX_DAY11_TEST_DATABASE_URL",
        "sqlite:///:memory:",
    )

    engine = create_database_engine(database_url)

    if engine.dialect.name == "postgresql":
        if (
            engine.url.database != "governx_day11"
            or engine.url.host != "127.0.0.1"
            or engine.url.port != 55432
            or engine.url.query
            or os.getenv("GOVERNX_DAY11_ALLOW_RESET") != "1"
        ):
            engine.dispose()
            raise RuntimeError(
                "Unsafe Day 11 PostgreSQL test destination "
                "or explicit reset permission missing."
            )

        Base.metadata.drop_all(bind=engine)

    Base.metadata.create_all(bind=engine)

    TestSession = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    def override_get_db():
        with TestSession() as db:
            try:
                yield db
            except Exception:
                db.rollback()
                raise

    monkeypatch.setitem(
        app.dependency_overrides,
        get_db,
        override_get_db,
    )

    try:
        with TestClient(app) as client:
            yield client, TestSession
    finally:
        try:
            if engine.dialect.name == "postgresql":
                Base.metadata.drop_all(bind=engine)
        finally:
            engine.dispose()


@pytest.fixture
def seeded_env(gap_env):
    """Seed the development NIST target matrix."""

    client, TestSession = gap_env

    matrix = json.loads(
        MATRIX_PATH.read_text(encoding="utf-8")
    )

    with TestSession() as db:
        db.add_all([
            NISTSubcategory(**record)
            for record in matrix
        ])
        db.commit()

    return client, TestSession


def make_check(
    code,
    check_status,
    asset_id="day11-asset-01",
):
    """Build one valid synthetic compliance check."""

    return {
        "asset_external_id": asset_id,
        "asset_name": asset_id,
        "asset_type": "aws_ec2",
        "source_system": "day11-test",
        "nist_code": code,
        "status": check_status,
    }


def ingest(client, *checks):
    """Submit checks and require successful ingestion."""

    response = client.post(
        INGEST_URL,
        json={
            "source": "day11-test",
            "checks": list(checks),
        },
    )

    assert response.status_code == 201, response.text

    return response.json()


def get_gaps(client):
    """Retrieve and validate the complete gap response."""

    response = client.get(GAPS_URL)

    assert response.status_code == 200, response.text

    results = response.json()

    assert len(results) == 6

    assert {
        entry["function"]
        for entry in results
    } == set(NIST_FUNCTIONS)

    for entry in results:
        GapEntry.model_validate(entry)

    return results


def by_function(results, function):
    return next(
        entry
        for entry in results
        if entry["function"] == function
    )


# ==========================================================
# Empty and unassessed target profiles
# ==========================================================


def test_empty_database(gap_env):
    client, _ = gap_env

    results = get_gaps(client)

    assert [
        entry["function"]
        for entry in results
    ] == list(NIST_FUNCTIONS)

    for entry in results:
        assert entry["current_tier"] is None
        assert entry["target_tier"] is None
        assert entry["gap"] is None
        assert entry["checks_considered"] == 0


def test_seeded_without_observations(seeded_env):
    client, _ = seeded_env

    for entry in get_gaps(client):
        assert entry["target_tier"] == (
            EXPECTED_TARGETS[entry["function"]]
        )
        assert entry["current_tier"] is None
        assert entry["gap"] is None
        assert entry["checks_considered"] == 0


@pytest.mark.parametrize(
    "check_status",
    ["not_applicable", "error"],
)
def test_excluded_status_is_unassessed(
    seeded_env,
    check_status,
):
    client, _ = seeded_env

    ingest(
        client,
        make_check("PR.AA-01", check_status),
    )

    entry = by_function(
        get_gaps(client),
        "Protect",
    )

    assert entry["target_tier"] == 4.0
    assert entry["current_tier"] is None
    assert entry["gap"] is None
    assert entry["checks_considered"] == 0


# ==========================================================
# Current maturity calculation
# ==========================================================


@pytest.mark.parametrize(
    "check_status,current,gap",
    [
        ("pass", 4.0, 0.0),
        ("fail", 0.0, 4.0),
    ],
)
def test_single_assessed_check(
    seeded_env,
    check_status,
    current,
    gap,
):
    client, _ = seeded_env

    ingest(
        client,
        make_check("PR.AA-01", check_status),
    )

    entry = by_function(
        get_gaps(client),
        "Protect",
    )

    assert entry == {
        "function": "Protect",
        "current_tier": current,
        "target_tier": 4.0,
        "gap": gap,
        "checks_considered": 1,
    }


def test_mixed_equal_weight_checks(seeded_env):
    client, _ = seeded_env

    ingest(
        client,
        make_check("PR.AA-01", "pass"),
        make_check("PR.AA-05", "fail"),
    )

    entry = by_function(
        get_gaps(client),
        "Protect",
    )

    assert entry["current_tier"] == 2.0
    assert entry["target_tier"] == 4.0
    assert entry["gap"] == 2.0
    assert entry["checks_considered"] == 2


@pytest.mark.parametrize(
    "first,second,current,gap",
    [
        ("pass", "fail", 1.71, 1.79),
        ("fail", "pass", 2.29, 1.21),
        ("pass", "pass", 4.0, -0.5),
        ("fail", "fail", 0.0, 3.5),
    ],
)
def test_weighted_respond_maturity(
    seeded_env,
    first,
    second,
    current,
    gap,
):
    client, _ = seeded_env

    ingest(
        client,
        make_check("RS.AN-03", first),
        make_check("RS.MI-01", second),
    )

    entry = by_function(
        get_gaps(client),
        "Respond",
    )

    assert entry["current_tier"] == current
    assert entry["target_tier"] == 3.5
    assert entry["gap"] == gap
    assert entry["checks_considered"] == 2


def test_excluded_checks_not_counted(seeded_env):
    client, _ = seeded_env

    ingest(
        client,
        make_check("PR.AA-01", "pass", "asset-1"),
        make_check("PR.AA-01", "fail", "asset-2"),
        make_check(
            "PR.AA-05",
            "not_applicable",
            "asset-3",
        ),
        make_check("PR.AA-05", "error", "asset-4"),
    )

    entry = by_function(
        get_gaps(client),
        "Protect",
    )

    assert entry["checks_considered"] == 2
    assert entry["current_tier"] == 2.0
    assert entry["gap"] == 2.0


# ==========================================================
# Independent target aggregation
# ==========================================================


def test_target_includes_unobserved_subcategories(
    seeded_env,
):
    client, _ = seeded_env

    ingest(
        client,
        make_check("RS.AN-03", "pass"),
    )

    entry = by_function(
        get_gaps(client),
        "Respond",
    )

    assert entry["current_tier"] == 3.0
    assert entry["target_tier"] == 3.5
    assert entry["gap"] == 0.5


def test_targets_not_weighted_by_asset_count(
    seeded_env,
):
    client, _ = seeded_env

    checks = [
        make_check(
            "RS.AN-03",
            "pass",
            f"asset-{index}",
        )
        for index in range(5)
    ]

    checks.append(
        make_check("RS.MI-01", "fail", "asset-6")
    )

    ingest(client, *checks)

    entry = by_function(
        get_gaps(client),
        "Respond",
    )

    assert entry["checks_considered"] == 6
    assert entry["target_tier"] == 3.5
    assert entry["current_tier"] == 3.16
    assert entry["gap"] == 0.34


def test_partial_target_profile(gap_env):
    client, TestSession = gap_env

    matrix = json.loads(
        MATRIX_PATH.read_text(encoding="utf-8")
    )

    with TestSession() as db:
        db.add_all([
            NISTSubcategory(**record)
            for record in matrix
            if record["function"] == "Protect"
        ])
        db.commit()

    results = get_gaps(client)

    for entry in results:
        expected = (
            4.0
            if entry["function"] == "Protect"
            else None
        )

        assert entry["target_tier"] == expected
        assert entry["current_tier"] is None
        assert entry["gap"] is None


# ==========================================================
# Latest-check semantics
# ==========================================================


def test_latest_pass_replaces_failure(seeded_env):
    client, _ = seeded_env

    ingest(
        client,
        make_check("PR.AA-01", "fail"),
    )

    before = by_function(
        get_gaps(client),
        "Protect",
    )

    assert before["gap"] == 4.0

    ingest(
        client,
        make_check("PR.AA-01", "pass"),
    )

    after = by_function(
        get_gaps(client),
        "Protect",
    )

    assert after["current_tier"] == 4.0
    assert after["gap"] == 0.0
    assert after["checks_considered"] == 1


def test_latest_failure_replaces_pass(seeded_env):
    client, _ = seeded_env

    ingest(
        client,
        make_check("PR.AA-01", "pass"),
    )

    ingest(
        client,
        make_check("PR.AA-01", "fail"),
    )

    entry = by_function(
        get_gaps(client),
        "Protect",
    )

    assert entry["current_tier"] == 0.0
    assert entry["gap"] == 4.0
    assert entry["checks_considered"] == 1


@pytest.mark.parametrize(
    "latest_status",
    ["error", "not_applicable"],
)
def test_latest_excluded_status_replaces_old_pass(
    seeded_env,
    latest_status,
):
    client, _ = seeded_env

    ingest(
        client,
        make_check("PR.AA-01", "pass"),
    )

    ingest(
        client,
        make_check("PR.AA-01", latest_status),
    )

    entry = by_function(
        get_gaps(client),
        "Protect",
    )

    assert entry["current_tier"] is None
    assert entry["gap"] is None
    assert entry["checks_considered"] == 0


def test_other_assets_remain_in_scope(seeded_env):
    client, _ = seeded_env

    ingest(
        client,
        make_check("PR.AA-01", "fail", "asset-1"),
        make_check("PR.AA-01", "pass", "asset-2"),
    )

    ingest(
        client,
        make_check("PR.AA-01", "pass", "asset-1"),
    )

    entry = by_function(
        get_gaps(client),
        "Protect",
    )

    assert entry["checks_considered"] == 2
    assert entry["current_tier"] == 4.0


def test_other_subcategories_remain_in_scope(
    seeded_env,
):
    client, _ = seeded_env

    ingest(
        client,
        make_check("PR.AA-01", "fail"),
        make_check("PR.AA-05", "fail"),
    )

    ingest(
        client,
        make_check("PR.AA-01", "pass"),
    )

    entry = by_function(
        get_gaps(client),
        "Protect",
    )

    assert entry["checks_considered"] == 2
    assert entry["current_tier"] == 2.0


def test_timestamp_tie_uses_highest_id(seeded_env):
    client, TestSession = seeded_env

    ingest(
        client,
        make_check("PR.AA-01", "fail"),
    )

    ingest(
        client,
        make_check("PR.AA-01", "pass"),
    )

    with TestSession() as db:
        checks = db.scalars(
            select(RawCheck).order_by(RawCheck.id)
        ).all()

        assert len(checks) == 2

        for check in checks:
            check.checked_at = datetime(2026, 1, 1)

        db.commit()

    entry = by_function(
        get_gaps(client),
        "Protect",
    )

    assert entry["current_tier"] == 4.0
    assert entry["checks_considered"] == 1


def test_newer_timestamp_takes_priority(seeded_env):
    client, TestSession = seeded_env

    ingest(
        client,
        make_check("PR.AA-01", "fail"),
    )

    ingest(
        client,
        make_check("PR.AA-01", "pass"),
    )

    with TestSession() as db:
        checks = db.scalars(
            select(RawCheck).order_by(RawCheck.id)
        ).all()

        checks[0].checked_at = datetime(2026, 2, 1)
        checks[1].checked_at = datetime(2026, 1, 1)

        db.commit()

    entry = by_function(
        get_gaps(client),
        "Protect",
    )

    assert entry["current_tier"] == 0.0
    assert entry["gap"] == 4.0


# ==========================================================
# Ordering and response determinism
# ==========================================================


def test_descending_gap_order(seeded_env):
    client, _ = seeded_env

    ingest(
        client,
        make_check("PR.AA-01", "fail"),
        make_check("GV.OC-01", "fail"),
        make_check("ID.AM-01", "fail"),
        make_check("DE.CM-01", "pass"),
        make_check("RS.AN-03", "pass"),
        make_check("RS.MI-01", "pass"),
    )

    results = get_gaps(client)

    assert [
        entry["function"]
        for entry in results
    ] == [
        "Protect",
        "Govern",
        "Identify",
        "Detect",
        "Respond",
        "Recover",
    ]

    assert [
        entry["gap"]
        for entry in results
    ] == [
        4.0,
        3.0,
        3.0,
        0.0,
        -0.5,
        None,
    ]


def test_repeat_requests_are_deterministic(
    seeded_env,
):
    client, _ = seeded_env

    ingest(
        client,
        make_check("PR.AA-01", "fail"),
        make_check("DE.CM-01", "pass"),
    )

    first = get_gaps(client)

    for _ in range(5):
        assert get_gaps(client) == first


def test_all_functions_assessed(seeded_env):
    client, _ = seeded_env

    ingest(
        client,
        make_check("GV.OC-01", "pass"),
        make_check("ID.AM-01", "pass"),
        make_check("PR.AA-01", "pass"),
        make_check("DE.CM-01", "pass"),
        make_check("RS.AN-03", "pass"),
        make_check("RC.RP-01", "pass"),
    )

    for entry in get_gaps(client):
        assert entry["current_tier"] is not None
        assert entry["gap"] is not None
        assert entry["checks_considered"] == 1


# ==========================================================
# Read-only behavior
# ==========================================================


def database_counts(TestSession):
    models = (
        Asset,
        NISTSubcategory,
        RawCheck,
        RiskMetric,
        ScanHistory,
    )

    with TestSession() as db:
        return {
            model.__name__: db.scalar(
                select(func.count()).select_from(model)
            )
            for model in models
        }


def test_api_does_not_create_or_delete_records(
    seeded_env,
):
    client, TestSession = seeded_env

    ingest(
        client,
        make_check("PR.AA-01", "fail"),
    )

    before = database_counts(TestSession)

    for _ in range(3):
        get_gaps(client)

    after = database_counts(TestSession)

    assert before == after


def test_service_does_not_commit(
    seeded_env,
    monkeypatch,
):
    client, TestSession = seeded_env

    ingest(
        client,
        make_check("PR.AA-01", "pass"),
    )

    with TestSession() as db:

        def forbidden_commit():
            pytest.fail(
                "Read-only service attempted to commit."
            )

        monkeypatch.setattr(
            db,
            "commit",
            forbidden_commit,
        )

        results = analyze_gaps(db)

        assert len(results) == 6
        assert not db.new
        assert not db.dirty
        assert not db.deleted


# ==========================================================
# Defensive scorer validation
# ==========================================================


@pytest.mark.parametrize(
    "score",
    [0.0, 1.71, 2.4, 3.5, 4.0],
)
def test_valid_scorer_outputs(score):
    assert validate_maturity_score(score) == score


@pytest.mark.parametrize(
    "score",
    [
        -0.1,
        4.1,
        float("nan"),
        float("inf"),
        float("-inf"),
        None,
        True,
        False,
        "2.4",
        2,
        [],
        {},
    ],
)
def test_invalid_scorer_outputs(score):
    with pytest.raises(ValueError):
        validate_maturity_score(score)


@pytest.mark.parametrize(
    "score",
    [
        -0.1,
        4.1,
        float("nan"),
        float("inf"),
        None,
        True,
        "2.4",
        2,
    ],
)
def test_invalid_scorer_output_returns_safe_500(
    seeded_env,
    monkeypatch,
    score,
):
    client, _ = seeded_env

    ingest(
        client,
        make_check("PR.AA-01", "pass"),
    )

    monkeypatch.setattr(
        "app.services.gap_analyzer.compute_maturity_tier",
        lambda checks: score,
    )

    response = client.get(GAPS_URL)

    assert response.status_code == 500
    assert response.json() == {
        "detail": "Unable to calculate maturity gaps."
    }


# ==========================================================
# API failure handling and method protection
# ==========================================================


def test_internal_exception_sanitized(
    seeded_env,
    monkeypatch,
    caplog,
):
    client, _ = seeded_env

    marker = "PRIVATE_INTERNAL_ERROR_MARKER"

    def fail_analysis(db):
        raise RuntimeError(marker)

    monkeypatch.setattr(
        "app.api.gaps.analyze_gaps",
        fail_analysis,
    )

    response = client.get(GAPS_URL)

    assert response.status_code == 500

    assert response.json() == {
        "detail": "Unable to calculate maturity gaps."
    }

    assert marker not in response.text
    assert marker not in caplog.text
    assert "Traceback" not in response.text


@pytest.mark.parametrize(
    "method",
    ["POST", "PUT", "PATCH", "DELETE"],
)
def test_unsupported_methods(seeded_env, method):
    client, _ = seeded_env

    response = client.request(method, GAPS_URL)

    assert response.status_code == 405


# ==========================================================
# Response schema contract
# ==========================================================


VALID_ENTRY = {
    "function": "Protect",
    "current_tier": 2.0,
    "target_tier": 4.0,
    "gap": 2.0,
    "checks_considered": 2,
}


@pytest.mark.parametrize(
    "changes",
    [
        {"function": "Unknown"},
        {"function": "protect"},
        {"current_tier": -0.1},
        {"current_tier": 4.1},
        {"target_tier": 0.0},
        {"target_tier": 4.1},
        {"gap": 1.5},
        {"gap": -3.1},
        {"gap": 4.1},
        {"checks_considered": -1},
        {"checks_considered": True},
        {"checks_considered": "2"},
        {"current_tier": "2.0"},
        {"target_tier": "4.0"},
        {"gap": "2.0"},
        {"current_tier": float("nan")},
        {"target_tier": float("inf")},
        {"gap": float("-inf")},
        {"current_tier": None},
        {"target_tier": None},
        {"gap": None},
        {"checks_considered": 0},
        {"unexpected": "value"},
    ],
)
def test_invalid_gap_schema(changes):
    with pytest.raises(ValidationError):
        GapEntry.model_validate({
            **VALID_ENTRY,
            **changes,
        })


@pytest.mark.parametrize(
    "field",
    list(VALID_ENTRY),
)
def test_missing_required_response_field(field):
    payload = VALID_ENTRY.copy()
    del payload[field]

    with pytest.raises(ValidationError):
        GapEntry.model_validate(payload)


def test_unassessed_schema_serialization():
    entry = GapEntry(
        function="Recover",
        current_tier=None,
        target_tier=3.0,
        gap=None,
        checks_considered=0,
    )

    assert json.loads(entry.model_dump_json()) == {
        "function": "Recover",
        "current_tier": None,
        "target_tier": 3.0,
        "gap": None,
        "checks_considered": 0,
    }


def test_negative_gap_schema():
    entry = GapEntry(
        function="Respond",
        current_tier=4.0,
        target_tier=3.5,
        gap=-0.5,
        checks_considered=2,
    )

    assert entry.gap == -0.5


# ==========================================================
# OpenAPI contract
# ==========================================================


def test_gap_openapi_contract():
    schema = app.openapi()

    assert set(
        schema["paths"][GAPS_URL]
    ) == {"get"}

    operation = schema["paths"][GAPS_URL]["get"]

    assert set(operation["responses"]) == {
        "200",
        "500",
    }

    response_schema = (
        operation["responses"]["200"]
        ["content"]["application/json"]["schema"]
    )

    assert response_schema["type"] == "array"

    assert response_schema["items"]["$ref"] == (
        "#/components/schemas/GapEntry"
    )


def test_gap_openapi_schema():
    schema = app.openapi()

    component = (
        schema["components"]["schemas"]["GapEntry"]
    )

    assert component["additionalProperties"] is False

    assert set(component["required"]) == set(
        VALID_ENTRY
    )

    assert set(
        component["properties"]["function"]["enum"]
    ) == set(NIST_FUNCTIONS)

    for field in (
        "current_tier",
        "target_tier",
        "gap",
    ):
        assert {
            item.get("type")
            for item in component["properties"][field]["anyOf"]
        } == {"number", "null"}

    for example in component["examples"]:
        GapEntry.model_validate(example)


# ==========================================================
# Single-statement input loading
# ==========================================================


def test_gap_analysis_uses_single_sql_statement(
    seeded_env,
):
    from sqlalchemy import event

    client, TestSession = seeded_env

    ingest(
        client,
        make_check("PR.AA-01", "pass"),
        make_check("RS.AN-03", "fail"),
    )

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

    with TestSession() as db:
        engine = db.get_bind()

        event.listen(
            engine,
            "before_cursor_execute",
            record_statement,
        )

        try:
            results = analyze_gaps(db)
        finally:
            event.remove(
                engine,
                "before_cursor_execute",
                record_statement,
            )

    assert len(results) == 6
    assert len(statements) == 1
    assert statements[0].lstrip().upper().startswith(
        "SELECT"
    )


@pytest.mark.parametrize("invalid_tier", [0, 5])
def test_invalid_unobserved_target_rejected(
    seeded_env,
    invalid_tier,
):
    client, TestSession = seeded_env

    with TestSession() as db:
        subcategory = db.scalar(
            select(NISTSubcategory).where(
                NISTSubcategory.code == "GV.OC-01"
            )
        )

        subcategory.target_tier = invalid_tier
        db.commit()

    response = client.get(GAPS_URL)

    assert response.status_code == 500
    assert response.json() == {
        "detail": "Unable to calculate maturity gaps."
    }


def test_target_average_cannot_hide_invalid_tiers(
    seeded_env,
):
    client, TestSession = seeded_env

    with TestSession() as db:
        subcategories = db.scalars(
            select(NISTSubcategory).where(
                NISTSubcategory.function == "Govern"
            )
        ).all()

        assert len(subcategories) == 2

        subcategories[0].target_tier = 0
        subcategories[1].target_tier = 4

        db.commit()

    # Average is 2.0, but an individual tier is invalid.
    response = client.get(GAPS_URL)

    assert response.status_code == 500
    assert response.json() == {
        "detail": "Unable to calculate maturity gaps."
    }
