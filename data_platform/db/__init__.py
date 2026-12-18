"""Database layer: schema (source of truth), engine and Alembic migrations.

data_platform is the only module that writes to the database and owns its
schema. Other modules read it through the public contract in docs/data_model.md,
with their own SQL, without importing this package.
"""
