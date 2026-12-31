"""Day 4 automated scanner ingestion tests."""

import json

from collections import Counter
from copy import deepcopy
from pathlib import Path

import pytest

from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.db.base import Base
from app.db.session import create_database_engine, get_db
from app.main import app

from app.models.models import (
    Asset,
    AssetType,
    CheckStatus,
    NISTSubcategory,
    RawCheck,
    RiskMetric,
    ScanHistory,
)


# ==========================================================
# Test configuration
# ==========================================================

BACKEND_ROOT = Path(__file__).resolve().parents[1]

MATRIX_PATH = BACKEND_ROOT / "data" / "nist_matrix.json"

MOCK_PAYLOAD_PATH = (
    BACKEND_ROOT / "data" / "mock_scan_payload.json"
)

INGEST_URL = f"{settings.API_PREFIX}/ingest"

MODELS = {
    "assets": Asset,
    "nist_subcategories": NISTSubcategory,
    "raw_checks": RawCheck,
    "risk_metrics": RiskMetric,
    "scan_history": ScanHistory,
}


# ==========================================================
# Isolated database fixtures
# ==========================================================

@pytest.fixture
def db_engine():
    """Create a fresh isolated database for every test."""

    engine = create_database_engine(
        "sqlite:///:memory:"
    )

    try:

        assert isinstance(engine.pool, StaticPool)

        Base.metadata.create_all(bind=engine)

        with engine.connect() as connection:

            assert connection.execute(
                text("PRAGMA foreign_keys")
            ).scalar_one() == 1

        yield engine

    finally:

        engine.dispose()


@pytest.fixture
def session_factory(db_engine):
    """Provide isolated SQLAlchemy sessions."""

    return sessionmaker(
        bind=db_engine,
        class_=Session,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )


@pytest.fixture
def seeded_db(session_factory):
    """Populate the isolated database with NIST seed records."""

    matrix = json.loads(
        MATRIX_PATH.read_text(encoding="utf-8")
    )

    assert isinstance(matrix, list)
    assert len(matrix) == 12

    with session_factory() as db:

        db.add_all([
            NISTSubcategory(**record)
            for record in matrix
        ])

        db.commit()

    return session_factory


@pytest.fixture
def client(seeded_db, monkeypatch):
    """Route HTTP requests to the isolated test database."""

    def override_get_db():

        with seeded_db() as db:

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

    with TestClient(app) as test_client:

        yield test_client


@pytest.fixture
def mock_payload():
    """Return a fresh scanner payload for every test."""

    return json.loads(
        MOCK_PAYLOAD_PATH.read_text(
            encoding="utf-8"
        )
    )


# ==========================================================
# Database verification helpers
# ==========================================================

def database_counts(factory):
    """Return record counts for every application table."""

    with factory() as db:

        return {
            name: db.scalar(
                select(func.count()).select_from(model)
            )
            for name, model in MODELS.items()
        }


def database_snapshot(factory):
    """Capture complete logical application table contents."""

    result = {}

    with factory() as db:

        for name, model in MODELS.items():

            table = model.__table__

            statement = select(table).order_by(
                table.c.id
            )

            result[name] = [
                tuple(row)
                for row in db.execute(statement)
            ]

    return result


def submit_payload(client, payload):
    """Submit a scanner payload and verify successful ingestion."""

    response = client.post(
        INGEST_URL,
        json=payload,
    )

    assert response.status_code == 201, response.text

    result = response.json()

    assert set(result) == {
        "scan_id",
        "raw_check_count",
        "status",
        "maturity_tier",
        "risk_recalculated",
        "annualized_loss_expectancy",
        "value_at_risk",
    }

    assert type(result["risk_recalculated"]) is bool

    if result["risk_recalculated"]:
        for field in (
            "annualized_loss_expectancy",
            "value_at_risk",
        ):
            assert type(result[field]) is float
            assert 0.0 <= result[field] < float("inf")
    else:
        assert result["annualized_loss_expectancy"] is None
        assert result["value_at_risk"] is None

    assert type(result["maturity_tier"]) is float
    assert 0.0 <= result["maturity_tier"] <= 4.0

    assert type(result["scan_id"]) is int
    assert result["scan_id"] > 0

    assert type(result["raw_check_count"]) is int

    assert result["raw_check_count"] == len(
        payload["checks"]
    )

    assert result["status"] == "ingested"

    return result


def assert_database_integrity(engine):
    """Verify SQLite integrity and foreign key consistency."""

    with engine.connect() as connection:

        integrity = connection.execute(
            text("PRAGMA integrity_check")
        ).scalar_one()

        assert integrity == "ok"

        violations = connection.execute(
            text("PRAGMA foreign_key_check")
        ).all()

        assert not violations


# ==========================================================
# Test infrastructure verification
# ==========================================================

def test_day4_isolated_database_configuration(db_engine):

    assert db_engine.url.database == ":memory:"

    assert isinstance(
        db_engine.pool,
        StaticPool,
    )

    with db_engine.connect() as connection:

        assert connection.execute(
            text("PRAGMA foreign_keys")
        ).scalar_one() == 1

    assert_database_integrity(db_engine)


def test_day4_initial_database_state(seeded_db):

    assert database_counts(seeded_db) == {
        "assets": 0,
        "nist_subcategories": 12,
        "raw_checks": 0,
        "risk_metrics": 0,
        "scan_history": 0,
    }


def test_day4_seeded_nist_codes(
    seeded_db,
    mock_payload,
):

    with seeded_db() as db:

        codes = set(
            db.scalars(
                select(NISTSubcategory.code)
            ).all()
        )

    assert len(codes) == 12

    assert {
        check["nist_code"]
        for check in mock_payload["checks"]
    }.issubset(codes)


def test_day4_payload_fixture_is_independent(
    mock_payload,
):

    original = json.loads(
        MOCK_PAYLOAD_PATH.read_text(
            encoding="utf-8"
        )
    )

    assert mock_payload == original

    mock_payload["source"] = "modified_test_source"

    unchanged = json.loads(
        MOCK_PAYLOAD_PATH.read_text(
            encoding="utf-8"
        )
    )

    assert unchanged == original



# ==========================================================
# Successful ingestion tests
# ==========================================================

def test_day4_successful_ingestion(
    client,
    mock_payload,
):

    result = submit_payload(
        client,
        mock_payload,
    )

    assert result["raw_check_count"] == 3


def test_day4_successful_database_counts(
    client,
    seeded_db,
    mock_payload,
):

    submit_payload(client, mock_payload)

    assert database_counts(seeded_db) == {
        "assets": 2,
        "nist_subcategories": 12,
        "raw_checks": 3,
        "risk_metrics": 1,
        "scan_history": 1,
    }


def test_day4_scan_history_persistence(
    client,
    seeded_db,
    mock_payload,
):

    result = submit_payload(
        client,
        mock_payload,
    )

    with seeded_db() as db:

        scan = db.get(
            ScanHistory,
            result["scan_id"],
        )

        assert scan is not None

        assert scan.source == mock_payload["source"]

        assert scan.raw_check_count == 3

        assert scan.received_at is not None


def test_day4_single_check_ingestion(
    client,
    seeded_db,
    mock_payload,
):

    mock_payload["checks"] = [
        mock_payload["checks"][0]
    ]

    result = submit_payload(
        client,
        mock_payload,
    )

    assert result["raw_check_count"] == 1

    assert database_counts(seeded_db) == {
        "assets": 1,
        "nist_subcategories": 12,
        "raw_checks": 1,
        "risk_metrics": 1,
        "scan_history": 1,
    }


def test_day4_ingestion_preserves_nist_matrix(
    client,
    seeded_db,
    mock_payload,
):

    before = database_snapshot(
        seeded_db
    )["nist_subcategories"]

    submit_payload(client, mock_payload)

    after = database_snapshot(
        seeded_db
    )["nist_subcategories"]

    assert after == before


def test_day4_ingestion_creates_one_risk_metric(
    client,
    seeded_db,
    mock_payload,
):
    """Day 8: every successful scan creates one risk metric."""

    result = submit_payload(client, mock_payload)

    with seeded_db() as db:

        metrics = db.scalars(
            select(RiskMetric)
        ).all()

        assert len(metrics) == 1

        metric = metrics[0]

        assert metric.scan_id == result["scan_id"]

        assert metric.overall_maturity_tier == (
            result["maturity_tier"]
        )

        assert metric.annualized_loss_expectancy is None
        assert metric.value_at_risk is None
        assert metric.computed_at is not None



# ==========================================================
# Database relationship tests
# ==========================================================

def test_day4_raw_checks_reference_correct_scan(
    client,
    seeded_db,
    mock_payload,
):

    result = submit_payload(
        client,
        mock_payload,
    )

    with seeded_db() as db:

        checks = db.scalars(
            select(RawCheck)
        ).all()

        assert len(checks) == 3

        assert all(
            check.scan_id == result["scan_id"]
            for check in checks
        )


def test_day4_raw_checks_reference_valid_assets(
    client,
    seeded_db,
    mock_payload,
):

    submit_payload(client, mock_payload)

    with seeded_db() as db:

        checks = db.scalars(
            select(RawCheck)
        ).all()

        assert len(checks) == 3

        for check in checks:

            asset = db.get(
                Asset,
                check.asset_id,
            )

            assert asset is not None


def test_day4_raw_checks_reference_correct_nist_codes(
    client,
    seeded_db,
    mock_payload,
):

    submit_payload(client, mock_payload)

    with seeded_db() as db:

        statement = (
            select(
                Asset.external_id,
                NISTSubcategory.code,
                RawCheck.status,
            )
            .select_from(RawCheck)
            .join(
                Asset,
                Asset.id == RawCheck.asset_id,
            )
            .join(
                NISTSubcategory,
                NISTSubcategory.id
                == RawCheck.subcategory_id,
            )
        )

        actual = Counter(
            (
                external_id,
                code,
                status.value,
            )
            for external_id, code, status
            in db.execute(statement)
        )

        expected = Counter(
            (
                check["asset_external_id"],
                check["nist_code"],
                check["status"],
            )
            for check in mock_payload["checks"]
        )

        assert actual == expected


def test_day4_asset_metadata_persistence(
    client,
    seeded_db,
    mock_payload,
):

    submit_payload(client, mock_payload)

    with seeded_db() as db:

        assets = db.scalars(
            select(Asset)
        ).all()

        actual = {
            (
                asset.source_system,
                asset.external_id,
            ): (
                asset.name,
                asset.asset_type.value,
            )
            for asset in assets
        }

        expected = {
            (
                check["source_system"],
                check["asset_external_id"],
            ): (
                check["asset_name"],
                check["asset_type"],
            )
            for check in mock_payload["checks"]
        }

        assert actual == expected


def test_day4_raw_check_details_persistence(
    client,
    seeded_db,
    mock_payload,
):

    submit_payload(client, mock_payload)

    with seeded_db() as db:

        statement = (
            select(
                Asset.external_id,
                NISTSubcategory.code,
                RawCheck.details,
            )
            .select_from(RawCheck)
            .join(
                Asset,
                Asset.id == RawCheck.asset_id,
            )
            .join(
                NISTSubcategory,
                NISTSubcategory.id
                == RawCheck.subcategory_id,
            )
        )

        actual = Counter(
            tuple(row)
            for row in db.execute(statement)
        )

        expected = Counter(
            (
                check["asset_external_id"],
                check["nist_code"],
                check.get("details"),
            )
            for check in mock_payload["checks"]
        )

        assert actual == expected


def test_day4_database_integrity_after_ingestion(
    client,
    db_engine,
    mock_payload,
):

    submit_payload(client, mock_payload)

    assert_database_integrity(db_engine)



# ==========================================================
# Asset identity and replay tests
# ==========================================================

def test_day4_repeated_asset_reused_within_batch(
    client,
    seeded_db,
    mock_payload,
):

    submit_payload(client, mock_payload)

    with seeded_db() as db:

        checks = db.scalars(
            select(RawCheck)
        ).all()

        asset_counts = Counter(
            check.asset_id
            for check in checks
        )

        assert len(asset_counts) == 2

        assert sorted(
            asset_counts.values()
        ) == [1, 2]


def test_day4_replay_creates_new_scan(
    client,
    seeded_db,
    mock_payload,
):

    first = submit_payload(
        client,
        mock_payload,
    )

    second = submit_payload(
        client,
        mock_payload,
    )

    assert first["scan_id"] != second["scan_id"]

    assert database_counts(seeded_db) == {
        "assets": 2,
        "nist_subcategories": 12,
        "raw_checks": 6,
        "risk_metrics": 2,
        "scan_history": 2,
    }


def test_day4_replay_preserves_existing_assets(
    client,
    seeded_db,
    mock_payload,
):

    submit_payload(client, mock_payload)

    before = database_snapshot(
        seeded_db
    )["assets"]

    submit_payload(client, mock_payload)

    after = database_snapshot(
        seeded_db
    )["assets"]

    assert after == before


def test_day4_replay_checks_link_to_separate_scans(
    client,
    seeded_db,
    mock_payload,
):

    first = submit_payload(
        client,
        mock_payload,
    )

    second = submit_payload(
        client,
        mock_payload,
    )

    with seeded_db() as db:

        checks = db.scalars(
            select(RawCheck)
        ).all()

        scan_counts = Counter(
            check.scan_id
            for check in checks
        )

        assert scan_counts == {
            first["scan_id"]: 3,
            second["scan_id"]: 3,
        }


def test_day4_same_external_id_different_sources(
    client,
    seeded_db,
    mock_payload,
):

    original = deepcopy(mock_payload)

    original["checks"] = [
        original["checks"][0]
    ]

    submit_payload(client, original)

    modified = deepcopy(original)

    modified["source"] = "secondary_scanner"

    modified["checks"][0]["source_system"] = (
        "secondary_namespace"
    )

    submit_payload(client, modified)

    with seeded_db() as db:

        assets = db.scalars(
            select(Asset)
        ).all()

        assert len(assets) == 2

        assert len({
            asset.external_id
            for asset in assets
        }) == 1

        assert {
            asset.source_system
            for asset in assets
        } == {
            "aws",
            "secondary_namespace",
        }


@pytest.mark.parametrize(
    "field,value",
    [
        ("asset_name", "Conflicting asset name"),
        ("asset_type", "aws_s3_bucket"),
    ],
    ids=[
        "name-conflict",
        "type-conflict",
    ],
)
def test_day4_existing_asset_metadata_conflict(
    client,
    seeded_db,
    mock_payload,
    field,
    value,
):

    submit_payload(client, mock_payload)

    before = database_snapshot(seeded_db)

    modified = deepcopy(mock_payload)

    modified["checks"][0][field] = value

    response = client.post(
        INGEST_URL,
        json=modified,
    )

    assert response.status_code == 409

    assert response.json() == {
        "detail": "Conflicting metadata for asset identity."
    }

    assert database_snapshot(seeded_db) == before


def test_day4_ambiguous_asset_identity_rejected(
    client,
    seeded_db,
    mock_payload,
):

    check = mock_payload["checks"][0]

    with seeded_db() as db:

        for _ in range(2):

            db.add(
                Asset(
                    external_id=check["asset_external_id"],
                    name=check["asset_name"],
                    asset_type=AssetType(
                        check["asset_type"]
                    ),
                    source_system=check["source_system"],
                )
            )

        db.commit()

    before = database_snapshot(seeded_db)

    response = client.post(
        INGEST_URL,
        json=mock_payload,
    )

    assert response.status_code == 409

    assert response.json() == {
        "detail": "Ambiguous asset identity."
    }

    assert database_snapshot(seeded_db) == before



# ==========================================================
# Negative request verification helpers
# ==========================================================

def assert_safe_validation_response(response):

    assert response.status_code == 422, response.text

    body = response.json()

    assert set(body) == {"detail"}

    errors = body["detail"]

    assert isinstance(errors, list)

    assert 1 <= len(errors) <= 50

    for error in errors:

        assert set(error) == {
            "type",
            "loc",
            "msg",
        }

        assert isinstance(error["type"], str)
        assert isinstance(error["loc"], list)
        assert isinstance(error["msg"], str)

        assert error["loc"][0] == "body"

    return errors


def assert_rejected_payload(
    client,
    factory,
    payload,
    expected_status,
):

    before = database_snapshot(factory)

    response = client.post(
        INGEST_URL,
        json=payload,
    )

    assert response.status_code == expected_status, (
        response.text
    )

    if expected_status == 422:

        assert_safe_validation_response(response)

    assert database_snapshot(factory) == before

    return response


# ==========================================================
# Required request fields
# ==========================================================

@pytest.mark.parametrize(
    "field",
    ["source", "checks"],
)
def test_day4_missing_request_field(
    client,
    seeded_db,
    mock_payload,
    field,
):

    del mock_payload[field]

    assert_rejected_payload(
        client,
        seeded_db,
        mock_payload,
        422,
    )


@pytest.mark.parametrize(
    "field",
    [
        "asset_external_id",
        "asset_name",
        "asset_type",
        "source_system",
        "nist_code",
        "status",
    ],
)
def test_day4_missing_check_field(
    client,
    seeded_db,
    mock_payload,
    field,
):

    del mock_payload["checks"][0][field]

    assert_rejected_payload(
        client,
        seeded_db,
        mock_payload,
        422,
    )


# ==========================================================
# Invalid source values
# ==========================================================

@pytest.mark.parametrize(
    "value",
    [
        "",
        "   ",
        " aws_scanner",
        "aws_scanner ",
        123,
        True,
        None,
        [],
        {},
        "a" * 101,
        "aws\x00scanner",
        "aws\nscanner",
    ],
)
def test_day4_invalid_source(
    client,
    seeded_db,
    mock_payload,
    value,
):

    mock_payload["source"] = value

    assert_rejected_payload(
        client,
        seeded_db,
        mock_payload,
        422,
    )


# ==========================================================
# Invalid compliance check fields
# ==========================================================

@pytest.mark.parametrize(
    "field,value",
    [
        ("asset_external_id", ""),
        ("asset_external_id", "a" * 256),
        ("asset_external_id", 123),
        ("asset_external_id", " asset-001"),
        ("asset_name", ""),
        ("asset_name", "   "),
        ("asset_name", "a" * 256),
        ("asset_name", "asset\x00name"),
        ("asset_type", "unsupported_type"),
        ("asset_type", 123),
        ("asset_type", True),
        ("source_system", ""),
        ("source_system", "a" * 101),
        ("source_system", "aws "),
        ("status", "unknown"),
        ("status", "PASS"),
        ("status", False),
        ("status", None),
        ("details", "a" * 4097),
        ("details", 123),
        ("details", {}),
        ("details", []),
        ("details", "unsafe\x00text"),
    ],
)
def test_day4_invalid_check_field(
    client,
    seeded_db,
    mock_payload,
    field,
    value,
):

    mock_payload["checks"][0][field] = value

    assert_rejected_payload(
        client,
        seeded_db,
        mock_payload,
        422,
    )


# ==========================================================
# Invalid batch structures
# ==========================================================

@pytest.mark.parametrize(
    "value",
    [
        [],
        None,
        {},
        "invalid",
        123,
        [None],
        ["invalid"],
        [123],
    ],
)
def test_day4_invalid_checks_structure(
    client,
    seeded_db,
    mock_payload,
    value,
):

    mock_payload["checks"] = value

    assert_rejected_payload(
        client,
        seeded_db,
        mock_payload,
        422,
    )


def test_day4_oversized_batch_rejected(
    client,
    seeded_db,
    mock_payload,
):

    check = mock_payload["checks"][0]

    mock_payload["checks"] = [
        deepcopy(check)
        for _ in range(501)
    ]

    assert_rejected_payload(
        client,
        seeded_db,
        mock_payload,
        422,
    )


def test_day4_maximum_batch_accepted(
    client,
    seeded_db,
    mock_payload,
):

    check = mock_payload["checks"][0]

    mock_payload["checks"] = [
        deepcopy(check)
        for _ in range(500)
    ]

    result = submit_payload(
        client,
        mock_payload,
    )

    assert result["raw_check_count"] == 500

    assert database_counts(seeded_db) == {
        "assets": 1,
        "nist_subcategories": 12,
        "raw_checks": 500,
        "risk_metrics": 1,
        "scan_history": 1,
    }


@pytest.mark.parametrize(
    "location",
    ["request", "check"],
)
def test_day4_unexpected_fields_rejected(
    client,
    seeded_db,
    mock_payload,
    location,
):

    target = (
        mock_payload
        if location == "request"
        else mock_payload["checks"][0]
    )

    target["unexpected_field"] = "unexpected"

    assert_rejected_payload(
        client,
        seeded_db,
        mock_payload,
        422,
    )


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "Multiline\nEvidence\tVerified",
        "পরীক্ষা সফল হয়েছে",
        "a" * 4096,
    ],
)
def test_day4_valid_optional_details(
    client,
    seeded_db,
    mock_payload,
    value,
):

    mock_payload["checks"] = [
        mock_payload["checks"][0]
    ]

    mock_payload["checks"][0]["details"] = value

    submit_payload(client, mock_payload)

    with seeded_db() as db:

        check = db.scalars(
            select(RawCheck)
        ).one()

        assert check.details == value


def test_day4_omitted_details_stored_as_null(
    client,
    seeded_db,
    mock_payload,
):

    mock_payload["checks"] = [
        mock_payload["checks"][0]
    ]

    del mock_payload["checks"][0]["details"]

    submit_payload(client, mock_payload)

    with seeded_db() as db:

        check = db.scalars(
            select(RawCheck)
        ).one()

        assert check.details is None



# ==========================================================
# NIST subcategory validation
# ==========================================================

@pytest.mark.parametrize(
    "code",
    [
        "",
        "INVALID",
        "pr.aa-01",
        "PR.AA-1",
        "PR.AA-001",
        "XX.AA-01",
        "PR-AA-01",
        "PR.AA-01 ",
        "PR.AA-01\n",
        123,
        None,
    ],
)
def test_day4_malformed_nist_code(
    client,
    seeded_db,
    mock_payload,
    code,
):

    mock_payload["checks"][0]["nist_code"] = code

    assert_rejected_payload(
        client,
        seeded_db,
        mock_payload,
        422,
    )


@pytest.mark.parametrize(
    "code",
    [
        "PR.ZZ-99",
        "GV.ZZ-99",
        "ID.ZZ-99",
    ],
)
def test_day4_unknown_nist_code(
    client,
    seeded_db,
    mock_payload,
    code,
):

    mock_payload["checks"][0]["nist_code"] = code

    response = assert_rejected_payload(
        client,
        seeded_db,
        mock_payload,
        400,
    )

    assert response.json() == {
        "detail": (
            "One or more NIST subcategory "
            "codes are unknown."
        )
    }


def test_day4_unknown_nist_at_end_of_batch(
    client,
    seeded_db,
    mock_payload,
):

    mock_payload["checks"][-1]["nist_code"] = (
        "PR.ZZ-99"
    )

    assert_rejected_payload(
        client,
        seeded_db,
        mock_payload,
        400,
    )

    assert database_counts(seeded_db) == {
        "assets": 0,
        "nist_subcategories": 12,
        "raw_checks": 0,
        "risk_metrics": 0,
        "scan_history": 0,
    }


def test_day4_unknown_nist_preserves_existing_data(
    client,
    seeded_db,
    mock_payload,
):

    submit_payload(client, mock_payload)

    modified = deepcopy(mock_payload)

    modified["checks"][-1]["nist_code"] = (
        "PR.ZZ-99"
    )

    assert_rejected_payload(
        client,
        seeded_db,
        modified,
        400,
    )


def test_day4_all_seeded_nist_codes_accepted(
    client,
    seeded_db,
    mock_payload,
):

    with seeded_db() as db:

        codes = db.scalars(
            select(NISTSubcategory.code)
        ).all()

    template = deepcopy(
        mock_payload["checks"][0]
    )

    mock_payload["checks"] = []

    for code in codes:

        check = deepcopy(template)

        check["nist_code"] = code

        mock_payload["checks"].append(check)

    result = submit_payload(
        client,
        mock_payload,
    )

    assert result["raw_check_count"] == 12

    with seeded_db() as db:

        stored_codes = set(
            db.scalars(
                select(NISTSubcategory.code)
                .join(
                    RawCheck,
                    RawCheck.subcategory_id
                    == NISTSubcategory.id,
                )
            ).all()
        )

    assert stored_codes == set(codes)



# ==========================================================
# Transaction rollback tests
# ==========================================================

@pytest.mark.parametrize(
    "field,value",
    [
        ("asset_name", "Conflicting IAM name"),
        ("asset_type", "aws_s3_bucket"),
    ],
)
def test_day4_intra_batch_conflict_rollback(
    client,
    seeded_db,
    mock_payload,
    field,
    value,
):

    mock_payload["checks"][2][field] = value

    response = assert_rejected_payload(
        client,
        seeded_db,
        mock_payload,
        409,
    )

    assert response.json() == {
        "detail": "Conflicting metadata for asset identity."
    }

    assert database_counts(seeded_db) == {
        "assets": 0,
        "nist_subcategories": 12,
        "raw_checks": 0,
        "risk_metrics": 0,
        "scan_history": 0,
    }


def test_day4_rollback_preserves_previous_scan(
    client,
    seeded_db,
    mock_payload,
):

    submit_payload(client, mock_payload)

    modified = deepcopy(mock_payload)

    modified["checks"][0]["asset_external_id"] = (
        "new-rollback-test-asset"
    )

    modified["checks"][1]["asset_name"] = (
        "Conflicting existing IAM name"
    )

    assert_rejected_payload(
        client,
        seeded_db,
        modified,
        409,
    )

    assert database_counts(seeded_db) == {
        "assets": 2,
        "nist_subcategories": 12,
        "raw_checks": 3,
        "risk_metrics": 1,
        "scan_history": 1,
    }


def test_day4_valid_request_after_rollback(
    client,
    seeded_db,
    mock_payload,
):

    invalid = deepcopy(mock_payload)

    invalid["checks"][2]["asset_name"] = (
        "Conflicting IAM name"
    )

    assert_rejected_payload(
        client,
        seeded_db,
        invalid,
        409,
    )

    submit_payload(client, mock_payload)

    assert database_counts(seeded_db) == {
        "assets": 2,
        "nist_subcategories": 12,
        "raw_checks": 3,
        "risk_metrics": 1,
        "scan_history": 1,
    }


def test_day4_successful_request_commits_once(
    client,
    seeded_db,
    mock_payload,
):

    from sqlalchemy import event

    commits = []

    def record_commit(session):

        commits.append(1)

    event.listen(
        seeded_db,
        "after_commit",
        record_commit,
    )

    try:

        submit_payload(client, mock_payload)

    finally:

        event.remove(
            seeded_db,
            "after_commit",
            record_commit,
        )

    assert len(commits) == 1



# ==========================================================
# Database failure simulation
# ==========================================================

def test_day4_database_write_failure_rollback(
    client,
    seeded_db,
    db_engine,
    mock_payload,
):

    before = database_snapshot(seeded_db)

    with db_engine.begin() as connection:

        connection.exec_driver_sql("""
            CREATE TRIGGER synthetic_ingestion_failure
            BEFORE INSERT ON raw_checks
            BEGIN
                SELECT RAISE(
                    ABORT,
                    'SYNTHETIC_DATABASE_SECRET'
                );
            END;
        """)

    try:

        response = client.post(
            INGEST_URL,
            json=mock_payload,
        )

        assert response.status_code == 500

        assert response.json() == {
            "detail": "Unable to process ingestion request."
        }

        assert (
            "SYNTHETIC_DATABASE_SECRET"
            not in response.text
        )

        assert database_snapshot(seeded_db) == before

    finally:

        with db_engine.begin() as connection:

            connection.exec_driver_sql(
                "DROP TRIGGER IF EXISTS "
                "synthetic_ingestion_failure"
            )

    assert_database_integrity(db_engine)


def test_day4_precommit_failure_rollback(
    client,
    seeded_db,
    mock_payload,
):

    from sqlalchemy import event

    before = database_snapshot(seeded_db)

    def fail_before_commit(session):

        raise RuntimeError(
            "SYNTHETIC_COMMIT_SECRET"
        )

    event.listen(
        seeded_db,
        "before_commit",
        fail_before_commit,
    )

    try:

        response = client.post(
            INGEST_URL,
            json=mock_payload,
        )

        assert response.status_code == 500

        assert response.json() == {
            "detail": "Unable to process ingestion request."
        }

        assert (
            "SYNTHETIC_COMMIT_SECRET"
            not in response.text
        )

        assert database_snapshot(seeded_db) == before

    finally:

        event.remove(
            seeded_db,
            "before_commit",
            fail_before_commit,
        )


def test_day4_database_failure_preserves_existing_data(
    client,
    seeded_db,
    db_engine,
    mock_payload,
):

    submit_payload(client, mock_payload)

    before = database_snapshot(seeded_db)

    modified = deepcopy(mock_payload)

    modified["checks"][0]["asset_external_id"] = (
        "synthetic-new-asset"
    )

    with db_engine.begin() as connection:

        connection.exec_driver_sql("""
            CREATE TRIGGER synthetic_ingestion_failure
            BEFORE INSERT ON raw_checks
            BEGIN
                SELECT RAISE(
                    ABORT,
                    'SYNTHETIC_DATABASE_FAILURE'
                );
            END;
        """)

    try:

        response = client.post(
            INGEST_URL,
            json=modified,
        )

        assert response.status_code == 500

        assert database_snapshot(seeded_db) == before

    finally:

        with db_engine.begin() as connection:

            connection.exec_driver_sql(
                "DROP TRIGGER IF EXISTS "
                "synthetic_ingestion_failure"
            )

    assert_database_integrity(db_engine)

    submit_payload(client, mock_payload)

    assert database_counts(seeded_db) == {
        "assets": 2,
        "nist_subcategories": 12,
        "raw_checks": 6,
        "risk_metrics": 2,
        "scan_history": 2,
    }



# ==========================================================
# Error sanitization tests
# ==========================================================

@pytest.mark.parametrize(
    "field",
    [
        "asset_type",
        "status",
        "nist_code",
    ],
)
def test_day4_invalid_values_not_reflected(
    client,
    seeded_db,
    mock_payload,
    field,
):

    secret = "SYNTHETIC_SENSITIVE_VALUE_12345"

    mock_payload["checks"][0][field] = secret

    response = assert_rejected_payload(
        client,
        seeded_db,
        mock_payload,
        422,
    )

    assert secret not in response.text


def test_day4_invalid_details_not_reflected(
    client,
    seeded_db,
    mock_payload,
):

    secret = "SYNTHETIC_PRIVATE_DETAILS"

    mock_payload["checks"][0]["details"] = {
        "credential": secret
    }

    response = assert_rejected_payload(
        client,
        seeded_db,
        mock_payload,
        422,
    )

    assert secret not in response.text

    errors = assert_safe_validation_response(
        response
    )

    assert any(
        error["loc"] == [
            "body",
            "checks",
            0,
            "details",
        ]
        for error in errors
    )


@pytest.mark.parametrize(
    "location",
    ["request", "check"],
)
def test_day4_unknown_field_names_not_reflected(
    client,
    seeded_db,
    mock_payload,
    location,
):

    secret_key = "SYNTHETIC_SECRET_FIELD_NAME"

    secret_value = "SYNTHETIC_SECRET_FIELD_VALUE"

    target = (
        mock_payload
        if location == "request"
        else mock_payload["checks"][0]
    )

    target[secret_key] = secret_value

    response = assert_rejected_payload(
        client,
        seeded_db,
        mock_payload,
        422,
    )

    assert secret_key not in response.text

    assert secret_value not in response.text


def test_day4_validation_error_count_is_bounded(
    client,
    seeded_db,
    mock_payload,
):

    for index in range(100):

        mock_payload[
            f"synthetic_unknown_field_{index}"
        ] = "SYNTHETIC_PRIVATE_VALUE"

    response = assert_rejected_payload(
        client,
        seeded_db,
        mock_payload,
        422,
    )

    errors = assert_safe_validation_response(
        response
    )

    assert len(errors) == 50

    assert "synthetic_unknown_field_" not in response.text

    assert "SYNTHETIC_PRIVATE_VALUE" not in response.text


@pytest.mark.parametrize(
    "body",
    [
        '{"source":',
        '{"source":"SYNTHETIC_JSON_SECRET",',
        '{"checks":[}',
        '{"source":"aws_scanner","checks":[',
    ],
)
def test_day4_malformed_json_sanitized(
    client,
    seeded_db,
    body,
):

    before = database_snapshot(seeded_db)

    response = client.post(
        INGEST_URL,
        content=body.encode("utf-8"),
        headers={
            "Content-Type": "application/json"
        },
    )

    errors = assert_safe_validation_response(
        response
    )

    assert any(
        error["type"] == "json_invalid"
        for error in errors
    )

    assert "SYNTHETIC_JSON_SECRET" not in response.text

    assert database_snapshot(seeded_db) == before


def test_day4_unpaired_surrogate_details_rejected(
    client,
    seeded_db,
    mock_payload,
):

    before = database_snapshot(seeded_db)

    mock_payload["checks"][0]["details"] = (
        "\ud800"
    )

    body = json.dumps(
        mock_payload,
        ensure_ascii=True,
    )

    response = client.post(
        INGEST_URL,
        content=body.encode("utf-8"),
        headers={
            "Content-Type": "application/json"
        },
    )

    assert_safe_validation_response(response)

    assert "\\ud800" not in response.text.lower()

    assert database_snapshot(seeded_db) == before


def test_day4_unpaired_surrogate_key_sanitized(
    client,
    seeded_db,
    mock_payload,
):

    before = database_snapshot(seeded_db)

    mock_payload["\ud800"] = (
        "SYNTHETIC_SURROGATE_SECRET"
    )

    body = json.dumps(
        mock_payload,
        ensure_ascii=True,
    )

    response = client.post(
        INGEST_URL,
        content=body.encode("utf-8"),
        headers={
            "Content-Type": "application/json"
        },
    )

    assert_safe_validation_response(response)

    assert "SYNTHETIC_SURROGATE_SECRET" not in response.text

    assert "\\ud800" not in response.text.lower()

    assert database_snapshot(seeded_db) == before


def test_day4_unknown_nist_response_is_generic(
    client,
    seeded_db,
    mock_payload,
):

    mock_payload["checks"][0]["nist_code"] = (
        "PR.ZZ-99"
    )

    response = assert_rejected_payload(
        client,
        seeded_db,
        mock_payload,
        400,
    )

    assert "PR.ZZ-99" not in response.text

    assert response.json() == {
        "detail": (
            "One or more NIST subcategory "
            "codes are unknown."
        )
    }


def test_day4_conflict_response_is_generic(
    client,
    seeded_db,
    mock_payload,
):

    submit_payload(client, mock_payload)

    modified = deepcopy(mock_payload)

    secret = "SYNTHETIC_PRIVATE_ASSET_NAME"

    modified["checks"][0]["asset_name"] = secret

    response = assert_rejected_payload(
        client,
        seeded_db,
        modified,
        409,
    )

    assert secret not in response.text

    assert response.json() == {
        "detail": "Conflicting metadata for asset identity."
    }


def test_day4_scanner_supplied_timestamps_rejected(
    client,
    seeded_db,
    mock_payload,
):

    mock_payload["checks"][0]["checked_at"] = (
        "2000-01-01T00:00:00Z"
    )

    response = assert_rejected_payload(
        client,
        seeded_db,
        mock_payload,
        422,
    )

    assert "2000-01-01T00:00:00Z" not in response.text



# ==========================================================
# UTC timestamp verification
# ==========================================================

def utc_timestamp_now():

    from datetime import datetime, timezone

    return datetime.now(
        timezone.utc
    ).replace(tzinfo=None)


def test_day4_scan_received_at_is_utc(
    client,
    seeded_db,
    mock_payload,
):

    before = utc_timestamp_now()

    result = submit_payload(
        client,
        mock_payload,
    )

    after = utc_timestamp_now()

    with seeded_db() as db:

        scan = db.get(
            ScanHistory,
            result["scan_id"],
        )

        assert scan is not None

        assert scan.received_at is not None

        assert scan.received_at.tzinfo is None

        assert before <= scan.received_at <= after


def test_day4_asset_created_at_is_utc(
    client,
    seeded_db,
    mock_payload,
):

    before = utc_timestamp_now()

    submit_payload(client, mock_payload)

    after = utc_timestamp_now()

    with seeded_db() as db:

        assets = db.scalars(
            select(Asset)
        ).all()

        assert len(assets) == 2

        for asset in assets:

            assert asset.created_at is not None

            assert asset.created_at.tzinfo is None

            assert before <= asset.created_at <= after


def test_day4_raw_check_checked_at_is_utc(
    client,
    seeded_db,
    mock_payload,
):

    before = utc_timestamp_now()

    submit_payload(client, mock_payload)

    after = utc_timestamp_now()

    with seeded_db() as db:

        checks = db.scalars(
            select(RawCheck)
        ).all()

        assert len(checks) == 3

        for check in checks:

            assert check.checked_at is not None

            assert check.checked_at.tzinfo is None

            assert before <= check.checked_at <= after


def test_day4_replay_preserves_asset_creation_time(
    client,
    seeded_db,
    mock_payload,
):

    submit_payload(client, mock_payload)

    with seeded_db() as db:

        before = {
            asset.id: asset.created_at
            for asset in db.scalars(
                select(Asset)
            ).all()
        }

    submit_payload(client, mock_payload)

    with seeded_db() as db:

        after = {
            asset.id: asset.created_at
            for asset in db.scalars(
                select(Asset)
            ).all()
        }

    assert after == before


def test_day4_replay_generates_new_scan_timestamp(
    client,
    seeded_db,
    mock_payload,
):

    first = submit_payload(
        client,
        mock_payload,
    )

    before = utc_timestamp_now()

    second = submit_payload(
        client,
        mock_payload,
    )

    after = utc_timestamp_now()

    with seeded_db() as db:

        first_scan = db.get(
            ScanHistory,
            first["scan_id"],
        )

        second_scan = db.get(
            ScanHistory,
            second["scan_id"],
        )

        assert first_scan is not None

        assert second_scan is not None

        assert first_scan.id != second_scan.id

        assert (
            first_scan.received_at
            <= second_scan.received_at
        )

        assert (
            before
            <= second_scan.received_at
            <= after
        )


@pytest.mark.parametrize(
    "field",
    [
        "scan_id",
        "received_at",
        "created_at",
        "checked_at",
    ],
)
def test_day4_backend_managed_fields_rejected(
    client,
    seeded_db,
    mock_payload,
    field,
):

    mock_payload[field] = "scanner_controlled_value"

    assert_rejected_payload(
        client,
        seeded_db,
        mock_payload,
        422,
    )

# ==========================================================
# Day 4 Phase 12: HTTP parsing security regression tests
# ==========================================================


@pytest.mark.parametrize(
    "body, content_type, expected_status",
    [
        pytest.param(
            b"",
            "application/json",
            422,
            id="empty-body",
        ),
        pytest.param(
            b'{"source":',
            "application/json",
            422,
            id="malformed-json",
        ),
        pytest.param(
            b'{"source":"\xff"}',
            "application/json",
            400,
            id="invalid-utf8-byte",
        ),
        pytest.param(
            b'{"source":"\xc3\x28"}',
            "application/json",
            400,
            id="invalid-utf8-sequence",
        ),
        pytest.param(
            b'{"source":"\xe2\x82',
            "application/json",
            400,
            id="truncated-utf8",
        ),
        pytest.param(
            b'{"source":"SYNTHETIC_HTTP_SECRET\xff"}',
            "application/json",
            400,
            id="invalid-utf8-sensitive-input",
        ),
        pytest.param(
            b'{"source":"\x00"}',
            "application/json",
            422,
            id="raw-null-byte",
        ),
        pytest.param(
            b"null",
            "application/json",
            422,
            id="json-null",
        ),
        pytest.param(
            b"[]",
            "application/json",
            422,
            id="json-array",
        ),
        pytest.param(
            b"123",
            "application/json",
            422,
            id="json-number",
        ),
        pytest.param(
            b"true",
            "application/json",
            422,
            id="json-boolean",
        ),
        pytest.param(
            b"SYNTHETIC_HTTP_SECRET",
            "text/plain",
            422,
            id="plain-text",
        ),
        pytest.param(
            b"\xff\x00\xfe",
            "application/octet-stream",
            422,
            id="binary-content",
        ),
        pytest.param(
            b'{"source":"SYNTHETIC_HTTP_SECRET"}',
            "application/xml",
            422,
            id="unexpected-content-type",
        ),
    ],
)
def test_day4_phase12_http_parsing_security(
    client,
    seeded_db,
    db_engine,
    body,
    content_type,
    expected_status,
):
    """Reject malformed HTTP bodies without leaking input."""

    before = database_snapshot(seeded_db)

    response = client.post(
        INGEST_URL,
        content=body,
        headers={
            "Content-Type": content_type,
        },
    )

    assert response.status_code == expected_status

    assert response.headers["content-type"].startswith(
        "application/json"
    )

    assert "SYNTHETIC_HTTP_SECRET" not in response.text

    if expected_status == 422:

        assert_safe_validation_response(response)

    else:

        assert response.json() == {
            "detail": "There was an error parsing the body"
        }

    assert database_snapshot(seeded_db) == before

    assert_database_integrity(db_engine)

# ==========================================================
# Day 4 Phase 12: Validation sanitizer boundaries
# ==========================================================


@pytest.mark.parametrize(
    "location, expected",
    [
        (
            ["body", "checks", 0, "status"],
            ["body", "checks", 0, "status"],
        ),
        (
            ["body", "checks", 499, "status"],
            ["body", "checks", 499, "status"],
        ),
        (
            ["body", "checks", 500, "status"],
            ["body", "checks"],
        ),
        (
            ["body", "checks", -1, "status"],
            ["body", "checks"],
        ),
        (
            ["body", "checks", True, "status"],
            ["body", "checks"],
        ),
        (
            ["body", "checks", "0", "status"],
            ["body", "checks"],
        ),
        (
            ["body", "checks", 0, "SYNTHETIC_SECRET"],
            ["body", "checks", 0],
        ),
        (
            ["body", "SYNTHETIC_SECRET"],
            ["body"],
        ),
    ],
)
def test_day4_phase12_sanitizer_location_boundaries(
    location,
    expected,
):
    """Prevent untrusted error locations from being reflected."""

    from app.api.validation import sanitize_location

    assert sanitize_location(location) == expected


def test_day4_phase12_sanitizer_shared_batch_limit(
    monkeypatch,
):
    """Verify that the sanitizer uses its shared limit."""

    from app.api import validation

    from app.models.schemas import MAX_CHECKS_PER_REQUEST

    assert (
        validation.MAX_CHECKS_PER_REQUEST
        == MAX_CHECKS_PER_REQUEST
    )

    monkeypatch.setattr(
        validation,
        "MAX_CHECKS_PER_REQUEST",
        10,
    )

    assert validation.sanitize_location(
        ["body", "checks", 9, "status"]
    ) == ["body", "checks", 9, "status"]

    assert validation.sanitize_location(
        ["body", "checks", 10, "status"]
    ) == ["body", "checks"]


def test_day4_phase12_sanitizer_error_limit():
    """Limit validation output and remove submitted values."""

    from app.api.validation import (
        MAX_REPORTED_ERRORS,
        sanitize_validation_errors,
    )

    errors = [
        {
            "type": "value_error",
            "loc": ["body", "source"],
            "input": "SYNTHETIC_SECRET",
            "msg": "SYNTHETIC_SECRET",
            "ctx": {
                "error": "SYNTHETIC_SECRET",
            },
        }
        for _ in range(100)
    ]

    result = sanitize_validation_errors(errors)

    assert len(result) == MAX_REPORTED_ERRORS

    assert "SYNTHETIC_SECRET" not in str(result)

    for error in result:

        assert set(error) == {
            "type",
            "loc",
            "msg",
        }


def test_day4_phase12_sanitizer_unknown_error_type():
    """Replace unrecognized error types with safe defaults."""

    from app.api.validation import sanitize_validation_errors

    result = sanitize_validation_errors([
        {
            "type": "SYNTHETIC_SECRET",
            "loc": ["body", "SYNTHETIC_SECRET"],
            "msg": "SYNTHETIC_SECRET",
            "input": "SYNTHETIC_SECRET",
        }
    ])

    assert result == [
        {
            "type": "invalid_request",
            "loc": ["body"],
            "msg": "Invalid request value.",
        }
    ]


def test_day4_phase12_sanitizer_empty_error_list():
    """Return a controlled error when no errors are supplied."""

    from app.api.validation import sanitize_validation_errors

    assert sanitize_validation_errors([]) == [
        {
            "type": "invalid_request",
            "loc": ["body"],
            "msg": "Invalid request value.",
        }
    ]

# ==========================================================
# Day 4 Phase 12: Parameterized database operation tests
# ==========================================================


@pytest.mark.parametrize(
    "marker",
    [
        "synthetic' OR '1'='1",
        "synthetic; --",
        "O'Reilly",
        "synthetic /* comment */",
    ],
)
def test_day4_phase12_sql_like_text_preserved(
    client,
    seeded_db,
    db_engine,
    mock_payload,
    marker,
):
    """Verify that SQL-like strings remain literal data."""

    payload = deepcopy(mock_payload)

    payload["checks"] = payload["checks"][:1]

    submit_payload(client, payload)

    modified = deepcopy(payload)

    modified["source"] = marker

    check = modified["checks"][0]

    check["asset_external_id"] = marker
    check["asset_name"] = marker
    check["source_system"] = marker
    check["details"] = marker

    result = submit_payload(client, modified)

    with seeded_db() as db:

        asset = db.scalar(
            select(Asset).where(
                Asset.external_id == marker,
                Asset.source_system == marker,
            )
        )

        assert asset is not None
        assert asset.name == marker

        scan = db.get(
            ScanHistory,
            result["scan_id"],
        )

        assert scan.source == marker

        raw_check = db.scalar(
            select(RawCheck).where(
                RawCheck.scan_id == scan.id
            )
        )

        assert raw_check.details == marker
        assert raw_check.asset_id == asset.id

    assert database_counts(seeded_db) == {
        "assets": 2,
        "nist_subcategories": 12,
        "raw_checks": 2,
        "risk_metrics": 2,
        "scan_history": 2,
    }

    submit_payload(client, modified)

    assert database_counts(seeded_db) == {
        "assets": 2,
        "nist_subcategories": 12,
        "raw_checks": 3,
        "risk_metrics": 3,
        "scan_history": 3,
    }

    assert_database_integrity(db_engine)


def test_day4_phase12_sql_like_nist_code_rejected(
    client,
    seeded_db,
    db_engine,
    mock_payload,
):
    """Reject SQL-like input in structured NIST identifiers."""

    marker = "PR.AA-01' OR '1'='1"

    payload = deepcopy(mock_payload)

    payload["checks"][0]["nist_code"] = marker

    before = database_snapshot(seeded_db)

    response = client.post(
        INGEST_URL,
        json=payload,
    )

    assert_safe_validation_response(response)

    assert marker not in response.text

    assert database_snapshot(seeded_db) == before

    assert_database_integrity(db_engine)

# ============================================================
# Day 4 - Phase 13: Additional coverage and defensive testing
# ============================================================


def test_day4_phase13_rollback_failure_is_sanitized(caplog):
    """Rollback failures must produce a generic internal error."""

    import logging

    from unittest.mock import Mock

    from fastapi import HTTPException

    from app.api.ingest import rollback_ingestion

    database = Mock()

    database.rollback.side_effect = RuntimeError(
        "SYNTHETIC_ROLLBACK_SECRET"
    )

    with caplog.at_level(logging.ERROR):

        with pytest.raises(HTTPException) as captured:

            rollback_ingestion(database)

    assert captured.value.status_code == 500

    assert captured.value.detail == (
        "Unable to process ingestion request."
    )

    database.rollback.assert_called_once_with()

    assert (
        "Ingestion transaction rollback failed."
        in caplog.text
    )

    assert "SYNTHETIC_ROLLBACK_SECRET" not in caplog.text

    assert (
        "SYNTHETIC_ROLLBACK_SECRET"
        not in str(captured.value.detail)
    )

@pytest.mark.parametrize(
    "location",
    [
        None,
        "SYNTHETIC_LOCATION_SECRET",
        123,
        [],
        (),
        ("query", "SYNTHETIC_LOCATION_SECRET"),
    ],
    ids=[
        "none-location",
        "string-location",
        "integer-location",
        "empty-list",
        "empty-tuple",
        "non-body-location",
    ],
)
def test_day4_phase13_invalid_error_location(location):
    """Unexpected error locations must be safely normalized."""

    from app.api.validation import sanitize_location

    result = sanitize_location(location)

    assert result == ["body"]

    assert "SYNTHETIC_LOCATION_SECRET" not in str(result)

@pytest.mark.parametrize(
    "value",
    [
        "\ud800",
        "\udfff",
    ],
    ids=[
        "unpaired-high-surrogate",
        "unpaired-low-surrogate",
    ],
)
def test_day4_phase13_invalid_utf8_helper(value):
    """The UTF-8 helper must reject unpaired surrogates."""

    from app.models.schemas import validate_utf8_text

    with pytest.raises(
        ValueError,
        match="Text must contain valid UTF-8 characters",
    ):
        validate_utf8_text(value)

def test_day4_phase13_nist_fullmatch_validator():
    """Secondary NIST validation must reject malformed codes."""

    from app.models.schemas import RawCheckInput

    assert (
        RawCheckInput.validate_nist_code("PR.AA-01")
        == "PR.AA-01"
    )

    with pytest.raises(
        ValueError,
        match="Invalid NIST subcategory code structure",
    ):
        RawCheckInput.validate_nist_code(
            "PR.AA-01-invalid"
        )

def test_day4_phase13_non_sqlite_engine_configuration(
    monkeypatch,
):
    """Non-SQLite engines must not receive SQLite options."""

    from unittest.mock import Mock

    from sqlalchemy.engine import make_url

    from app.db import session as db_module

    database_url = (
        "postgresql://demo:demo@localhost/governx_test"
    )

    mock_engine = Mock(name="synthetic_database_engine")

    mock_create_engine = Mock(
        return_value=mock_engine
    )

    mock_listens_for = Mock()

    monkeypatch.setattr(
        db_module,
        "create_engine",
        mock_create_engine,
    )

    monkeypatch.setattr(
        db_module.event,
        "listens_for",
        mock_listens_for,
    )

    result = db_module.create_database_engine(
        database_url
    )

    assert result is mock_engine

    mock_create_engine.assert_called_once_with(
        make_url(database_url),
        pool_pre_ping=True,
        echo=False,
        hide_parameters=True,
    )

    mock_listens_for.assert_not_called()


# ============================================================
# Day 4 - Phase 14: Permanent OpenAPI contract verification
# ============================================================


def test_day4_phase14_openapi_ingestion_route():
    """The versioned ingestion route must expose POST."""

    specification = app.openapi()

    assert INGEST_URL in specification["paths"]

    operation = specification["paths"][INGEST_URL]

    assert set(operation) == {"post"}

    assert "Ingestion" in operation["post"]["tags"]


def test_day4_phase14_openapi_request_contract():
    """OpenAPI must reference the correct request model."""

    specification = app.openapi()

    operation = specification["paths"][INGEST_URL]["post"]

    request_body = operation["requestBody"]

    assert request_body["required"] is True

    schema = request_body["content"][
        "application/json"
    ]["schema"]

    assert schema["$ref"] == (
        "#/components/schemas/IngestRequest"
    )

    request_schema = specification["components"][
        "schemas"
    ]["IngestRequest"]

    assert request_schema["additionalProperties"] is False

    assert set(request_schema["required"]) == {
        "source",
        "checks",
    }

    from app.models.schemas import MAX_CHECKS_PER_REQUEST

    checks = request_schema["properties"]["checks"]

    assert checks["minItems"] == 1
    assert checks["maxItems"] == MAX_CHECKS_PER_REQUEST


def test_day4_phase14_openapi_success_contract():
    """HTTP 201 must reference the ingestion response model."""

    specification = app.openapi()

    response = specification["paths"][
        INGEST_URL
    ]["post"]["responses"]["201"]

    schema = response["content"][
        "application/json"
    ]["schema"]

    assert schema["$ref"] == (
        "#/components/schemas/IngestResponse"
    )

    response_schema = specification["components"][
        "schemas"
    ]["IngestResponse"]

    assert set(response_schema["properties"]) == {
        "scan_id",
        "raw_check_count",
        "status",
        "maturity_tier",
        "risk_recalculated",
        "annualized_loss_expectancy",
        "value_at_risk",
    }

    risk_schema = response_schema["properties"][
        "risk_recalculated"
    ]

    assert risk_schema["type"] == "boolean"
    assert risk_schema["default"] is False

    for field in (
        "annualized_loss_expectancy",
        "value_at_risk",
    ):
        financial_schema = response_schema["properties"][field]

        assert {
            "type": "number",
            "minimum": 0.0,
        } in financial_schema["anyOf"]

        assert {"type": "null"} in financial_schema["anyOf"]

    maturity_schema = response_schema["properties"][
        "maturity_tier"
    ]

    assert maturity_schema.get("default") is None

    assert {
        "type": "number",
        "minimum": 0.0,
        "maximum": 4.0,
    } in maturity_schema["anyOf"]

    assert {"type": "null"} in maturity_schema["anyOf"]

    assert set(response_schema["required"]) == {
        "scan_id",
        "raw_check_count",
        "status",
    }

    assert response_schema["additionalProperties"] is False

    assert response_schema["properties"][
        "status"
    ]["const"] == "ingested"


def test_day4_phase14_openapi_response_codes():
    """All supported ingestion response codes must be documented."""

    responses = app.openapi()["paths"][
        INGEST_URL
    ]["post"]["responses"]

    assert set(responses) == {
        "201",
        "400",
        "409",
        "422",
        "500",
    }


@pytest.mark.parametrize(
    "status_code",
    ["400", "409", "500"],
)
def test_day4_phase14_openapi_generic_error_contract(
    status_code,
):
    """Controlled errors must document a string detail."""

    response = app.openapi()["paths"][
        INGEST_URL
    ]["post"]["responses"][status_code]

    schema = response["content"][
        "application/json"
    ]["schema"]

    assert schema["type"] == "object"

    assert schema["required"] == ["detail"]

    assert set(schema["properties"]) == {"detail"}

    assert schema["properties"]["detail"]["type"] == (
        "string"
    )


def test_day4_phase14_openapi_sanitized_error_contract():
    """Validation documentation must exclude unsafe fields."""

    response = app.openapi()["paths"][
        INGEST_URL
    ]["post"]["responses"]["422"]

    schema = response["content"][
        "application/json"
    ]["schema"]

    assert schema["type"] == "object"
    assert schema["additionalProperties"] is False
    assert schema["required"] == ["detail"]

    assert set(schema["properties"]) == {"detail"}

    detail = schema["properties"]["detail"]

    assert detail["type"] == "array"
    assert detail["minItems"] == 1

    item = detail["items"]

    assert item["type"] == "object"
    assert item["additionalProperties"] is False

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

    assert item["properties"]["type"]["type"] == "string"
    assert item["properties"]["msg"]["type"] == "string"

    location = item["properties"]["loc"]

    assert location["type"] == "array"
    assert location["minItems"] == 1
    assert location["maxItems"] == 4

    assert {
        entry["type"]
        for entry in location["items"]["anyOf"]
    } == {"string", "integer"}


def test_day4_phase14_openapi_validation_limit():
    """The documented limit must match the runtime constant."""

    from app.api.validation import MAX_REPORTED_ERRORS

    response = app.openapi()["paths"][
        INGEST_URL
    ]["post"]["responses"]["422"]

    schema = response["content"][
        "application/json"
    ]["schema"]

    assert schema["properties"][
        "detail"
    ]["maxItems"] == MAX_REPORTED_ERRORS


def test_day4_phase14_runtime_openapi_consistency(
    client,
    seeded_db,
    mock_payload,
):
    """Actual validation errors must match the documented shape."""

    payload = deepcopy(mock_payload)

    del payload["checks"][0]["status"]

    before = database_snapshot(seeded_db)

    response = client.post(
        INGEST_URL,
        json=payload,
    )

    assert_safe_validation_response(response)

    specification = client.get("/openapi.json")

    assert specification.status_code == 200

    documented_schema = specification.json()["paths"][
        INGEST_URL
    ]["post"]["responses"]["422"]["content"][
        "application/json"
    ]["schema"]

    body = response.json()

    assert set(body) == set(documented_schema["required"])

    detail_schema = documented_schema["properties"]["detail"]

    assert (
        detail_schema["minItems"]
        <= len(body["detail"])
        <= detail_schema["maxItems"]
    )

    item_schema = detail_schema["items"]

    for error in body["detail"]:

        assert set(error) == set(item_schema["required"])

        assert isinstance(error["type"], str)
        assert isinstance(error["msg"], str)

        location = error["loc"]

        assert isinstance(location, list)

        location_schema = item_schema["properties"]["loc"]

        assert (
            location_schema["minItems"]
            <= len(location)
            <= location_schema["maxItems"]
        )

        assert all(
            type(part) in (str, int)
            for part in location
        )

    assert database_snapshot(seeded_db) == before
