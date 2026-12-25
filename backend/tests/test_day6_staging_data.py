"""Day 6 tests for the GovernX synthetic staging environment."""

import json
from collections import Counter
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.ingest import ingest_scan
from app.core.config import settings
from app.db.base import Base
from app.db.session import create_database_engine, get_db
from app.main import app
from app.models.models import (
    Asset,
    NISTSubcategory,
    RawCheck,
    ScanHistory,
)
from app.models.schemas import IngestRequest

from scripts.load_staging_dataset import (
    ensure_staging_database,
    STAGING_DB_PATH,
)


ROOT = Path(__file__).resolve().parents[1]
DATASET_PATH = ROOT / "data" / "staging_dataset.json"
MATRIX_PATH = ROOT / "data" / "nist_matrix.json"


@pytest.fixture
def dataset():
    """Return a fresh copy of the synthetic dataset."""

    return json.loads(
        DATASET_PATH.read_text(encoding="utf-8")
    )


@pytest.fixture
def matrix():
    """Return the existing NIST seed matrix."""

    return json.loads(
        MATRIX_PATH.read_text(encoding="utf-8")
    )


@pytest.fixture
def staging_db(matrix):
    """Create an isolated, seeded in-memory database."""

    engine = create_database_engine("sqlite:///:memory:")

    Base.metadata.create_all(engine)

    try:
        with Session(engine) as db:

            for entry in matrix:
                db.add(NISTSubcategory(**entry))

            db.commit()

            yield db

    finally:
        engine.dispose()


@pytest.fixture
def staging_client(staging_db):
    """Expose the isolated database through FastAPI."""

    def override_get_db():
        yield staging_db

    previous = app.dependency_overrides.copy()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            yield client

    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


# ==========================================================
# Dataset validation
# ==========================================================


def test_staging_dataset_exists():
    assert DATASET_PATH.is_file()
    assert DATASET_PATH.stat().st_size > 0


def test_staging_dataset_valid_json(dataset):
    assert isinstance(dataset, dict)
    assert dataset["source"] == "staging_sample_data"
    assert isinstance(dataset["checks"], list)


def test_staging_dataset_matches_ingestion_schema(dataset):
    payload = IngestRequest.model_validate(dataset)

    assert len(payload.checks) == 15


def test_staging_dataset_covers_all_nist_functions(dataset):
    functions = {
        check["nist_code"].split(".")[0]
        for check in dataset["checks"]
    }

    assert functions == {
        "GV", "ID", "PR", "DE", "RS", "RC"
    }


def test_staging_dataset_contains_six_assets(dataset):
    assets = {
        (
            check["source_system"],
            check["asset_external_id"],
        )
        for check in dataset["checks"]
    }

    assert len(assets) == 6


def test_staging_dataset_covers_five_asset_types(dataset):
    asset_types = {
        check["asset_type"]
        for check in dataset["checks"]
    }

    assert asset_types == {
        "aws_ec2",
        "aws_iam_user",
        "aws_s3_bucket",
        "endpoint",
        "ad_policy",
    }


def test_staging_dataset_status_distribution(dataset):
    statuses = Counter(
        check["status"]
        for check in dataset["checks"]
    )

    assert statuses == {
        "pass": 8,
        "fail": 5,
        "error": 1,
        "not_applicable": 1,
    }


def test_staging_dataset_codes_exist_in_seed_matrix(
    dataset,
    matrix,
):
    seeded_codes = {
        entry["code"]
        for entry in matrix
    }

    used_codes = {
        check["nist_code"]
        for check in dataset["checks"]
    }

    assert used_codes <= seeded_codes


def test_staging_dataset_has_no_duplicate_checks(dataset):
    identities = [
        (
            check["source_system"],
            check["asset_external_id"],
            check["nist_code"],
        )
        for check in dataset["checks"]
    ]

    assert len(identities) == len(set(identities))


# ==========================================================
# Database isolation
# ==========================================================


def test_loader_rejects_development_database(
    monkeypatch,
):
    monkeypatch.setattr(
        settings,
        "DATABASE_URL",
        f"sqlite:///{ROOT / 'governx.db'}",
    )

    with pytest.raises(
        RuntimeError,
        match="Unsafe database destination",
    ):
        ensure_staging_database()


def test_loader_rejects_memory_database(monkeypatch):
    monkeypatch.setattr(
        settings,
        "DATABASE_URL",
        "sqlite:///:memory:",
    )

    with pytest.raises(RuntimeError):
        ensure_staging_database()


def test_loader_rejects_non_sqlite_database(monkeypatch):
    monkeypatch.setattr(
        settings,
        "DATABASE_URL",
        "postgresql://localhost/governx",
    )

    with pytest.raises(
        RuntimeError,
        match="isolated SQLite database",
    ):
        ensure_staging_database()


def test_loader_accepts_dedicated_staging_path(
    monkeypatch,
    tmp_path,
):
    import scripts.load_staging_dataset as loader

    isolated_path = tmp_path / STAGING_DB_PATH.name

    monkeypatch.setattr(
        loader,
        "STAGING_DB_PATH",
        isolated_path,
    )

    monkeypatch.setattr(
        settings,
        "DATABASE_URL",
        f"sqlite:///{isolated_path}",
    )

    ensure_staging_database()


# ==========================================================
# Transactional ingestion
# ==========================================================


def test_staging_dataset_ingestion(dataset, staging_db):
    payload = IngestRequest.model_validate(dataset)

    result = ingest_scan(payload, staging_db)

    assert result.status == "ingested"
    assert result.raw_check_count == 15

    assert staging_db.scalar(
        select(func.count()).select_from(Asset)
    ) == 6

    assert staging_db.scalar(
        select(func.count()).select_from(RawCheck)
    ) == 15

    assert staging_db.scalar(
        select(func.count()).select_from(ScanHistory)
    ) == 1


def test_repeated_ingestion_reuses_assets(
    dataset,
    staging_db,
):
    payload = IngestRequest.model_validate(dataset)

    first = ingest_scan(payload, staging_db)
    second = ingest_scan(payload, staging_db)

    assert first.scan_id != second.scan_id

    assert staging_db.scalar(
        select(func.count()).select_from(Asset)
    ) == 6

    assert staging_db.scalar(
        select(func.count()).select_from(RawCheck)
    ) == 30

    assert staging_db.scalar(
        select(func.count()).select_from(ScanHistory)
    ) == 2


# ==========================================================
# Dashboard integration
# ==========================================================


def test_staging_pillars_endpoint(
    dataset,
    staging_db,
    staging_client,
):
    ingest_scan(
        IngestRequest.model_validate(dataset),
        staging_db,
    )

    response = staging_client.get("/api/v1/pillars")

    assert response.status_code == 200

    pillars = response.json()

    assert len(pillars) == 6

    assert sum(
        pillar["total"] for pillar in pillars
    ) == 15

    assert sum(
        pillar["pass_count"] for pillar in pillars
    ) == 8

    assert sum(
        pillar["fail_count"] for pillar in pillars
    ) == 5

    assert sum(
        pillar["error_count"] for pillar in pillars
    ) == 1

    assert sum(
        pillar["not_applicable_count"]
        for pillar in pillars
    ) == 1

    protect = next(
        pillar for pillar in pillars
        if pillar["function"] == "Protect"
    )

    assert protect["total"] == 7
    assert protect["pass_count"] == 3
    assert protect["fail_count"] == 4


def test_staging_findings_endpoint(
    dataset,
    staging_db,
    staging_client,
):
    ingest_scan(
        IngestRequest.model_validate(dataset),
        staging_db,
    )

    response = staging_client.get(
        "/api/v1/findings"
    )

    assert response.status_code == 200

    body = response.json()

    assert body["total"] == 15
    assert len(body["results"]) == 15


def test_staging_failed_findings_filter(
    dataset,
    staging_db,
    staging_client,
):
    ingest_scan(
        IngestRequest.model_validate(dataset),
        staging_db,
    )

    response = staging_client.get(
        "/api/v1/findings",
        params={"status": "fail"},
    )

    assert response.status_code == 200

    body = response.json()

    assert body["total"] == 5

    assert all(
        finding["status"] == "fail"
        for finding in body["results"]
    )


def test_staging_combined_filters(
    dataset,
    staging_db,
    staging_client,
):
    ingest_scan(
        IngestRequest.model_validate(dataset),
        staging_db,
    )

    response = staging_client.get(
        "/api/v1/findings",
        params={
            "status": "fail",
            "function": "Protect",
        },
    )

    assert response.status_code == 200

    body = response.json()

    assert body["total"] == 4

    assert all(
        finding["status"] == "fail"
        and finding["nist_function"] == "Protect"
        for finding in body["results"]
    )


def test_staging_findings_pagination(
    dataset,
    staging_db,
    staging_client,
):
    ingest_scan(
        IngestRequest.model_validate(dataset),
        staging_db,
    )

    first = staging_client.get(
        "/api/v1/findings",
        params={"limit": 5, "offset": 0},
    )

    second = staging_client.get(
        "/api/v1/findings",
        params={"limit": 5, "offset": 5},
    )

    assert first.status_code == 200
    assert second.status_code == 200

    page_one = first.json()
    page_two = second.json()

    assert page_one["total"] == 15
    assert page_two["total"] == 15

    assert len(page_one["results"]) == 5
    assert len(page_two["results"]) == 5

    first_ids = {
        item["id"]
        for item in page_one["results"]
    }

    second_ids = {
        item["id"]
        for item in page_two["results"]
    }

    assert first_ids.isdisjoint(second_ids)


def test_staging_dashboard_uses_latest_checks(
    dataset,
    staging_db,
    staging_client,
):
    payload = IngestRequest.model_validate(dataset)

    ingest_scan(payload, staging_db)
    ingest_scan(payload, staging_db)

    response = staging_client.get(
        "/api/v1/findings"
    )

    assert response.status_code == 200
    assert response.json()["total"] == 15
