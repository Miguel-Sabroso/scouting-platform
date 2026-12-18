"""Alembic environment: how migrations connect to the database.

- The URL comes from core.settings (and so from .env), never from alembic.ini.
- Tests can pass an open connection in `config.attributes["connection"]` to run
  migrations against a throwaway test database.
"""

from alembic import context
from sqlalchemy import Connection

from core.settings import get_settings
from data_platform.db.engine import create_db_engine
from data_platform.db.schema import metadata

config = context.config


def _configure_and_run(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=metadata,
        compare_type=True,  # also detect column type changes in autogenerate
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_offline() -> None:
    """`alembic upgrade --sql`: print the SQL instead of running it."""
    context.configure(
        url=get_settings().sqlalchemy_url,
        target_metadata=metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connection = config.attributes.get("connection")
    if connection is not None:
        _configure_and_run(connection)
        return
    engine = create_db_engine(get_settings())
    with engine.connect() as conn:
        _configure_and_run(conn)
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
