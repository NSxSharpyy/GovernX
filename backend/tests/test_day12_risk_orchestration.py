"""Day 12 financial risk orchestration integration tests."""

import math

import pytest

from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.db.base import Base

from app.db.session import (
    create_database_engine,
    get_db,
)

from app.models.models import (
    Asset,
    NISTSubcategory,
    RawCheck,
    RiskMetric,
    ScanHistory,
)

from app.models.schemas import IngestResponse

from app.services import risk_orchestrator

from app.services.mock_risk_simulator import (
    run_risk_simulation,
)


ALE = "annualized_loss_expectancy"
VAR = "value_at_risk"


@pytest.fixture
def risk_env():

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

        db.add_all([
            NISTSubcategory(
                code="PR.AA-01",
                function="Protect",
                category="PR.AA",
                description="Test protection control",
                target_tier=3,
            ),
            NISTSubcategory(
                code="DE.CM-01",
                function="Detect",
                category="DE.CM",
                description="Test detection control",
                target_tier=3,
            ),
        ])

        db.commit()

    def override_get_db():

        with TestSession() as db:

            try:

                yield db

            except Exception:

                db.rollback()
                raise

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


def make_check(
    status,
    asset="server-01",
    code="PR.AA-01",
    asset_type="aws_ec2",
):

    return {
        "asset_external_id": asset,
        "asset_name": f"Test asset {asset}",
        "asset_type": asset_type,
        "source_system": "day12-tests",
        "nist_code": code,
        "status": status,
    }


def submit(client, *checks):

    response = client.post(
        "/api/v1/ingest",
        json={
            "source": "day12-test-scanner",
            "checks": list(checks),
        },
    )

    assert response.status_code == 201, (
        response.text
    )

    result = response.json()

    assert set(result) == {
        "scan_id",
        "raw_check_count",
        "status",
        "maturity_tier",
        "risk_recalculated",
        ALE,
        VAR,
    }

    return result


def assert_not_recalculated(result):

    assert result["risk_recalculated"] is False
    assert result[ALE] is None
    assert result[VAR] is None


def assert_recalculated(result):

    assert result["risk_recalculated"] is True

    for field in (ALE, VAR):

        value = result[field]

        assert type(value) is float
        assert math.isfinite(value)
        assert value >= 0.0


@pytest.mark.parametrize(
    "status",
    ["pass", "fail"],
)
def test_initial_scan_does_not_recalculate(
    risk_env,
    status,
):

    client, _ = risk_env

    result = submit(
        client,
        make_check(status),
    )

    assert_not_recalculated(result)


@pytest.mark.parametrize(
    "previous,current,expected",
    [
        ("pass", "fail", True),
        ("pass", "pass", False),
        ("fail", "fail", False),
        ("fail", "pass", False),
        ("error", "fail", False),
        ("not_applicable", "fail", False),
    ],
)
def test_drift_trigger_conditions(
    risk_env,
    previous,
    current,
    expected,
):

    client, _ = risk_env

    submit(client, make_check(previous))

    result = submit(
        client,
        make_check(current),
    )

    if expected:

        assert_recalculated(result)

    else:

        assert_not_recalculated(result)


def test_new_failing_asset_does_not_trigger(
    risk_env,
):

    client, _ = risk_env

    submit(client, make_check("pass"))

    result = submit(
        client,
        make_check(
            "fail",
            asset="new-server",
        ),
    )

    assert_not_recalculated(result)


def test_new_failing_control_does_not_trigger(
    risk_env,
):

    client, _ = risk_env

    submit(client, make_check("pass"))

    result = submit(
        client,
        make_check(
            "fail",
            code="DE.CM-01",
        ),
    )

    assert_not_recalculated(result)


def test_simulator_not_called_without_trigger(
    risk_env,
    monkeypatch,
):

    client, _ = risk_env

    def unexpected_simulation(*args, **kwargs):

        pytest.fail(
            "Simulator called without newly failed drift"
        )

    monkeypatch.setattr(
        risk_orchestrator,
        "run_risk_simulation",
        unexpected_simulation,
    )

    for status in (
        "fail",
        "fail",
        "pass",
        "pass",
    ):

        result = submit(
            client,
            make_check(status),
        )

        assert_not_recalculated(result)


def test_multiple_failures_trigger_one_simulation(
    risk_env,
    monkeypatch,
):

    client, _ = risk_env

    calls = []

    def simulator(controls):

        calls.append(controls)

        return {
            ALE: 125000.0,
            VAR: 200000.0,
        }

    monkeypatch.setattr(
        risk_orchestrator,
        "run_risk_simulation",
        simulator,
    )

    submit(
        client,
        make_check("pass", asset="server-01"),
        make_check("pass", asset="server-02"),
    )

    result = submit(
        client,
        make_check("fail", asset="server-01"),
        make_check("fail", asset="server-02"),
    )

    assert_recalculated(result)

    assert len(calls) == 1
    assert len(calls[0]) == 2

    assert result[ALE] == 125000.0
    assert result[VAR] == 200000.0


def test_system_wide_failures_included(
    risk_env,
    monkeypatch,
):

    client, _ = risk_env

    calls = []

    def simulator(controls):

        calls.append(controls)

        return run_risk_simulation(controls)

    monkeypatch.setattr(
        risk_orchestrator,
        "run_risk_simulation",
        simulator,
    )

    submit(
        client,
        make_check(
            "fail",
            asset="existing-server",
            code="DE.CM-01",
        ),
        make_check(
            "pass",
            asset="newly-failing-server",
        ),
    )

    result = submit(
        client,
        make_check(
            "fail",
            asset="newly-failing-server",
        ),
    )

    assert_recalculated(result)

    assert len(calls) == 1
    assert len(calls[0]) == 2

    assert {
        control["nist_code"]
        for control in calls[0]
    } == {
        "PR.AA-01",
        "DE.CM-01",
    }


def test_resolved_historical_failure_excluded(
    risk_env,
    monkeypatch,
):

    client, _ = risk_env

    calls = []

    def simulator(controls):

        calls.append(controls)

        return run_risk_simulation(controls)

    monkeypatch.setattr(
        risk_orchestrator,
        "run_risk_simulation",
        simulator,
    )

    submit(
        client,
        make_check(
            "fail",
            asset="resolved-server",
            code="DE.CM-01",
        ),
        make_check(
            "pass",
            asset="target-server",
        ),
    )

    submit(
        client,
        make_check(
            "pass",
            asset="resolved-server",
            code="DE.CM-01",
        ),
        make_check(
            "pass",
            asset="target-server",
        ),
    )

    result = submit(
        client,
        make_check(
            "fail",
            asset="target-server",
        ),
    )

    assert_recalculated(result)

    assert len(calls) == 1

    assert calls[0] == [
        {
            "nist_code": "PR.AA-01",
            "asset_type": "aws_ec2",
            "function": "Protect",
        }
    ]


def test_historical_observations_not_double_counted(
    risk_env,
    monkeypatch,
):

    client, _ = risk_env

    calls = []

    def simulator(controls):

        calls.append(controls)

        return run_risk_simulation(controls)

    monkeypatch.setattr(
        risk_orchestrator,
        "run_risk_simulation",
        simulator,
    )

    for _ in range(3):

        submit(
            client,
            make_check(
                "fail",
                asset="existing-server",
            ),
            make_check(
                "pass",
                asset="target-server",
            ),
        )

    result = submit(
        client,
        make_check(
            "fail",
            asset="target-server",
        ),
    )

    assert_recalculated(result)

    assert len(calls) == 1

    # Two distinct assets, not four historical failures.
    assert len(calls[0]) == 2

    assert calls[0][0] == calls[0][1]


def test_exact_simulator_output_returned(
    risk_env,
):

    client, _ = risk_env

    submit(client, make_check("pass"))

    result = submit(
        client,
        make_check("fail"),
    )

    expected = run_risk_simulation([
        {
            "nist_code": "PR.AA-01",
            "asset_type": "aws_ec2",
            "function": "Protect",
        }
    ])

    assert result[ALE] == expected[ALE]
    assert result[VAR] == expected[VAR]


def test_financial_metrics_persisted(
    risk_env,
):

    client, TestSession = risk_env

    submit(client, make_check("pass"))

    result = submit(
        client,
        make_check("fail"),
    )

    with TestSession() as db:

        metric = db.scalar(
            select(RiskMetric).where(
                RiskMetric.scan_id
                == result["scan_id"]
            )
        )

        assert metric is not None

        assert (
            metric.annualized_loss_expectancy
            == result[ALE]
        )

        assert (
            metric.value_at_risk
            == result[VAR]
        )

        assert (
            metric.overall_maturity_tier
            == result["maturity_tier"]
        )


def test_no_trigger_persists_null_metrics(
    risk_env,
):

    client, TestSession = risk_env

    result = submit(
        client,
        make_check("pass"),
    )

    with TestSession() as db:

        metric = db.scalar(
            select(RiskMetric).where(
                RiskMetric.scan_id
                == result["scan_id"]
            )
        )

        assert metric is not None

        assert metric.annualized_loss_expectancy is None
        assert metric.value_at_risk is None


def test_historical_financial_metrics_preserved(
    risk_env,
):

    client, TestSession = risk_env

    submit(client, make_check("pass"))

    failed = submit(
        client,
        make_check("fail"),
    )

    unchanged = submit(
        client,
        make_check("fail"),
    )

    improved = submit(
        client,
        make_check("pass"),
    )

    assert_not_recalculated(unchanged)
    assert_not_recalculated(improved)

    with TestSession() as db:

        metrics = {
            metric.scan_id: metric
            for metric in db.scalars(
                select(RiskMetric)
            ).all()
        }

        assert len(metrics) == 4

        original = metrics[failed["scan_id"]]

        assert (
            original.annualized_loss_expectancy
            == failed[ALE]
        )

        assert original.value_at_risk == failed[VAR]

        for result in (unchanged, improved):

            metric = metrics[result["scan_id"]]

            assert metric.annualized_loss_expectancy is None
            assert metric.value_at_risk is None


def test_maturity_scoring_preserved(
    risk_env,
):

    client, _ = risk_env

    passed = submit(
        client,
        make_check("pass"),
    )

    failed = submit(
        client,
        make_check("fail"),
    )

    improved = submit(
        client,
        make_check("pass"),
    )

    assert passed["maturity_tier"] == 3.0
    assert failed["maturity_tier"] == 0.0
    assert improved["maturity_tier"] == 3.0


def test_database_record_counts(
    risk_env,
):

    client, TestSession = risk_env

    for status in (
        "pass",
        "fail",
        "fail",
        "pass",
    ):

        submit(client, make_check(status))

    with TestSession() as db:

        expected_counts = [
            (ScanHistory, 4),
            (RawCheck, 4),
            (RiskMetric, 4),
            (Asset, 1),
        ]

        for model, expected in expected_counts:

            count = db.scalar(
                select(func.count()).select_from(
                    model
                )
            )

            assert count == expected


def test_zero_financial_metrics_are_valid(
    risk_env,
    monkeypatch,
):

    client, _ = risk_env

    monkeypatch.setattr(
        risk_orchestrator,
        "run_risk_simulation",
        lambda controls: {
            ALE: 0.0,
            VAR: 0.0,
        },
    )

    submit(client, make_check("pass"))

    result = submit(
        client,
        make_check("fail"),
    )

    assert_recalculated(result)

    assert result[ALE] == 0.0
    assert result[VAR] == 0.0


def test_response_schema_default_financial_fields():

    result = IngestResponse(
        scan_id=1,
        raw_check_count=1,
        status="ingested",
        maturity_tier=3.0,
    )

    assert_not_recalculated(
        result.model_dump()
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"risk_recalculated": True},
        {
            "risk_recalculated": True,
            ALE: 100.0,
        },
        {
            "risk_recalculated": True,
            VAR: 200.0,
        },
        {
            ALE: 100.0,
            VAR: 200.0,
        },
        {
            "risk_recalculated": True,
            ALE: -1.0,
            VAR: 200.0,
        },
        {
            "risk_recalculated": True,
            ALE: float("nan"),
            VAR: 200.0,
        },
        {
            "risk_recalculated": True,
            ALE: 100.0,
            VAR: float("inf"),
        },
    ],
)
def test_invalid_financial_response_rejected(
    changes,
):

    with pytest.raises(ValidationError):

        IngestResponse(
            scan_id=1,
            raw_check_count=1,
            status="ingested",
            maturity_tier=3.0,
            **changes,
        )


# ==========================================================
# Day 12 - History API integration
# ==========================================================


def get_history(client, **params):

    response = client.get(
        "/api/v1/history",
        params=params,
    )

    assert response.status_code == 200, (
        response.text
    )

    body = response.json()

    assert set(body) == {
        "total",
        "limit",
        "offset",
        "results",
    }

    return body


def test_history_returns_recalculated_financial_metrics(
    risk_env,
):

    client, _ = risk_env

    first = submit(
        client,
        make_check("pass"),
    )

    second = submit(
        client,
        make_check("fail"),
    )

    history = get_history(client)

    assert history["total"] == 2

    rows = {
        row["scan_id"]: row
        for row in history["results"]
    }

    assert rows[first["scan_id"]][ALE] is None
    assert rows[first["scan_id"]][VAR] is None

    assert (
        rows[second["scan_id"]][ALE]
        == second[ALE]
    )

    assert (
        rows[second["scan_id"]][VAR]
        == second[VAR]
    )

    assert (
        rows[second["scan_id"]]["maturity_tier"]
        == second["maturity_tier"]
    )


def test_history_preserves_null_financial_metrics(
    risk_env,
):

    client, _ = risk_env

    scans = [
        submit(client, make_check("pass")),
        submit(client, make_check("pass")),
        submit(
            client,
            make_check(
                "fail",
                asset="new-server",
            ),
        ),
    ]

    history = get_history(client)

    assert history["total"] == 3

    assert [
        row["scan_id"]
        for row in history["results"]
    ] == [
        scan["scan_id"]
        for scan in scans
    ]

    for row in history["results"]:

        assert row[ALE] is None
        assert row[VAR] is None


def test_history_preserves_previous_risk_after_improvement(
    risk_env,
):

    client, _ = risk_env

    first = submit(
        client,
        make_check("pass"),
    )

    failed = submit(
        client,
        make_check("fail"),
    )

    unchanged = submit(
        client,
        make_check("fail"),
    )

    improved = submit(
        client,
        make_check("pass"),
    )

    history = get_history(client)

    assert history["total"] == 4

    rows = history["results"]

    assert [
        row["scan_id"]
        for row in rows
    ] == [
        first["scan_id"],
        failed["scan_id"],
        unchanged["scan_id"],
        improved["scan_id"],
    ]

    assert rows[1][ALE] == failed[ALE]
    assert rows[1][VAR] == failed[VAR]

    for index in (0, 2, 3):

        assert rows[index][ALE] is None
        assert rows[index][VAR] is None


def test_history_pagination_preserves_financial_metrics(
    risk_env,
):

    client, _ = risk_env

    submit(
        client,
        make_check("pass"),
    )

    failed = submit(
        client,
        make_check("fail"),
    )

    submit(
        client,
        make_check("pass"),
    )

    history = get_history(
        client,
        limit=1,
        offset=1,
    )

    assert history["total"] == 3
    assert history["limit"] == 1
    assert history["offset"] == 1

    assert len(history["results"]) == 1

    row = history["results"][0]

    assert row["scan_id"] == failed["scan_id"]
    assert row[ALE] == failed[ALE]
    assert row[VAR] == failed[VAR]


def test_history_preserves_multiple_risk_calculations(
    risk_env,
    monkeypatch,
):

    client, _ = risk_env

    outputs = iter([
        {
            ALE: 100000.0,
            VAR: 150000.0,
        },
        {
            ALE: 200000.0,
            VAR: 300000.0,
        },
    ])

    monkeypatch.setattr(
        risk_orchestrator,
        "run_risk_simulation",
        lambda controls: next(outputs),
    )

    submit(
        client,
        make_check("pass"),
    )

    first_risk = submit(
        client,
        make_check("fail"),
    )

    submit(
        client,
        make_check("pass"),
    )

    second_risk = submit(
        client,
        make_check("fail"),
    )

    history = get_history(client)

    assert history["total"] == 4

    rows = {
        row["scan_id"]: row
        for row in history["results"]
    }

    assert first_risk[ALE] == 100000.0
    assert first_risk[VAR] == 150000.0

    assert second_risk[ALE] == 200000.0
    assert second_risk[VAR] == 300000.0

    for result in (first_risk, second_risk):

        row = rows[result["scan_id"]]

        assert row[ALE] == result[ALE]
        assert row[VAR] == result[VAR]


def test_history_preserves_zero_financial_metrics(
    risk_env,
    monkeypatch,
):

    client, _ = risk_env

    monkeypatch.setattr(
        risk_orchestrator,
        "run_risk_simulation",
        lambda controls: {
            ALE: 0.0,
            VAR: 0.0,
        },
    )

    submit(
        client,
        make_check("pass"),
    )

    failed = submit(
        client,
        make_check("fail"),
    )

    history = get_history(client)

    assert history["total"] == 2

    row = history["results"][1]

    assert row["scan_id"] == failed["scan_id"]

    assert row[ALE] == 0.0
    assert row[VAR] == 0.0

    assert row[ALE] is not None
    assert row[VAR] is not None


# ==========================================================
# Day 12 - Transaction safety and failure injection
# ==========================================================


def database_snapshot(TestSession):
    """Capture persisted records and their column values."""

    snapshot = {}

    with TestSession() as db:

        for model in (
            Asset,
            ScanHistory,
            RawCheck,
            RiskMetric,
            NISTSubcategory,
        ):

            records = db.scalars(
                select(model).order_by(model.id)
            ).all()

            snapshot[model.__name__] = [
                {
                    column.key: getattr(
                        record,
                        column.key,
                    )
                    for column in model.__table__.columns
                }
                for record in records
            ]

    return snapshot


def submit_failed_ingestion(client, *checks):

    response = client.post(
        "/api/v1/ingest",
        json={
            "source": "day12-test-scanner",
            "checks": list(checks),
        },
    )

    assert response.status_code == 500, (
        response.text
    )

    assert "detail" in response.json()

    return response


def test_simulator_exception_rolls_back_ingestion(
    risk_env,
    monkeypatch,
):

    client, TestSession = risk_env

    submit(client, make_check("pass"))

    before = database_snapshot(TestSession)

    def failing_simulator(controls):

        raise RuntimeError(
            "DAY12_PRIVATE_SIMULATOR_ERROR"
        )

    monkeypatch.setattr(
        risk_orchestrator,
        "run_risk_simulation",
        failing_simulator,
    )

    response = submit_failed_ingestion(
        client,
        make_check("fail"),
    )

    assert (
        "DAY12_PRIVATE_SIMULATOR_ERROR"
        not in response.text
    )

    assert database_snapshot(
        TestSession
    ) == before


def test_simulator_failure_rolls_back_new_asset(
    risk_env,
    monkeypatch,
):

    client, TestSession = risk_env

    submit(client, make_check("pass"))

    before = database_snapshot(TestSession)

    def failing_simulator(controls):

        raise RuntimeError(
            "Synthetic simulator failure"
        )

    monkeypatch.setattr(
        risk_orchestrator,
        "run_risk_simulation",
        failing_simulator,
    )

    submit_failed_ingestion(
        client,
        make_check("fail"),
        make_check(
            "fail",
            asset="rollback-new-asset",
            code="DE.CM-01",
        ),
    )

    assert database_snapshot(
        TestSession
    ) == before

    with TestSession() as db:

        asset = db.scalar(
            select(Asset).where(
                Asset.external_id
                == "rollback-new-asset"
            )
        )

        assert asset is None


@pytest.mark.parametrize(
    "invalid_result",
    [
        None,
        [],
        {},
        {ALE: 100.0},
        {VAR: 200.0},
        {ALE: None, VAR: 200.0},
        {ALE: -100.0, VAR: 200.0},
        {ALE: 100.0, VAR: -200.0},
        {ALE: float("nan"), VAR: 200.0},
        {ALE: 100.0, VAR: float("inf")},
        {ALE: float("-inf"), VAR: 200.0},
        {ALE: "100.0", VAR: 200.0},
        {ALE: True, VAR: 200.0},
        {
            ALE: 100.0,
            VAR: 200.0,
            "unexpected": 1.0,
        },
    ],
)
def test_invalid_simulator_output_rolls_back(
    risk_env,
    monkeypatch,
    invalid_result,
):

    client, TestSession = risk_env

    submit(client, make_check("pass"))

    before = database_snapshot(TestSession)

    monkeypatch.setattr(
        risk_orchestrator,
        "run_risk_simulation",
        lambda controls: invalid_result,
    )

    submit_failed_ingestion(
        client,
        make_check("fail"),
    )

    assert database_snapshot(
        TestSession
    ) == before


def test_drift_detection_failure_rolls_back(
    risk_env,
    monkeypatch,
):

    client, TestSession = risk_env

    submit(client, make_check("pass"))

    before = database_snapshot(TestSession)

    def failing_drift_detector(*args, **kwargs):

        raise RuntimeError(
            "DAY12_PRIVATE_DRIFT_ERROR"
        )

    monkeypatch.setattr(
        risk_orchestrator,
        "detect_drift",
        failing_drift_detector,
    )

    response = submit_failed_ingestion(
        client,
        make_check("fail"),
    )

    assert (
        "DAY12_PRIVATE_DRIFT_ERROR"
        not in response.text
    )

    assert database_snapshot(
        TestSession
    ) == before


def test_failing_controls_query_failure_rolls_back(
    risk_env,
    monkeypatch,
):

    client, TestSession = risk_env

    submit(client, make_check("pass"))

    before = database_snapshot(TestSession)

    def failing_query(*args, **kwargs):

        raise RuntimeError(
            "DAY12_PRIVATE_QUERY_ERROR"
        )

    monkeypatch.setattr(
        risk_orchestrator,
        "get_current_failing_controls",
        failing_query,
    )

    response = submit_failed_ingestion(
        client,
        make_check("fail"),
    )

    assert (
        "DAY12_PRIVATE_QUERY_ERROR"
        not in response.text
    )

    assert database_snapshot(
        TestSession
    ) == before


def test_previous_financial_metrics_survive_rollback(
    risk_env,
    monkeypatch,
):

    client, TestSession = risk_env

    submit(client, make_check("pass"))

    calculated = submit(
        client,
        make_check("fail"),
    )

    submit(client, make_check("pass"))

    before = database_snapshot(TestSession)

    def failing_simulator(controls):

        raise RuntimeError(
            "Synthetic simulation failure"
        )

    monkeypatch.setattr(
        risk_orchestrator,
        "run_risk_simulation",
        failing_simulator,
    )

    submit_failed_ingestion(
        client,
        make_check("fail"),
    )

    assert database_snapshot(
        TestSession
    ) == before

    history = get_history(client)

    assert history["total"] == 3

    rows = {
        row["scan_id"]: row
        for row in history["results"]
    }

    previous = rows[calculated["scan_id"]]

    assert previous[ALE] == calculated[ALE]
    assert previous[VAR] == calculated[VAR]


def test_ingestion_recovers_after_simulator_failure(
    risk_env,
    monkeypatch,
):

    client, TestSession = risk_env

    submit(client, make_check("pass"))

    before = database_snapshot(TestSession)

    def failing_simulator(controls):

        raise RuntimeError(
            "Temporary simulation failure"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            risk_orchestrator,
            "run_risk_simulation",
            failing_simulator,
        )

        submit_failed_ingestion(
            client,
            make_check("fail"),
        )

    assert database_snapshot(
        TestSession
    ) == before

    recovered = submit(
        client,
        make_check("fail"),
    )

    assert_recalculated(recovered)

    history = get_history(client)

    assert history["total"] == 2

    assert history["results"][-1][ALE] == (
        recovered[ALE]
    )

    assert history["results"][-1][VAR] == (
        recovered[VAR]
    )
