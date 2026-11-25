"""Migration tests (Build Plan 8.4; Core Spec 9.1 rule 3)."""

from datetime import datetime, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config as AlembicConfig
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError

from app import create_app  # noqa: F401  (importing the app registers every model)
from app.config import ENV_DATABASE_URL
from app.core.audit.models import AuditEvent
from app.core.db import db

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def migrated_url(tmp_path, monkeypatch):
    """Run `alembic upgrade head` on an empty SQLite file and return its URL."""
    url = f"sqlite:///{(tmp_path / 'migrated.db').as_posix()}"
    monkeypatch.setenv(ENV_DATABASE_URL, url)
    config = AlembicConfig(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    command.upgrade(config, "head")
    return url, config


def test_upgrade_head_creates_the_tables(migrated_url):
    url, _ = migrated_url
    tables = set(inspect(create_engine(url)).get_table_names())
    assert {"users", "audit_events", "alembic_version"} <= tables


def test_migrated_schema_matches_the_models(migrated_url):
    url, _ = migrated_url
    with create_engine(url).connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        assert compare_metadata(context, db.metadata) == []


def test_downgrade_base_removes_everything(migrated_url):
    url, config = migrated_url
    command.downgrade(config, "base")
    assert set(inspect(create_engine(url)).get_table_names()) == {"alembic_version"}


def test_foreign_keys_are_enforced(migrated_url):
    url, _ = migrated_url
    with create_engine(url).begin() as connection:
        with pytest.raises(IntegrityError):
            connection.execute(
                AuditEvent.__table__.insert().values(
                    action="login_failed",
                    actor_id=999,  # no such user
                    complaint_id=None,
                    change_details={},
                    created_at=datetime.now(timezone.utc),
                )
            )


def test_role_check_constraint_is_enforced(app, make_user):
    from sqlalchemy import update

    from app.features.auth.models import User

    user = make_user()
    with app.app_context():
        with pytest.raises(IntegrityError):
            db.session.execute(update(User).where(User.id == user.id).values(role="administrator"))
        db.session.rollback()
