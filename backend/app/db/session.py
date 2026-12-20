
"""Database engine and session management for GovernX."""

from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings


def create_database_engine(database_url: str) -> Engine:
    """Create a database engine with dialect-specific settings."""

    url = make_url(database_url)
    engine_options = {
        "pool_pre_ping": True,
        "echo": False,
        "hide_parameters": True,
    }

    if url.get_backend_name() == "sqlite":
        engine_options["connect_args"] = {
            "check_same_thread": False,
        }

        if url.database in (None, "", ":memory:"):
            engine_options["poolclass"] = StaticPool

    database_engine = create_engine(
        url,
        **engine_options,
    )

    if url.get_backend_name() == "sqlite":

        @event.listens_for(database_engine, "connect")
        def enable_sqlite_foreign_keys(
            dbapi_connection,
            connection_record,
        ):
            """Enable foreign key enforcement on each connection."""

            cursor = dbapi_connection.cursor()

            try:
                cursor.execute("PRAGMA foreign_keys=ON")
            finally:
                cursor.close()

    return database_engine


engine = create_database_engine(settings.DATABASE_URL)


SessionLocal = sessionmaker(
    bind=engine,
    class_=Session,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """Provide a database session with guaranteed cleanup."""

    db = SessionLocal()

    try:
        yield db

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
