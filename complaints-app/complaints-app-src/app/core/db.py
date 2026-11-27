"""Database setup shared by all features (Core Spec 9.1).

Portable by design: no raw SQL, UTC-aware timestamps from one column type, and
foreign keys switched on for SQLite in one place.
"""

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import DateTime, MetaData, event
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.types import TypeDecorator

from app.config import ENV_DATABASE_URL

# Named constraints let Alembic batch mode alter SQLite tables reliably.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

db = SQLAlchemy(metadata=MetaData(naming_convention=NAMING_CONVENTION))

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
# Where SQLite files live. Tests point this at a temporary folder.
INSTANCE_DIR = _PROJECT_ROOT / "instance"


def _absolute_sqlite_url(url: str) -> str:
    """Return the URL with a relative SQLite file path made absolute.

    Flask-SQLAlchemy and Alembic would otherwise resolve a relative path
    differently (instance folder versus working directory) and open two
    different databases. SQLite-only: remove at M1 with the other SQLite settings.
    """
    parsed = make_url(url)
    database = parsed.database
    if parsed.drivername.startswith("sqlite") and database and database != ":memory:":
        if not Path(database).is_absolute():
            INSTANCE_DIR.mkdir(exist_ok=True)
            parsed = parsed.set(database=(INSTANCE_DIR / database).as_posix())
            return parsed.render_as_string(hide_password=False)
    return url


def database_url() -> str:
    """Return DATABASE_URL, or a SQLite file in the instance folder by default.

    The app and Alembic both call this, so they always use the same database.
    """
    url = os.environ.get(ENV_DATABASE_URL)
    if url:
        return _absolute_sqlite_url(url)
    return _absolute_sqlite_url("sqlite:///complaints.db")


class UTCDateTime(TypeDecorator):
    """Timestamp column that always returns UTC-aware values (Core Spec 9.1 rule 3)."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: Optional[datetime], dialect) -> Optional[datetime]:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Naive datetime: timestamps must be timezone-aware")
        return value.astimezone(timezone.utc)

    def process_result_value(self, value: Optional[datetime], dialect) -> Optional[datetime]:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record) -> None:
    """Switch foreign keys on for every SQLite connection (the only place)."""
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


@contextmanager
def transaction() -> Iterator[None]:
    """Commit on success, roll back on any error (Build Plan 8.3.4).

    Services own the transaction; repositories never commit.
    """
    try:
        yield
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
