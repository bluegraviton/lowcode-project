"""Alembic environment. Online mode only.

Builds the app so every model is imported, takes the metadata from db, and
resolves the database URL through database_url() exactly as the app does.
Batch mode is on so migrations also work on SQLite (Build Plan 8.4).
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from app import create_app
from app.core.db import database_url, db

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

create_app()  # imports all models into db.metadata
target_metadata = db.metadata


def run_migrations_online() -> None:
    """Run migrations against the database from database_url()."""
    engine = create_engine(database_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


run_migrations_online()
