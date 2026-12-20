
"""Alembic migration environment for GovernX."""

from logging.config import fileConfig

from alembic import context

from app.core.config import settings
from app.db.base import Base
from app.db.session import create_database_engine

# Import ORM models to register all database tables.
from app.models import models


# Alembic configuration object.
config = context.config


# Configure migration logging.
if config.config_file_name is not None:
    fileConfig(
        config.config_file_name,
        disable_existing_loggers=False,
    )


# SQLAlchemy metadata used for migration autogeneration.
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Generate migration SQL without opening a connection."""

    context.configure(
        url=settings.DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={
            "paramstyle": "named",
        },
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations using an active database connection."""

    connectable = create_database_engine(
        settings.DATABASE_URL
    )

    try:
        with connectable.connect() as connection:

            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
                compare_server_default=True,
                render_as_batch=(
                    connection.dialect.name == "sqlite"
                ),
            )

            with context.begin_transaction():
                context.run_migrations()

    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()

else:
    run_migrations_online()
