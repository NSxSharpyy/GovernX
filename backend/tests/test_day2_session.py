
"""Day 2 database engine and session lifecycle tests."""

from unittest.mock import Mock

import pytest

from sqlalchemy import select, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool, StaticPool

from app.db.base import Base
from app.db import session as db_module
from app.models.models import ScanHistory


@pytest.fixture
def memory_engine():
    engine = db_module.create_database_engine(
        "sqlite:///:memory:"
    )

    Base.metadata.create_all(engine)

    try:
        yield engine

    finally:
        engine.dispose()


@pytest.fixture
def session_factory(
    memory_engine,
    monkeypatch,
):
    factory = sessionmaker(
        bind=memory_engine,
        class_=Session,
        autoflush=False,
        expire_on_commit=False,
    )

    monkeypatch.setattr(
        db_module,
        "SessionLocal",
        factory,
    )

    return factory


def test_memory_engine_configuration(
    memory_engine,
):
    assert isinstance(
        memory_engine.pool,
        StaticPool,
    )

    assert memory_engine.pool._pre_ping is True

    assert memory_engine.echo is False

    assert memory_engine.hide_parameters is True


def test_file_engine_configuration(tmp_path):
    path = tmp_path / "session-test.db"

    url = URL.create(
        "sqlite",
        database=str(path),
    )

    engine = db_module.create_database_engine(
        str(url)
    )

    try:
        assert isinstance(
            engine.pool,
            QueuePool,
        )

        assert not path.exists()

        with engine.connect() as connection:

            assert connection.execute(
                text("SELECT 1")
            ).scalar_one() == 1

        assert path.exists()

    finally:
        engine.dispose()


def test_foreign_keys_on_multiple_connections(
    tmp_path,
):
    path = tmp_path / "foreign-keys-test.db"

    engine = db_module.create_database_engine(
        f"sqlite:///{path}"
    )

    try:
        with engine.connect() as first:

            with engine.connect() as second:

                for connection in (first, second):

                    assert connection.execute(
                        text("PRAGMA foreign_keys")
                    ).scalar_one() == 1

        engine.dispose()

        with engine.connect() as recreated:

            assert recreated.execute(
                text("PRAGMA foreign_keys")
            ).scalar_one() == 1

    finally:
        engine.dispose()


def test_session_factory_configuration():
    options = db_module.SessionLocal.kw

    assert options["autoflush"] is False

    assert options["autocommit"] is False

    assert options["expire_on_commit"] is False


def test_get_db_yields_session(session_factory):
    dependency = db_module.get_db()

    try:
        db = next(dependency)

        assert isinstance(db, Session)

        assert db.execute(
            text("SELECT 1")
        ).scalar_one() == 1

    finally:
        dependency.close()


def test_get_db_creates_distinct_sessions(
    session_factory,
):
    first = db_module.get_db()
    second = db_module.get_db()

    try:
        first_session = next(first)
        second_session = next(second)

        assert first_session is not second_session

    finally:
        first.close()
        second.close()


def test_get_db_closes_after_normal_completion(
    monkeypatch,
):
    session = Mock(spec=Session)

    monkeypatch.setattr(
        db_module,
        "SessionLocal",
        lambda: session,
    )

    dependency = db_module.get_db()

    assert next(dependency) is session

    with pytest.raises(StopIteration):
        next(dependency)

    session.close.assert_called_once()

    session.rollback.assert_not_called()


def test_get_db_rolls_back_on_exception(
    monkeypatch,
):
    session = Mock(spec=Session)

    monkeypatch.setattr(
        db_module,
        "SessionLocal",
        lambda: session,
    )

    dependency = db_module.get_db()

    next(dependency)

    with pytest.raises(
        RuntimeError,
        match="Synthetic failure",
    ):
        dependency.throw(
            RuntimeError("Synthetic failure")
        )

    session.rollback.assert_called_once()

    session.close.assert_called_once()


def test_get_db_closes_on_generator_close(
    monkeypatch,
):
    session = Mock(spec=Session)

    monkeypatch.setattr(
        db_module,
        "SessionLocal",
        lambda: session,
    )

    dependency = db_module.get_db()

    next(dependency)

    dependency.close()

    session.close.assert_called_once()


def test_get_db_explicit_commit(session_factory):
    dependency = db_module.get_db()

    try:
        db = next(dependency)

        db.add(
            ScanHistory(source="session-commit")
        )

        db.commit()

    finally:
        dependency.close()

    with session_factory() as verification:

        record = verification.scalar(
            select(ScanHistory).where(
                ScanHistory.source
                == "session-commit"
            )
        )

        assert record is not None


def test_get_db_does_not_implicitly_commit(
    session_factory,
):
    dependency = db_module.get_db()

    try:
        db = next(dependency)

        db.add(
            ScanHistory(source="uncommitted")
        )

        db.flush()

        with pytest.raises(StopIteration):
            next(dependency)

    finally:
        dependency.close()

    with session_factory() as verification:

        record = verification.scalar(
            select(ScanHistory).where(
                ScanHistory.source
                == "uncommitted"
            )
        )

        assert record is None


def test_get_db_rolls_back_real_transaction(
    session_factory,
):
    dependency = db_module.get_db()

    try:
        db = next(dependency)

        db.add(
            ScanHistory(source="failed-session")
        )

        db.flush()

        with pytest.raises(
            RuntimeError,
            match="Transaction failed",
        ):
            dependency.throw(
                RuntimeError("Transaction failed")
            )

    finally:
        dependency.close()

    with session_factory() as verification:

        record = verification.scalar(
            select(ScanHistory).where(
                ScanHistory.source
                == "failed-session"
            )
        )

        assert record is None
