"""Day 7 PostgreSQL integration and API contract tests."""

import json
import os

from collections import Counter
from copy import deepcopy
from pathlib import Path

import pytest

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.db.session import create_database_engine, get_db
from app.main import app
from app.models.models import (
    Asset,
    NISTSubcategory,
    RawCheck,
    RiskMetric,
    ScanHistory,
)
from app.models.schemas import (
    PillarSummary,
    FindingOut,
    FindingsPage,
)


ROOT = Path(__file__).resolve().parents[1]

TEST_DATABASE = "governx_week1_test"

INGEST_URL = "/api/v1/ingest"
PILLARS_URL = "/api/v1/pillars"
FINDINGS_URL = "/api/v1/findings"

MODELS = (
    Asset,
    NISTSubcategory,
    RawCheck,
    RiskMetric,
    ScanHistory,
)


# ==========================================================
# PostgreSQL fixtures
# ==========================================================


@pytest.fixture(scope="module")
def pg_engine():

    database_url = os.getenv(
        "GOVERNX_TEST_DATABASE_URL"
    )

    if not database_url:
        pytest.skip(
            "PostgreSQL integration tests not enabled"
        )

    url = make_url(database_url)

    if (
        url.get_backend_name() != "postgresql"
        or url.host != "127.0.0.1"
        or url.database != TEST_DATABASE
    ):
        pytest.fail(
            "Unsafe PostgreSQL test database destination"
        )

    engine = create_database_engine(database_url)

    try:
        with engine.connect() as connection:

            actual = connection.execute(
                text("SELECT current_database()")
            ).scalar_one()

            assert actual == TEST_DATABASE

            # Refuse to test against a populated database.
            for model in MODELS:

                count = connection.execute(
                    select(func.count())
                    .select_from(model)
                ).scalar_one()

                assert count == 0, (
                    "Test database must be empty"
                )

        yield engine

    finally:
        engine.dispose()


@pytest.fixture
def pg_env(pg_engine, monkeypatch):

    with pg_engine.connect() as connection:

        transaction = connection.begin()

        factory = sessionmaker(
            bind=connection,
            autoflush=False,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )

        try:
            matrix = json.loads(
                (ROOT / "data/nist_matrix.json")
                .read_text(encoding="utf-8")
            )

            with factory() as db:
                db.add_all([
                    NISTSubcategory(**record)
                    for record in matrix
                ])
                db.commit()

            def override_get_db():
                with factory() as db:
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

            with TestClient(app) as client:
                yield client, factory

        finally:
            if transaction.is_active:
                transaction.rollback()


@pytest.fixture
def payload():

    return json.loads(
        (ROOT / "data/staging_dataset.json")
        .read_text(encoding="utf-8")
    )


# ==========================================================
# Test helpers
# ==========================================================


def snapshot(factory):

    with factory() as db:
        return {
            model.__tablename__: [
                tuple(row)
                for row in db.execute(
                    select(model.__table__)
                    .order_by(model.__table__.c.id)
                )
            ]
            for model in MODELS
        }


def count(factory, model):

    with factory() as db:
        return db.scalar(
            select(func.count()).select_from(model)
        )


def ingest(client, payload):

    response = client.post(
        INGEST_URL,
        json=payload,
    )

    assert response.status_code == 201, response.text

    body = response.json()

    assert body["status"] == "ingested"
    assert body["raw_check_count"] == len(
        payload["checks"]
    )
    assert body["scan_id"] > 0

    return body


def findings(client, **params):

    response = client.get(
        FINDINGS_URL,
        params=params,
    )

    assert response.status_code == 200

    return response.json()


# ==========================================================
# PG-001: PostgreSQL connectivity
# ==========================================================


def test_pg001_connectivity(pg_engine):

    assert pg_engine.dialect.name == "postgresql"

    with pg_engine.connect() as connection:

        assert connection.execute(
            text("SELECT 1")
        ).scalar_one() == 1

        assert connection.execute(
            text("SELECT current_database()")
        ).scalar_one() == TEST_DATABASE


# ==========================================================
# PG-002: Alembic migration consistency
# ==========================================================


def test_pg002_migration_head(pg_engine):

    config = Config(str(ROOT / "alembic.ini"))

    config.set_main_option(
        "script_location",
        str(ROOT / "alembic"),
    )

    expected = set(
        ScriptDirectory.from_config(config).get_heads()
    )

    with pg_engine.connect() as connection:

        actual = set(
            connection.execute(
                text(
                    "SELECT version_num "
                    "FROM alembic_version"
                )
            ).scalars()
        )

    assert actual == expected


# ==========================================================
# PG-003: NIST matrix persistence
# ==========================================================


def test_pg003_nist_matrix(pg_env):

    _, factory = pg_env

    with factory() as db:

        rows = db.scalars(
            select(NISTSubcategory)
        ).all()

    assert len(rows) == 12

    assert Counter(
        row.function for row in rows
    ) == {
        "Govern": 2,
        "Identify": 2,
        "Protect": 2,
        "Detect": 2,
        "Respond": 2,
        "Recover": 2,
    }


# ==========================================================
# PG-004: Successful ingestion
# ==========================================================


def test_pg004_ingestion(pg_env, payload):

    client, factory = pg_env

    result = ingest(client, payload)

    assert count(factory, Asset) == 6
    assert count(factory, RawCheck) == 15
    assert count(factory, ScanHistory) == 1
    # Day 8: every successful ingestion persists
    # exactly one maturity scoring record.
    assert count(factory, RiskMetric) == 1

    assert type(result["maturity_tier"]) is float
    assert 0.0 <= result["maturity_tier"] <= 4.0

    with factory() as db:

        metric = db.scalars(
            select(RiskMetric).where(
                RiskMetric.scan_id == result["scan_id"]
            )
        ).one()

        assert metric.scan_id == result["scan_id"]

        assert metric.overall_maturity_tier == (
            result["maturity_tier"]
        )

        assert metric.annualized_loss_expectancy is None
        assert metric.value_at_risk is None
        assert metric.computed_at is not None

        scan = db.get(
            ScanHistory,
            result["scan_id"],
        )

        assert scan.source == payload["source"]
        assert scan.raw_check_count == 15

        checks = db.scalars(
            select(RawCheck)
        ).all()

        assert all(
            check.scan_id == scan.id
            for check in checks
        )

        assert Counter(
            check.status.value
            for check in checks
        ) == Counter(
            check["status"]
            for check in payload["checks"]
        )


# ==========================================================
# PG-005: Asset reuse across scans
# ==========================================================


def test_pg005_asset_reuse(pg_env, payload):

    client, factory = pg_env

    first = ingest(client, payload)

    original_assets = snapshot(factory)["assets"]

    second = ingest(client, payload)

    assert first["scan_id"] != second["scan_id"]

    assert count(factory, Asset) == 6
    assert count(factory, ScanHistory) == 2
    assert count(factory, RawCheck) == 30

    assert snapshot(factory)["assets"] == original_assets


# ==========================================================
# PG-006: Unknown NIST code rollback
# ==========================================================


def test_pg006_unknown_nist_rollback(pg_env, payload):

    client, factory = pg_env

    ingest(client, payload)

    before = snapshot(factory)

    invalid = deepcopy(payload)

    invalid["checks"][-1]["nist_code"] = "PR.ZZ-99"

    response = client.post(
        INGEST_URL,
        json=invalid,
    )

    assert response.status_code == 400
    assert snapshot(factory) == before


# ==========================================================
# PG-007: Asset metadata conflict rollback
# ==========================================================


def test_pg007_metadata_conflict_rollback(
    pg_env, payload
):

    client, factory = pg_env

    ingest(client, payload)

    before = snapshot(factory)

    new_check = deepcopy(payload["checks"][0])

    new_check["asset_external_id"] = (
        "pg-rollback-new-asset"
    )

    conflict = deepcopy(payload["checks"][0])

    conflict["asset_name"] = (
        "Conflicting asset name"
    )

    response = client.post(
        INGEST_URL,
        json={
            "source": "postgresql_rollback_test",
            "checks": [new_check, conflict],
        },
    )

    assert response.status_code == 409

    # Earlier writes in the failed batch must be rolled back.
    assert snapshot(factory) == before

    # Confirm the API remains usable after rollback.
    ingest(client, payload)

    assert count(factory, RawCheck) == 30


# ==========================================================
# PG-008: Latest-check selection
# ==========================================================


def test_pg008_latest_check_selection(pg_env, payload):

    client, factory = pg_env

    check = deepcopy(payload["checks"][0])

    check["status"] = "fail"

    first = {
        "source": "postgresql_first_scan",
        "checks": [check],
    }

    ingest(client, first)

    assert findings(
        client, status="fail"
    )["total"] == 1

    second = deepcopy(first)

    second["source"] = "postgresql_second_scan"
    second["checks"][0]["status"] = "pass"

    ingest(client, second)

    assert count(factory, RawCheck) == 2

    body = findings(client)

    assert body["total"] == 1
    assert body["results"][0]["status"] == "pass"

    assert findings(
        client, status="fail"
    )["total"] == 0


# ==========================================================
# PG-009: Pillar aggregation accuracy
# ==========================================================


def test_pg009_pillar_aggregation(pg_env, payload):

    client, _ = pg_env

    ingest(client, payload)
    ingest(client, payload)

    response = client.get(PILLARS_URL)

    assert response.status_code == 200

    pillars = {
        item["function"]: item
        for item in response.json()
    }

    assert len(pillars) == 6

    assert sum(
        item["total"] for item in pillars.values()
    ) == 15

    assert sum(
        item["pass_count"] for item in pillars.values()
    ) == 8

    assert sum(
        item["fail_count"] for item in pillars.values()
    ) == 5

    assert sum(
        item["error_count"] for item in pillars.values()
    ) == 1

    assert sum(
        item["not_applicable_count"]
        for item in pillars.values()
    ) == 1

    assert pillars["Protect"]["pass_rate"] == 42.9
    assert pillars["Recover"]["pass_rate"] == 0.0
    assert pillars["Identify"]["pass_rate"] == 100.0
    assert pillars["Respond"]["pass_rate"] == 100.0


# ==========================================================
# PG-010: Findings filters and pagination
# ==========================================================


def test_pg010_findings_filters(pg_env, payload):

    client, _ = pg_env

    ingest(client, payload)

    all_findings = findings(client)

    assert all_findings["total"] == 15

    failed = findings(client, status="fail")

    assert failed["total"] == 5

    assert all(
        row["status"] == "fail"
        for row in failed["results"]
    )

    protected = findings(client, function="Protect")

    assert protected["total"] == 7

    combined = findings(
        client,
        status="fail",
        function="Protect",
    )

    assert combined["total"] == 4

    asset_id = payload["checks"][0][
        "asset_external_id"
    ]

    asset_page = findings(
        client,
        asset_external_id=asset_id,
    )

    expected_asset_count = sum(
        check["asset_external_id"] == asset_id
        for check in payload["checks"]
    )

    assert asset_page["total"] == expected_asset_count

    assert all(
        row["asset_external_id"] == asset_id
        for row in asset_page["results"]
    )

    ids = []

    for offset in range(0, 15, 4):

        page = findings(
            client,
            limit=4,
            offset=offset,
        )

        assert page["total"] == 15

        ids.extend(
            row["id"] for row in page["results"]
        )

    assert len(ids) == len(set(ids)) == 15

    assert findings(
        client, limit=4, offset=15
    )["results"] == []


# ==========================================================
# PG-011: Swagger schema examples
# ==========================================================


def test_pg011_schema_examples():

    components = app.openapi()[
        "components"
    ]["schemas"]

    models = {
        "PillarSummary": PillarSummary,
        "FindingOut": FindingOut,
        "FindingsPage": FindingsPage,
    }

    for name, model in models.items():

        examples = components[name].get(
            "examples", []
        )

        assert examples

        for example in examples:
            model.model_validate(example)


# ==========================================================
# PG-012: OpenAPI endpoint contracts
# ==========================================================


def test_pg012_openapi_contracts():

    schema = app.openapi()

    expected = {
        "/": ("get", {"200"}),
        "/health": ("get", {"200"}),
        INGEST_URL: (
            "post",
            {"201", "400", "409", "422", "500"},
        ),
        PILLARS_URL: ("get", {"200"}),
        FINDINGS_URL: ("get", {"200", "422"}),
        "/api/v1/gaps": ("get", {"200", "500"}),
    }

    for path, (method, codes) in expected.items():

        assert method in schema["paths"][path]

        assert codes <= set(
            schema["paths"][path][method]["responses"]
        )

    pillars = schema["paths"][PILLARS_URL]["get"][
        "responses"
    ]["200"]["content"]["application/json"]["schema"]

    assert pillars["type"] == "array"

    assert pillars["items"]["$ref"] == (
        "#/components/schemas/PillarSummary"
    )

    findings_schema = schema["paths"][FINDINGS_URL][
        "get"
    ]["responses"]["200"]["content"][
        "application/json"
    ]["schema"]

    assert findings_schema["$ref"] == (
        "#/components/schemas/FindingsPage"
    )
