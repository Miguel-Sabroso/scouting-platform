"""Database engine built from settings."""

from sqlalchemy import Engine, create_engine

from core.settings import Settings


def create_db_engine(settings: Settings) -> Engine:
    # pool_pre_ping: check a pooled connection is alive before using it, so a
    # database restart (e.g. `docker compose restart`) does not break the next query.
    return create_engine(settings.sqlalchemy_url, pool_pre_ping=True)
