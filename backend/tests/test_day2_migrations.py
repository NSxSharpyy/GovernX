
"""Day 2 automated Alembic migration lifecycle tests."""

import hashlib
import os
import subprocess
import sys

from pathlib import Path

import pytest

from alembic.config import Config
from alembic.script import ScriptDirectory
from alembic.runtime.migration import MigrationContext

from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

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


BACKEND_ROOT = Path(__file__).resolve().parents[1]

ALEMBIC_CONFIG = BACKEND_ROOT / "alembic.ini"

PERSISTENT_DB = BACKEND_ROOT / "governx.db"

INITIAL_REVISION = "85b52c72763d"

EXPECTED_TABLES = {
    "assets",
    "nist_subcategories",
    "scan_history",
    "raw_checks",
    "risk_metrics",
}


def database_checksum(path):
    """Calculate a database file checksum."""

    if not path.exists():
        return None

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


@pytest.fixture
def migration_db(tmp_path):
    """Provide a disposable migration database."""

    path = (
        tmp_path / "migration-test.db"
    ).resolve()

    assert path != PERSISTENT_DB.resolve()
    assert not path.exists()

    before = database_checksum(PERSISTENT_DB)

    yield path

    after = database_checksum(PERSISTENT_DB)

    assert before == after, (
        "Persistent database was modified"
    )


def run_alembic(db_path, *arguments):
    """Run Alembic against an isolated database."""

    db_path = db_path.resolve()

    assert db_path != PERSISTENT_DB.resolve()
    assert db_path.name == "migration-test.db"

    environment = os.environ.copy()

    environment["DATABASE_URL"] = (
        f"sqlite:///{db_path}"
    )

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            "-c",
            str(ALEMBIC_CONFIG),
            *arguments,
        ],
        cwd=BACKEND_ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert result.returncode == 0, (
        f"Alembic command failed: {arguments}\n"
        f"STDOUT:\n{result.stdout}\n"
        f"STDERR:\n{result.stderr}"
    )

    return result.stdout + result.stderr


def open_engine(db_path):
    """Open an engine for a temporary database."""

    assert db_path.resolve() != (
        PERSISTENT_DB.resolve()
    )

    return create_database_engine(
        f"sqlite:///{db_path}"
    )


def current_revision(engine):
    """Return the currently applied revision."""

    with engine.connect() as connection:

        context = MigrationContext.configure(
            connection
        )

        return context.get_current_revision()


@pytest.fixture
def migrated_engine(migration_db):
    """Provide a database upgraded through Alembic."""

    run_alembic(migration_db, "upgrade", "head")

    engine = open_engine(migration_db)

    try:
        yield engine

    finally:
        engine.dispose()


def test_initial_revision_metadata():
    config = Config(str(ALEMBIC_CONFIG))

    scripts = ScriptDirectory.from_config(
        config
    )

    revision = scripts.get_revision(
        INITIAL_REVISION
    )

    assert revision is not None
    assert revision.down_revision is None


def test_initial_upgrade_creates_tables(
    migrated_engine,
):
    tables = set(
        inspect(migrated_engine).get_table_names()
    )

    assert tables == (
        EXPECTED_TABLES | {"alembic_version"}
    )


def test_upgrade_applies_expected_revision(
    migrated_engine,
):
    config = Config(str(ALEMBIC_CONFIG))

    scripts = ScriptDirectory.from_config(
        config
    )

    assert current_revision(migrated_engine) == (
        scripts.get_current_head()
    )


def test_migrated_column_counts(migrated_engine):
    inspector = inspect(migrated_engine)

    expected = {
        "assets": 6,
        "nist_subcategories": 6,
        "scan_history": 4,
        "raw_checks": 7,
        "risk_metrics": 6,
    }

    for table, count in expected.items():

        assert len(
            inspector.get_columns(table)
        ) == count


def test_migrated_foreign_keys(migrated_engine):
    inspector = inspect(migrated_engine)

    raw_keys = {
        (
            tuple(key["constrained_columns"]),
            key["referred_table"],
            tuple(key["referred_columns"]),
        )
        for key in inspector.get_foreign_keys(
            "raw_checks"
        )
    }

    assert raw_keys == {
        (("asset_id",), "assets", ("id",)),
        (
            ("subcategory_id",),
            "nist_subcategories",
            ("id",),
        ),
        (("scan_id",), "scan_history", ("id",)),
    }

    risk_keys = inspector.get_foreign_keys(
        "risk_metrics"
    )

    assert len(risk_keys) == 1

    assert risk_keys[0][
        "constrained_columns"
    ] == ["scan_id"]

    assert risk_keys[0][
        "referred_table"
    ] == "scan_history"

    assert risk_keys[0][
        "referred_columns"
    ] == ["id"]


def test_migrated_indexes(migrated_engine):
    inspector = inspect(migrated_engine)

    asset_indexes = inspector.get_indexes(
        "assets"
    )

    assert any(
        index["column_names"] == ["external_id"]
        and not index["unique"]
        for index in asset_indexes
    )

    nist_indexes = inspector.get_indexes(
        "nist_subcategories"
    )

    assert any(
        index["column_names"] == ["code"]
        and index["unique"]
        for index in nist_indexes
    )

    scan_indexes = inspector.get_indexes(
        "scan_history"
    )

    assert any(
        index["column_names"] == ["received_at"]
        and not index["unique"]
        for index in scan_indexes
    )


def test_migrated_risk_metric_uniqueness(
    migrated_engine,
):
    constraints = inspect(
        migrated_engine
    ).get_unique_constraints("risk_metrics")

    assert any(
        constraint["column_names"] == ["scan_id"]
        for constraint in constraints
    )


def test_migrated_enum_constraints(
    migrated_engine,
):
    inspector = inspect(migrated_engine)

    asset_constraints = {
        item["name"]
        for item in inspector.get_check_constraints(
            "assets"
        )
    }

    check_constraints = {
        item["name"]
        for item in inspector.get_check_constraints(
            "raw_checks"
        )
    }

    assert "asset_type_enum" in asset_constraints
    assert "check_status_enum" in check_constraints


def test_migrated_enum_rejects_invalid_value(
    migrated_engine,
):
    with migrated_engine.connect() as connection:

        with pytest.raises(IntegrityError):

            connection.execute(
                text("""
                    INSERT INTO assets (
                        external_id,
                        name,
                        asset_type,
                        source_system,
                        created_at
                    )
                    VALUES (
                        'test-invalid',
                        'Invalid Asset',
                        'invalid_type',
                        'test',
                        CURRENT_TIMESTAMP
                    )
                """)
            )

        connection.rollback()


def test_migrated_foreign_key_rejects_invalid_row(
    migrated_engine,
):
    with migrated_engine.connect() as connection:

        assert connection.execute(
            text("PRAGMA foreign_keys")
        ).scalar_one() == 1

        with pytest.raises(IntegrityError):

            connection.execute(
                text("""
                    INSERT INTO risk_metrics (
                        scan_id,
                        computed_at
                    )
                    VALUES (
                        999999,
                        CURRENT_TIMESTAMP
                    )
                """)
            )

        connection.rollback()


def test_orm_works_with_migrated_schema(
    migrated_engine,
):
    with Session(
        migrated_engine,
        expire_on_commit=False,
    ) as db:

        asset = Asset(
            external_id="migration-test-asset",
            name="Migration Test Asset",
            asset_type=AssetType.AWS_EC2,
            source_system="test",
        )

        subcategory = NISTSubcategory(
            code="PR.AA-01",
            function="Protect",
            category="Identity Management",
            description="Synthetic migration test",
        )

        scan = ScanHistory(source="test")

        db.add_all([
            asset,
            subcategory,
            scan,
        ])

        db.flush()

        check = RawCheck(
            asset_id=asset.id,
            subcategory_id=subcategory.id,
            scan_id=scan.id,
            status=CheckStatus.PASS,
        )

        metric = RiskMetric(
            scan_id=scan.id,
            overall_maturity_tier=3.0,
        )

        db.add_all([check, metric])
        db.commit()

        db.expire_all()

        assert check.asset.id == asset.id

        assert (
            check.subcategory.id
            == subcategory.id
        )

        assert check.scan.id == scan.id

        assert scan.risk_metric.id == metric.id

        assert subcategory.target_tier == 3

        assert check.status == CheckStatus.PASS


def test_migrated_database_integrity(
    migrated_engine,
):
    with migrated_engine.connect() as connection:

        assert connection.execute(
            text("PRAGMA integrity_check")
        ).scalar_one() == "ok"

        assert connection.execute(
            text("PRAGMA foreign_key_check")
        ).all() == []


def test_migration_upgrade_is_idempotent(
    migration_db,
):
    run_alembic(migration_db, "upgrade", "head")

    before = database_checksum(migration_db)

    run_alembic(migration_db, "upgrade", "head")

    after = database_checksum(migration_db)

    assert before == after


def test_migration_has_no_schema_drift(
    migration_db,
):
    run_alembic(migration_db, "upgrade", "head")

    output = run_alembic(migration_db, "check")

    assert (
        "No new upgrade operations detected"
        in output
    )


def test_migration_downgrade_to_base(
    migration_db,
):
    run_alembic(migration_db, "upgrade", "head")

    run_alembic(migration_db, "downgrade", "base")

    engine = open_engine(migration_db)

    try:
        tables = set(
            inspect(engine).get_table_names()
        )

        assert not tables.intersection(
            EXPECTED_TABLES
        )

        assert current_revision(engine) is None

    finally:
        engine.dispose()


def test_migration_upgrade_after_downgrade(
    migration_db,
):
    run_alembic(migration_db, "upgrade", "head")

    run_alembic(migration_db, "downgrade", "base")

    run_alembic(migration_db, "upgrade", "head")

    engine = open_engine(migration_db)

    try:
        tables = set(
            inspect(engine).get_table_names()
        )

        assert tables == (
            EXPECTED_TABLES | {"alembic_version"}
        )

        config = Config(str(ALEMBIC_CONFIG))

        scripts = ScriptDirectory.from_config(
            config
        )

        assert current_revision(engine) == (
            scripts.get_current_head()
        )

        with engine.connect() as connection:

            assert connection.execute(
                text("PRAGMA integrity_check")
            ).scalar_one() == "ok"

            for table in EXPECTED_TABLES:

                assert connection.execute(
                    text(f"SELECT COUNT(*) FROM {table}")
                ).scalar_one() == 0

    finally:
        engine.dispose()

    run_alembic(migration_db, "check")
