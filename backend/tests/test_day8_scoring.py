"""Day 8 maturity scoring and ingestion integration tests."""

from copy import deepcopy

import pytest

from app.models.schemas import IngestResponse
from app.services.mock_maturity_scorer import (
    compute_maturity_tier,
)
from pydantic import ValidationError


# ==========================================================
# Mock maturity scoring tests
# ==========================================================


@pytest.mark.parametrize(
    "check_results, expected",
    [
        pytest.param(
            [
                {"status": "pass", "target_tier": 3},
                {"status": "pass", "target_tier": 3},
            ],
            3.0,
            id="all-pass",
        ),
        pytest.param(
            [
                {"status": "fail", "target_tier": 4},
            ],
            0.0,
            id="all-fail",
        ),
        pytest.param(
            [
                {"status": "pass", "target_tier": 4},
                {"status": "fail", "target_tier": 4},
            ],
            2.0,
            id="mixed-pass-fail",
        ),
        pytest.param(
            [
                {"status": "pass", "target_tier": 4},
                {"status": "not_applicable", "target_tier": 3},
                {"status": "error", "target_tier": 2},
            ],
            4.0,
            id="excluded-statuses",
        ),
        pytest.param(
            [],
            0.0,
            id="empty-input",
        ),
        pytest.param(
            [
                {"status": "not_applicable", "target_tier": 3},
                {"status": "error", "target_tier": 4},
            ],
            0.0,
            id="only-excluded-statuses",
        ),
        pytest.param(
            [
                {"status": "pass", "target_tier": 3},
                {"status": "fail", "target_tier": 4},
            ],
            1.71,
            id="mixed-target-tiers",
        ),
        pytest.param(
            [{"status": "pass", "target_tier": 1}],
            1.0,
            id="minimum-target-tier",
        ),
        pytest.param(
            [{"status": "pass", "target_tier": 4}],
            4.0,
            id="maximum-target-tier",
        ),
    ],
)
def test_mock_scoring_scenarios(check_results, expected):
    result = compute_maturity_tier(check_results)

    assert type(result) is float
    assert result == expected
    assert 0.0 <= result <= 4.0


# ==========================================================
# Defensive input validation
# ==========================================================


@pytest.mark.parametrize(
    "invalid_input",
    [
        None,
        {},
        "invalid",
        123,
        [None],
        ["invalid"],
        [123],
    ],
)
def test_scorer_rejects_invalid_input_structure(invalid_input):
    with pytest.raises(TypeError):
        compute_maturity_tier(invalid_input)


@pytest.mark.parametrize(
    "invalid_status",
    [
        "unknown",
        "PASS",
        "",
        None,
        True,
        123,
    ],
)
def test_scorer_rejects_invalid_status(invalid_status):
    with pytest.raises(ValueError):
        compute_maturity_tier([
            {
                "status": invalid_status,
                "target_tier": 3,
            }
        ])


@pytest.mark.parametrize(
    "invalid_tier",
    [
        -1,
        0,
        5,
        100,
        True,
        False,
        2.5,
        "3",
        None,
        float("nan"),
        float("inf"),
    ],
)
def test_scorer_rejects_invalid_target_tier(invalid_tier):
    with pytest.raises(ValueError):
        compute_maturity_tier([
            {
                "status": "pass",
                "target_tier": invalid_tier,
            }
        ])


@pytest.mark.parametrize(
    "incomplete_check",
    [
        {},
        {"status": "pass"},
        {"target_tier": 3},
    ],
)
def test_scorer_rejects_missing_fields(incomplete_check):
    with pytest.raises(ValueError):
        compute_maturity_tier([incomplete_check])


# ==========================================================
# Determinism and input integrity
# ==========================================================


def test_scorer_does_not_modify_input():
    results = [
        {"status": "pass", "target_tier": 3},
        {"status": "fail", "target_tier": 4},
    ]

    original = deepcopy(results)

    compute_maturity_tier(results)

    assert results == original


def test_scorer_is_deterministic():
    results = [
        {"status": "pass", "target_tier": 3},
        {"status": "fail", "target_tier": 4},
    ]

    scores = [
        compute_maturity_tier(results)
        for _ in range(10)
    ]

    assert scores == [1.71] * 10


def test_scorer_is_order_independent():
    results = [
        {"status": "pass", "target_tier": 3},
        {"status": "fail", "target_tier": 4},
        {"status": "pass", "target_tier": 2},
    ]

    assert compute_maturity_tier(results) == (
        compute_maturity_tier(list(reversed(results)))
    )


# ==========================================================
# Ingestion response schema tests
# ==========================================================


@pytest.mark.parametrize(
    "score",
    [0.0, 1.5, 2.4, 3.0, 4.0],
)
def test_ingest_response_accepts_valid_maturity_tier(score):
    response = IngestResponse(
        scan_id=1,
        raw_check_count=3,
        status="ingested",
        maturity_tier=score,
    )

    assert response.maturity_tier == score


@pytest.mark.parametrize(
    "invalid_score",
    [
        -0.1,
        4.1,
        float("nan"),
        float("inf"),
        float("-inf"),
        "2.4",
        True,
    ],
)
def test_ingest_response_rejects_invalid_maturity_tier(
    invalid_score,
):
    with pytest.raises(ValidationError):
        IngestResponse(
            scan_id=1,
            raw_check_count=3,
            status="ingested",
            maturity_tier=invalid_score,
        )


def test_ingest_response_backward_compatibility():
    response = IngestResponse(
        scan_id=1,
        raw_check_count=3,
        status="ingested",
    )

    assert response.maturity_tier is None


def test_ingest_response_serializes_maturity_tier():
    response = IngestResponse(
        scan_id=1,
        raw_check_count=3,
        status="ingested",
        maturity_tier=2.4,
    )

    assert response.model_dump() == {
        "scan_id": 1,
        "raw_check_count": 3,
        "status": "ingested",
        "maturity_tier": 2.4,
        "risk_recalculated": False,
        "annualized_loss_expectancy": None,
        "value_at_risk": None,
    }


# ==========================================================
# API and database integration imports
# ==========================================================

import json
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import ingest as ingest_module
from app.core.config import settings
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


BACKEND_ROOT = Path(__file__).resolve().parents[1]

INGEST_URL = f"{settings.API_PREFIX}/ingest"


# ==========================================================
# Isolated integration test fixtures
# ==========================================================


@pytest.fixture
def scoring_session_factory():
    """Create an isolated database for scoring tests."""

    engine = create_database_engine(
        "sqlite:///:memory:"
    )

    try:
        assert isinstance(engine.pool, StaticPool)

        Base.metadata.create_all(bind=engine)

        factory = sessionmaker(
            bind=engine,
            class_=Session,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )

        matrix = json.loads(
            (
                BACKEND_ROOT
                / "data"
                / "nist_matrix.json"
            ).read_text(encoding="utf-8")
        )

        with factory() as db:
            db.add_all([
                NISTSubcategory(**record)
                for record in matrix
            ])

            db.commit()

        yield factory

    finally:
        engine.dispose()


@pytest.fixture
def scoring_client(
    scoring_session_factory,
    monkeypatch,
):
    """Route ingestion requests to the isolated database."""

    def override_get_db():
        with scoring_session_factory() as db:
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
        yield client


@pytest.fixture
def scoring_payload():
    """Load an existing validated scanner payload."""

    return json.loads(
        (
            BACKEND_ROOT
            / "data"
            / "mock_scan_payload.json"
        ).read_text(encoding="utf-8")
    )


# ==========================================================
# Integration test helpers
# ==========================================================


def expected_scan_score(factory, payload):
    """Calculate expected score using seeded target tiers."""

    with factory() as db:
        target_tiers = dict(
            db.execute(
                select(
                    NISTSubcategory.code,
                    NISTSubcategory.target_tier,
                )
            ).all()
        )

    results = [
        {
            "status": check["status"],
            "target_tier": target_tiers[
                check["nist_code"]
            ],
        }
        for check in payload["checks"]
    ]

    return compute_maturity_tier(results)


def scoring_database_counts(factory):
    """Return counts of transactional ingestion records."""

    models = {
        "assets": Asset,
        "raw_checks": RawCheck,
        "risk_metrics": RiskMetric,
        "scan_history": ScanHistory,
    }

    with factory() as db:
        return {
            name: db.scalar(
                select(func.count()).select_from(model)
            )
            for name, model in models.items()
        }


# ==========================================================
# Successful ingestion and score persistence
# ==========================================================


def test_ingestion_returns_maturity_tier(
    scoring_client,
    scoring_payload,
    scoring_session_factory,
):
    expected = expected_scan_score(
        scoring_session_factory,
        scoring_payload,
    )

    response = scoring_client.post(
        INGEST_URL,
        json=scoring_payload,
    )

    assert response.status_code == 201, response.text

    result = response.json()

    assert result["status"] == "ingested"
    assert result["maturity_tier"] == expected

    assert result["raw_check_count"] == len(
        scoring_payload["checks"]
    )


def test_ingestion_persists_risk_metric(
    scoring_client,
    scoring_payload,
    scoring_session_factory,
):
    response = scoring_client.post(
        INGEST_URL,
        json=scoring_payload,
    )

    assert response.status_code == 201, response.text

    result = response.json()

    with scoring_session_factory() as db:
        metric = db.scalar(
            select(RiskMetric).where(
                RiskMetric.scan_id == result["scan_id"]
            )
        )

        assert metric is not None

        assert metric.overall_maturity_tier == (
            result["maturity_tier"]
        )

        assert metric.annualized_loss_expectancy is None
        assert metric.value_at_risk is None
        assert metric.computed_at is not None


def test_every_scan_creates_one_risk_metric(
    scoring_client,
    scoring_payload,
    scoring_session_factory,
):
    scan_ids = []

    for _ in range(3):
        response = scoring_client.post(
            INGEST_URL,
            json=scoring_payload,
        )

        assert response.status_code == 201, response.text

        scan_ids.append(
            response.json()["scan_id"]
        )

    assert len(set(scan_ids)) == 3

    with scoring_session_factory() as db:
        metrics = db.scalars(
            select(RiskMetric)
        ).all()

        assert len(metrics) == 3

        assert {
            metric.scan_id
            for metric in metrics
        } == set(scan_ids)


def test_each_scan_recalculates_maturity(
    scoring_client,
    scoring_payload,
):
    passed_payload = deepcopy(scoring_payload)
    failed_payload = deepcopy(scoring_payload)

    for check in passed_payload["checks"]:
        check["status"] = "pass"

    for check in failed_payload["checks"]:
        check["status"] = "fail"

    first = scoring_client.post(
        INGEST_URL,
        json=passed_payload,
    )

    second = scoring_client.post(
        INGEST_URL,
        json=failed_payload,
    )

    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text

    assert first.json()["maturity_tier"] > 0.0
    assert second.json()["maturity_tier"] == 0.0

    assert first.json()["scan_id"] != (
        second.json()["scan_id"]
    )


# ==========================================================
# Scoring contract integration
# ==========================================================


def test_scorer_receives_database_target_tiers(
    scoring_client,
    scoring_payload,
    scoring_session_factory,
    monkeypatch,
):
    captured = []

    def capture_scorer(check_results):
        captured.append(deepcopy(check_results))
        return compute_maturity_tier(check_results)

    monkeypatch.setattr(
        ingest_module,
        "compute_maturity_tier",
        capture_scorer,
    )

    response = scoring_client.post(
        INGEST_URL,
        json=scoring_payload,
    )

    assert response.status_code == 201, response.text

    assert len(captured) == 1

    with scoring_session_factory() as db:
        target_tiers = dict(
            db.execute(
                select(
                    NISTSubcategory.code,
                    NISTSubcategory.target_tier,
                )
            ).all()
        )

    expected = [
        {
            "status": check["status"],
            "target_tier": target_tiers[
                check["nist_code"]
            ],
        }
        for check in scoring_payload["checks"]
    ]

    assert captured[0] == expected


# ==========================================================
# Transaction rollback and error sanitization
# ==========================================================


def test_scoring_failure_rolls_back_entire_scan(
    scoring_client,
    scoring_payload,
    scoring_session_factory,
    monkeypatch,
):
    before = scoring_database_counts(
        scoring_session_factory
    )

    def failing_scorer(check_results):
        raise RuntimeError(
            "PRIVATE_SCORER_FAILURE"
        )

    monkeypatch.setattr(
        ingest_module,
        "compute_maturity_tier",
        failing_scorer,
    )

    response = scoring_client.post(
        INGEST_URL,
        json=scoring_payload,
    )

    assert response.status_code == 500

    assert response.json() == {
        "detail": "Unable to process ingestion request."
    }

    assert "PRIVATE_SCORER_FAILURE" not in response.text

    after = scoring_database_counts(
        scoring_session_factory
    )

    assert after == before


@pytest.mark.parametrize(
    "invalid_score",
    [
        -0.1,
        4.1,
        float("nan"),
        float("inf"),
        float("-inf"),
        "2.4",
        True,
        None,
        2,
    ],
)
def test_invalid_scorer_output_rolls_back_scan(
    invalid_score,
    scoring_client,
    scoring_payload,
    scoring_session_factory,
    monkeypatch,
):
    before = scoring_database_counts(
        scoring_session_factory
    )

    def invalid_scorer(check_results):
        return invalid_score

    monkeypatch.setattr(
        ingest_module,
        "compute_maturity_tier",
        invalid_scorer,
    )

    response = scoring_client.post(
        INGEST_URL,
        json=scoring_payload,
    )

    assert response.status_code == 500

    assert response.json() == {
        "detail": "Unable to process ingestion request."
    }

    after = scoring_database_counts(
        scoring_session_factory
    )

    assert after == before


def test_unknown_nist_code_does_not_trigger_scoring(
    scoring_client,
    scoring_payload,
    scoring_session_factory,
    monkeypatch,
):
    before = scoring_database_counts(
        scoring_session_factory
    )

    calls = []

    def tracking_scorer(check_results):
        calls.append(check_results)
        return 2.0

    monkeypatch.setattr(
        ingest_module,
        "compute_maturity_tier",
        tracking_scorer,
    )

    scoring_payload["checks"][0]["nist_code"] = (
        "PR.ZZ-99"
    )

    response = scoring_client.post(
        INGEST_URL,
        json=scoring_payload,
    )

    assert response.status_code == 400
    assert calls == []

    assert scoring_database_counts(
        scoring_session_factory
    ) == before


def test_failed_scan_preserves_previous_successful_scan(
    scoring_client,
    scoring_payload,
    scoring_session_factory,
    monkeypatch,
):
    successful = scoring_client.post(
        INGEST_URL,
        json=scoring_payload,
    )

    assert successful.status_code == 201, successful.text

    before = scoring_database_counts(
        scoring_session_factory
    )

    def failing_scorer(check_results):
        raise RuntimeError("Scoring failure")

    monkeypatch.setattr(
        ingest_module,
        "compute_maturity_tier",
        failing_scorer,
    )

    failed = scoring_client.post(
        INGEST_URL,
        json=scoring_payload,
    )

    assert failed.status_code == 500

    assert scoring_database_counts(
        scoring_session_factory
    ) == before

    with scoring_session_factory() as db:
        metric = db.scalar(
            select(RiskMetric).where(
                RiskMetric.scan_id
                == successful.json()["scan_id"]
            )
        )

        assert metric is not None

        assert metric.overall_maturity_tier == (
            successful.json()["maturity_tier"]
        )
