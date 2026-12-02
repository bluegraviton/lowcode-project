"""The receipt date has no update path anywhere (SC-03, Core Spec 7)."""

import ast
import inspect
from datetime import date
from pathlib import Path

from app.features.complaints import repository, services

APP_DIR = Path(__file__).resolve().parents[3]
WRITE_VERBS = ("update", "set_", "change", "edit", "correct", "amend", "modify")


def assigned_attribute_names(source: str) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(source)):
        targets = []
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, (ast.AugAssign, ast.AnnAssign)):
            targets = [node.target]
        for target in targets:
            if isinstance(target, ast.Attribute):
                names.add(target.attr)
    return names


def test_no_code_assigns_to_a_received_date_attribute():
    offenders = [
        str(path.relative_to(APP_DIR))
        for path in APP_DIR.rglob("*.py")
        if "tests" not in path.parts
        and "received_date" in assigned_attribute_names(path.read_text(encoding="utf-8"))
    ]
    assert offenders == []


def test_the_scanner_finds_an_assignment():
    assert "received_date" in assigned_attribute_names("row.received_date = x")


def test_the_repository_and_service_have_no_update_functions():
    for module in (repository, services):
        public = [
            n
            for n, f in inspect.getmembers(module, inspect.isfunction)
            if f.__module__ == module.__name__ and not n.startswith("_")
        ]
        assert not [n for n in public if n.startswith(WRITE_VERBS)], (module.__name__, public)


def test_the_repository_never_uses_an_update_statement():
    calls = {
        node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
        for node in ast.walk(ast.parse(inspect.getsource(repository)))
        if isinstance(node, ast.Call)
    }
    assert not calls & {"update", "merge", "bulk_update_mappings"}


def test_the_received_date_is_stored_as_given(app, make_user, make_complaint):
    handler = make_user()
    record = make_complaint(handler.id, received_date=date(2026, 10, 22))
    with app.app_context():
        assert repository.get_complaint(record.id).received_date == date(2026, 10, 22)
