"""Fixtures for tests that need a real PostgreSQL.

They never touch the development database: a separate `scouting_test` database
is created at the start of the session and dropped at the end.

If PostgreSQL is not reachable the tests are skipped locally, but they FAIL when
REQUIRE_DB_TESTS=1 (set in CI), so a broken CI database can never hide failures
behind "skipped".
"""

import os
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, Engine, create_engine, make_url, text

from core.settings import PROJECT_ROOT, Settings

TEST_DATABASE = "scouting_test"


def _unavailable(reason: str) -> None:
    if os.environ.get("REQUIRE_DB_TESTS") == "1":
        pytest.fail(f"Database tests are required but cannot run: {reason}")
    pytest.skip(f"PostgreSQL not available: {reason}")


@pytest.fixture(scope="session")
def db_engine() -> Iterator[Engine]:
    try:
        url = make_url(Settings().sqlalchemy_url)
    except Exception as exc:  # missing POSTGRES_* settings
        _unavailable(f"settings: {exc}")
        raise
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            conn.execute(text(f"DROP DATABASE IF EXISTS {TEST_DATABASE} WITH (FORCE)"))
            conn.execute(text(f"CREATE DATABASE {TEST_DATABASE}"))
    except Exception as exc:
        admin.dispose()
        _unavailable(str(exc).splitlines()[0])
        raise

    engine = create_engine(url.set(database=TEST_DATABASE))
    yield engine

    engine.dispose()
    with admin.connect() as conn:
        conn.execute(text(f"DROP DATABASE IF EXISTS {TEST_DATABASE} WITH (FORCE)"))
    admin.dispose()


def alembic_config(connection: Connection) -> Config:
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.attributes["connection"] = connection
    return config


@pytest.fixture(scope="session")
def migrated_engine(db_engine: Engine) -> Engine:
    with db_engine.begin() as conn:
        command.upgrade(alembic_config(conn), "head")
    return db_engine


@pytest.fixture
def conn(migrated_engine: Engine) -> Iterator[Connection]:
    """A connection whose changes are rolled back after each test."""
    with migrated_engine.connect() as connection:
        transaction = connection.begin()
        yield connection
        transaction.rollback()
