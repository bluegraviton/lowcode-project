"""Cross-cutting dependency rules (Build Plan 8.3, Core Spec 9.1 staging rule 1)."""

import ast
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent / "app"
SAMPLE_DATA_FILE = "sample_data.py"
REPOSITORY_FILE = "repository.py"
# Files that must not touch the data store directly.
LAYER_FILES = {"services.py", "routes.py", "cli.py"}
SESSION_OBJECTS = {"app.core.db", "app.core.db.db"}


def imported_names(source: str) -> set[str]:
    """Return every dotted name the source imports, relative dots kept."""
    names = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = "." * node.level + (node.module or "")
            joiner = "" if base == "" or base.endswith(".") else "."
            names.update(f"{base}{joiner}{alias.name}" for alias in node.names)
    return names


def imports_sample_data(source: str) -> bool:
    """Return True if the source imports the sample_data module in any form."""
    return any("sample_data" in name.split(".") for name in imported_names(source))


def data_store_imports(source: str) -> list[str]:
    """Return imports of models, the database session, or SQLAlchemy."""
    found = []
    for name in sorted(imported_names(source)):
        parts = name.split(".")
        if (
            "models" in parts
            or name in SESSION_OBJECTS
            or parts[0] in {"sqlalchemy", "flask_sqlalchemy"}
        ):
            found.append(name)
    return found


def test_scanner_detects_every_import_form():
    assert imports_sample_data("import app.sample_data")
    assert imports_sample_data("from app import sample_data")
    assert imports_sample_data("from app.sample_data import COMPLAINTS")
    assert imports_sample_data("from .. import sample_data")
    assert not imports_sample_data("from app import config")


def test_data_store_scanner_detects_models_session_and_sqlalchemy():
    assert data_store_imports("from app.features.auth.models import User")
    assert data_store_imports("from . import models")
    assert data_store_imports("from app.core.db import db")
    assert data_store_imports("from app.core import db")
    assert data_store_imports("import app.core.db")
    assert data_store_imports("from sqlalchemy import select")
    assert data_store_imports("import flask_sqlalchemy")
    assert not data_store_imports("from app.core.db import transaction")
    assert not data_store_imports("from app.features.auth import repository")


def test_only_repository_files_import_sample_data():
    importers = {
        path
        for path in APP_DIR.rglob("*.py")
        if path.name != SAMPLE_DATA_FILE and imports_sample_data(path.read_text(encoding="utf-8"))
    }
    assert importers, "scan found no importers; the scanner may be broken"
    offenders = sorted(str(p.relative_to(APP_DIR)) for p in importers if p.name != REPOSITORY_FILE)
    assert offenders == []


def test_services_routes_and_cli_do_not_touch_the_data_store():
    # Build Plan 8.3.8: only repositories import models or the database session.
    scanned = [p for p in APP_DIR.rglob("*.py") if p.name in LAYER_FILES]
    assert {p.name for p in scanned} == LAYER_FILES, "expected every layer file to exist"
    offenders = {
        str(p.relative_to(APP_DIR)): data_store_imports(p.read_text(encoding="utf-8"))
        for p in scanned
    }
    assert {k: v for k, v in offenders.items() if v} == {}


def test_repositories_do_not_commit():
    # Build Plan 8.3.4: services own the transaction; repositories never commit.
    for path in APP_DIR.rglob(REPOSITORY_FILE):
        calls = {
            node.func.attr
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        }
        assert "commit" not in calls, str(path)
