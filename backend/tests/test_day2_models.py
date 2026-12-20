
"""Day 2 tests for GovernX database models and constraints."""

from datetime import datetime

import pytest

from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import create_database_engine
from app.models.models import (
    Asset,
    AssetType,
    CheckStatus,
    NISTSubcategory,
    RawCheck,
    RiskMetric,
    ScanHistory,
)


EXPECTED_TABLES = {
    "assets",
    "nist_subcategories",
    "scan_history",
    "raw_checks",
    "risk_metrics",
}


@pytest.fixture
def db_engine():
    """Create an isolated database for each test."""

    engine = create_database_engine(
        "sqlite:///:memory:"
    )

    Base.metadata.create_all(bind=engine)

    try:
        yield engine

    finally:
        engine.dispose()


@pytest.fixture
def db(db_engine):
    """Provide an isolated SQLAlchemy session."""

    with Session(
        bind=db_engine,
        expire_on_commit=False,
    ) as session:

        try:
            yield session

        finally:
            session.rollback()


@pytest.fixture
def sample_records(db):
    """Create valid parent records for relationship tests."""

    subcategory = NISTSubcategory(
        code="PR.AA-01",
        function="Protect",
        category="Identity Management",
        description="Synthetic test subcategory",
    )

    asset = Asset(
        external_id="i-test-001",
        name="Test EC2 Instance",
        asset_type=AssetType.AWS_EC2,
        source_system="aws",
    )

    scan = ScanHistory(
        source="aws",
    )

    db.add_all([
        subcategory,
        asset,
        scan,
    ])

    db.commit()

    return {
        "subcategory": subcategory,
        "asset": asset,
        "scan": scan,
    }


def make_raw_check(records, **overrides):
    """Build a valid raw check with optional overrides."""

    values = {
        "asset_id": records["asset"].id,
        "subcategory_id": records["subcategory"].id,
        "scan_id": records["scan"].id,
        "status": CheckStatus.PASS,
        "details": "Synthetic test result",
    }

    values.update(overrides)

    return RawCheck(**values)


# ============================================================
# DATABASE INFRASTRUCTURE
# ============================================================


def test_metadata_contains_all_tables():
    assert set(Base.metadata.tables) == EXPECTED_TABLES


def test_database_contains_all_tables(db_engine):
    assert set(
        inspect(db_engine).get_table_names()
    ) == EXPECTED_TABLES


def test_memory_database_uses_static_pool(db_engine):
    assert isinstance(
        db_engine.pool,
        StaticPool,
    )


def test_database_connectivity(db):
    assert db.execute(
        text("SELECT 1")
    ).scalar_one() == 1


def test_foreign_keys_enabled(db):
    assert db.execute(
        text("PRAGMA foreign_keys")
    ).scalar_one() == 1


@pytest.mark.parametrize(
    "table_name, expected_count",
    [
        ("assets", 6),
        ("nist_subcategories", 6),
        ("scan_history", 4),
        ("raw_checks", 7),
        ("risk_metrics", 6),
    ],
)
def test_table_column_counts(
    db_engine,
    table_name,
    expected_count,
):
    columns = inspect(db_engine).get_columns(
        table_name
    )

    assert len(columns) == expected_count


# ============================================================
# NIST SUBCATEGORY MODEL
# ============================================================


def test_nist_subcategory_creation(
    db,
    sample_records,
):
    record = sample_records["subcategory"]

    loaded = db.get(
        NISTSubcategory,
        record.id,
    )

    assert loaded is not None
    assert loaded.code == "PR.AA-01"
    assert loaded.function == "Protect"


def test_nist_default_target_tier(sample_records):
    assert (
        sample_records["subcategory"].target_tier
        == 3
    )


def test_nist_duplicate_code_rejected(
    db,
    sample_records,
):
    duplicate = NISTSubcategory(
        code=sample_records["subcategory"].code,
        function="Protect",
        category="Test",
        description="Duplicate code",
    )

    db.add(duplicate)

    with pytest.raises(IntegrityError):
        db.commit()

    db.rollback()


def test_nist_missing_code_rejected(db):
    record = NISTSubcategory(
        function="Protect",
        category="Test",
        description="Missing code",
    )

    db.add(record)

    with pytest.raises(IntegrityError):
        db.commit()

    db.rollback()


# ============================================================
# ASSET MODEL
# ============================================================


def test_asset_creation(db, sample_records):
    asset = sample_records["asset"]

    loaded = db.get(Asset, asset.id)

    assert loaded is not None
    assert loaded.external_id == "i-test-001"
    assert loaded.asset_type == AssetType.AWS_EC2
    assert loaded.source_system == "aws"


def test_asset_timestamp_default(sample_records):
    assert isinstance(
        sample_records["asset"].created_at,
        datetime,
    )


@pytest.mark.parametrize(
    "asset_type",
    list(AssetType),
)
def test_all_asset_types(db, asset_type):
    asset = Asset(
        external_id="asset-test",
        name="Synthetic Asset",
        asset_type=asset_type,
        source_system="test",
    )

    db.add(asset)
    db.commit()

    db.expire_all()

    loaded = db.get(Asset, asset.id)

    assert loaded.asset_type == asset_type


def test_invalid_asset_type_rejected(db):
    asset = Asset(
        external_id="invalid-asset",
        name="Invalid Asset",
        asset_type="invalid_type",
        source_system="test",
    )

    db.add(asset)

    with pytest.raises(StatementError) as error:
        db.commit()

    assert isinstance(
        error.value.orig,
        LookupError,
    )

    db.rollback()


def test_asset_missing_name_rejected(db):
    asset = Asset(
        external_id="missing-name",
        asset_type=AssetType.OTHER,
        source_system="test",
    )

    db.add(asset)

    with pytest.raises(IntegrityError):
        db.commit()

    db.rollback()


def test_asset_enum_database_constraint(db):
    with pytest.raises(IntegrityError):

        db.execute(
            text("""
                INSERT INTO assets (
                    external_id,
                    name,
                    asset_type,
                    source_system,
                    created_at
                )
                VALUES (
                    'invalid-raw',
                    'Invalid Raw Asset',
                    'invalid_type',
                    'test',
                    CURRENT_TIMESTAMP
                )
            """)
        )

    db.rollback()


# ============================================================
# SCAN HISTORY MODEL
# ============================================================


def test_scan_history_creation(
    db,
    sample_records,
):
    scan = sample_records["scan"]

    loaded = db.get(
        ScanHistory,
        scan.id,
    )

    assert loaded is not None
    assert loaded.source == "aws"


def test_scan_default_check_count(sample_records):
    assert (
        sample_records["scan"].raw_check_count
        == 0
    )


def test_scan_timestamp_default(sample_records):
    assert isinstance(
        sample_records["scan"].received_at,
        datetime,
    )


def test_scan_missing_source_rejected(db):
    scan = ScanHistory()

    db.add(scan)

    with pytest.raises(IntegrityError):
        db.commit()

    db.rollback()


# ============================================================
# RAW CHECK MODEL
# ============================================================


def test_raw_check_creation(db, sample_records):
    check = make_raw_check(sample_records)

    db.add(check)
    db.commit()

    loaded = db.get(RawCheck, check.id)

    assert loaded is not None
    assert loaded.status == CheckStatus.PASS


@pytest.mark.parametrize(
    "status",
    list(CheckStatus),
)
def test_all_check_statuses(
    db,
    sample_records,
    status,
):
    check = make_raw_check(
        sample_records,
        status=status,
    )

    db.add(check)
    db.commit()

    db.expire_all()

    loaded = db.get(RawCheck, check.id)

    assert loaded.status == status


def test_raw_check_nullable_details(
    db,
    sample_records,
):
    check = make_raw_check(
        sample_records,
        details=None,
    )

    db.add(check)
    db.commit()

    assert check.details is None


def test_raw_check_timestamp_default(
    db,
    sample_records,
):
    check = make_raw_check(sample_records)

    db.add(check)
    db.commit()

    assert isinstance(
        check.checked_at,
        datetime,
    )


def test_invalid_check_status_rejected(
    db,
    sample_records,
):
    check = make_raw_check(
        sample_records,
        status="invalid_status",
    )

    db.add(check)

    with pytest.raises(StatementError) as error:
        db.commit()

    assert isinstance(
        error.value.orig,
        LookupError,
    )

    db.rollback()


@pytest.mark.parametrize(
    "foreign_key",
    [
        "asset_id",
        "subcategory_id",
        "scan_id",
    ],
)
def test_invalid_raw_check_foreign_key(
    db,
    sample_records,
    foreign_key,
):
    check = make_raw_check(
        sample_records,
        **{foreign_key: 999999},
    )

    db.add(check)

    with pytest.raises(IntegrityError):
        db.commit()

    db.rollback()


@pytest.mark.parametrize(
    "foreign_key",
    [
        "asset_id",
        "subcategory_id",
        "scan_id",
    ],
)
def test_missing_raw_check_foreign_key(
    db,
    sample_records,
    foreign_key,
):
    check = make_raw_check(
        sample_records,
        **{foreign_key: None},
    )

    db.add(check)

    with pytest.raises(IntegrityError):
        db.commit()

    db.rollback()


def test_raw_check_enum_database_constraint(
    db,
    sample_records,
):
    with pytest.raises(IntegrityError):

        db.execute(
            text("""
                INSERT INTO raw_checks (
                    asset_id,
                    subcategory_id,
                    scan_id,
                    status,
                    checked_at
                )
                VALUES (
                    :asset_id,
                    :subcategory_id,
                    :scan_id,
                    'invalid_status',
                    CURRENT_TIMESTAMP
                )
            """),
            {
                "asset_id": sample_records["asset"].id,
                "subcategory_id": (
                    sample_records["subcategory"].id
                ),
                "scan_id": sample_records["scan"].id,
            },
        )

    db.rollback()


# ============================================================
# ORM RELATIONSHIPS
# ============================================================


def test_raw_check_forward_relationships(
    db,
    sample_records,
):
    check = make_raw_check(sample_records)

    db.add(check)
    db.commit()

    db.expire_all()

    assert (
        check.asset.id
        == sample_records["asset"].id
    )

    assert (
        check.subcategory.id
        == sample_records["subcategory"].id
    )

    assert (
        check.scan.id
        == sample_records["scan"].id
    )


def test_raw_check_reverse_relationships(
    db,
    sample_records,
):
    check = make_raw_check(sample_records)

    db.add(check)
    db.commit()

    db.expire_all()

    assert check in (
        sample_records["asset"].raw_checks
    )

    assert check in (
        sample_records["subcategory"].raw_checks
    )

    assert check in (
        sample_records["scan"].raw_checks
    )


def test_scan_multiple_raw_checks(
    db,
    sample_records,
):
    first = make_raw_check(
        sample_records,
        status=CheckStatus.PASS,
    )

    second = make_raw_check(
        sample_records,
        status=CheckStatus.FAIL,
    )

    db.add_all([first, second])
    db.commit()

    db.expire_all()

    assert len(
        sample_records["scan"].raw_checks
    ) == 2


def test_scan_without_risk_metric(sample_records):
    assert (
        sample_records["scan"].risk_metric
        is None
    )


# ============================================================
# RISK METRIC MODEL
# ============================================================


def test_risk_metric_creation(db, sample_records):
    metric = RiskMetric(
        scan_id=sample_records["scan"].id,
        overall_maturity_tier=3.0,
        annualized_loss_expectancy=5000.0,
        value_at_risk=10000.0,
    )

    db.add(metric)
    db.commit()

    loaded = db.get(RiskMetric, metric.id)

    assert loaded.overall_maturity_tier == 3.0
    assert loaded.annualized_loss_expectancy == 5000.0
    assert loaded.value_at_risk == 10000.0


def test_risk_metric_nullable_values(
    db,
    sample_records,
):
    metric = RiskMetric(
        scan_id=sample_records["scan"].id,
    )

    db.add(metric)
    db.commit()

    assert metric.overall_maturity_tier is None
    assert metric.annualized_loss_expectancy is None
    assert metric.value_at_risk is None


def test_risk_metric_timestamp_default(
    db,
    sample_records,
):
    metric = RiskMetric(
        scan_id=sample_records["scan"].id,
    )

    db.add(metric)
    db.commit()

    assert isinstance(
        metric.computed_at,
        datetime,
    )


def test_risk_metric_one_to_one_relationship(
    db,
    sample_records,
):
    scan = sample_records["scan"]

    metric = RiskMetric(scan_id=scan.id)

    db.add(metric)
    db.commit()

    db.expire_all()

    assert scan.risk_metric.id == metric.id
    assert metric.scan.id == scan.id


def test_duplicate_risk_metric_rejected(
    db,
    sample_records,
):
    scan_id = sample_records["scan"].id

    db.add(RiskMetric(scan_id=scan_id))
    db.commit()

    db.add(RiskMetric(scan_id=scan_id))

    with pytest.raises(IntegrityError):
        db.commit()

    db.rollback()


def test_invalid_risk_metric_scan_rejected(db):
    metric = RiskMetric(
        scan_id=999999,
    )

    db.add(metric)

    with pytest.raises(IntegrityError):
        db.commit()

    db.rollback()


def test_missing_risk_metric_scan_rejected(db):
    metric = RiskMetric()

    db.add(metric)

    with pytest.raises(IntegrityError):
        db.commit()

    db.rollback()


# ============================================================
# TRANSACTION MANAGEMENT
# ============================================================


def test_transaction_commit(db):
    scan = ScanHistory(source="commit-test")

    db.add(scan)
    db.commit()

    result = db.scalar(
        select(ScanHistory).where(
            ScanHistory.source == "commit-test"
        )
    )

    assert result is not None


def test_transaction_rollback(db):
    scan = ScanHistory(source="rollback-test")

    db.add(scan)
    db.flush()

    db.rollback()

    result = db.scalar(
        select(ScanHistory).where(
            ScanHistory.source == "rollback-test"
        )
    )

    assert result is None


def test_session_recovers_after_failed_commit(
    db,
    sample_records,
):
    duplicate = NISTSubcategory(
        code=sample_records["subcategory"].code,
        function="Protect",
        category="Test",
        description="Duplicate",
    )

    db.add(duplicate)

    with pytest.raises(IntegrityError):
        db.commit()

    db.rollback()

    scan = ScanHistory(source="recovery-test")

    db.add(scan)
    db.commit()

    assert scan.id is not None


def test_enum_values_stored_as_lowercase(
    db,
    sample_records,
):
    check = make_raw_check(sample_records)

    db.add(check)
    db.commit()

    asset_type = db.execute(
        text("SELECT asset_type FROM assets")
    ).scalar_one()

    status = db.execute(
        text("SELECT status FROM raw_checks")
    ).scalar_one()

    assert asset_type == "aws_ec2"
    assert status == "pass"


def test_parent_deletion_rejected_by_foreign_key(
    db,
    sample_records,
):
    check = make_raw_check(sample_records)

    db.add(check)
    db.commit()

    with pytest.raises(IntegrityError):

        db.execute(
            text(
                "DELETE FROM assets WHERE id = :id"
            ),
            {
                "id": sample_records["asset"].id,
            },
        )

    db.rollback()

    assert db.get(
        Asset,
        sample_records["asset"].id,
    ) is not None


def test_database_integrity(db, sample_records):
    check = make_raw_check(sample_records)

    db.add(check)
    db.commit()

    assert db.execute(
        text("PRAGMA integrity_check")
    ).scalar_one() == "ok"

    assert db.execute(
        text("PRAGMA foreign_key_check")
    ).all() == []
