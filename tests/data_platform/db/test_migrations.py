import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, inspect, text

from data_platform.db.schema import metadata
from tests.data_platform.db.conftest import alembic_config

pytestmark = pytest.mark.db

PHASE_1A_TABLES = {
    "competitions",
    "teams",
    "team_aliases",
    "matches",
    "match_team_stats",
    "match_odds",
}


def test_upgrade_creates_every_table(migrated_engine: Engine) -> None:
    tables = set(inspect(migrated_engine).get_table_names())

    assert tables == PHASE_1A_TABLES | {"alembic_version"}


def test_pgvector_extension_is_enabled(migrated_engine: Engine) -> None:
    with migrated_engine.connect() as conn:
        version = conn.execute(
            text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
        ).scalar_one_or_none()

    assert version is not None


def test_database_matches_schema_py(migrated_engine: Engine) -> None:
    """No drift: someone changed schema.py and forgot the migration (or vice versa)."""
    with migrated_engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), metadata)

    assert diff == []


def test_downgrade_and_upgrade_again(migrated_engine: Engine) -> None:
    with migrated_engine.begin() as conn:
        command.downgrade(alembic_config(conn), "base")
    assert set(inspect(migrated_engine).get_table_names()) == {"alembic_version"}

    with migrated_engine.begin() as conn:
        command.upgrade(alembic_config(conn), "head")
    assert set(inspect(migrated_engine).get_table_names()) >= PHASE_1A_TABLES
