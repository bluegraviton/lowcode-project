"""The app and Alembic must always open the same database (Build Plan 8.4)."""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from sqlalchemy import inspect
from sqlalchemy.engine import make_url

from app import create_app
from app.config import ENV_DATABASE_URL, TestConfig
from app.core import db as core_db
from app.core.db import database_url, db

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def instance_dir(tmp_path, monkeypatch):
    """Send SQLite files to a temporary instance folder, never the real one."""
    folder = tmp_path / "instance"
    monkeypatch.setattr(core_db, "INSTANCE_DIR", folder)
    return folder


def test_relative_sqlite_path_becomes_absolute_in_the_instance_folder(
    instance_dir, monkeypatch
):
    monkeypatch.setenv(ENV_DATABASE_URL, "sqlite:///relative.db")
    url = database_url()
    assert Path(make_url(url).database) == instance_dir / "relative.db"
    assert instance_dir.is_dir()


def test_default_database_is_in_the_instance_folder(instance_dir, monkeypatch):
    monkeypatch.delenv(ENV_DATABASE_URL, raising=False)
    assert Path(make_url(database_url()).database) == instance_dir / "complaints.db"


def test_absolute_memory_and_other_urls_are_left_alone(
    instance_dir, monkeypatch, tmp_path
):
    absolute = f"sqlite:///{(tmp_path / 'abs.db').as_posix()}"
    for url in (
        absolute,
        "sqlite://",
        "sqlite:///:memory:",
        "postgresql://app:pw@db.example/complaints",
    ):
        monkeypatch.setenv(ENV_DATABASE_URL, url)
        assert database_url() == url
    assert not instance_dir.exists()


def test_alembic_and_the_app_open_the_same_file_for_a_relative_url(
    instance_dir, tmp_path, monkeypatch
):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)  # Alembic used to resolve the path from here
    monkeypatch.setenv(ENV_DATABASE_URL, "sqlite:///shared.db")

    config = AlembicConfig(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    command.upgrade(config, "head")

    assert (instance_dir / "shared.db").exists()
    assert not (elsewhere / "shared.db").exists()
    app = create_app(TestConfig)
    with app.app_context():
        assert "users" in inspect(db.engine).get_table_names()
