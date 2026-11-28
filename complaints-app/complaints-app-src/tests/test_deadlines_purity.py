"""Cross-cutting purity rule for the deadline package (Build Plan 8.3.3).

app/deadlines takes dates and returns dates: no database, no clock, no Flask,
no import from app.core, app.features or app.config. Checked by parsing the
source, not by running it.
"""

import ast
from pathlib import Path

DEADLINES_DIR = Path(__file__).resolve().parent.parent / "app" / "deadlines"
ALLOWED_ROOTS = {"datetime", "typing", "__future__"}
FORBIDDEN_CALLS = {"today", "now", "utcnow"}
FORBIDDEN_ROOTS = {"flask", "sqlalchemy", "flask_sqlalchemy", "app"}
PACKAGE = "app.deadlines"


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


def is_allowed_import(name: str) -> bool:
    """Standard-library date tools and modules inside app.deadlines only."""
    if name.startswith(".") and not name.startswith(".."):
        return True  # same-package relative import
    if name == PACKAGE or name.startswith(PACKAGE + "."):
        return True
    return name.split(".")[0] in ALLOWED_ROOTS


def disallowed_imports(source: str) -> list[str]:
    return sorted(name for name in imported_names(source) if not is_allowed_import(name))


def clock_calls(source: str) -> list[str]:
    """Return calls such as date.today(), datetime.now() or datetime.utcnow()."""
    return sorted(
        node.func.attr
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in FORBIDDEN_CALLS
    )


def module_files() -> list[Path]:
    return sorted(DEADLINES_DIR.glob("*.py"))  # the package itself, not its tests


def test_scanner_detects_forbidden_imports_and_calls():
    assert disallowed_imports("from app.core.db import db")
    assert disallowed_imports("from app.config import ROLES")
    assert disallowed_imports("import flask")
    assert disallowed_imports("from sqlalchemy import select")
    assert disallowed_imports("from ..core import clock")
    assert not disallowed_imports("from datetime import date, timedelta")
    assert not disallowed_imports("from app.deadlines.holiday_data import ie_holiday_dates")
    assert clock_calls("from datetime import date\nx = date.today()") == ["today"]
    assert clock_calls("import datetime\nx = datetime.datetime.now()") == ["now"]
    assert clock_calls("x = d.weekday()") == []


def test_the_deadline_package_files_exist_so_the_scan_is_not_vacuous():
    names = {path.name for path in module_files()}
    assert {"working_days.py", "holiday_data.py"} <= names


def test_deadline_modules_import_only_dates_and_themselves():
    offenders = {
        path.name: disallowed_imports(path.read_text(encoding="utf-8"))
        for path in module_files()
    }
    assert {name: found for name, found in offenders.items() if found} == {}


def test_deadline_modules_never_import_the_app_flask_or_a_database():
    for path in module_files():
        names = imported_names(path.read_text(encoding="utf-8"))
        forbidden = {
            name
            for name in names
            if name.split(".")[0] in FORBIDDEN_ROOTS and not name.startswith(PACKAGE)
        }
        assert forbidden == set(), f"{path.name}: {sorted(forbidden)}"


def test_deadline_modules_never_read_the_clock():
    for path in module_files():
        assert clock_calls(path.read_text(encoding="utf-8")) == [], path.name
