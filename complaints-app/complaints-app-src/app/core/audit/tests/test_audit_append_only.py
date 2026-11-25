"""The audit repository and service can only add events (Core Spec 9.1 rule 4, SC-06).

SQLite cannot revoke privileges, so until M1 append-only is by convention and
this test. SC-06 itself is not met until M1.
"""

import ast
import inspect

from app.core.audit import repository, services

FORBIDDEN_CALLS = {"delete", "update", "merge", "bulk_update_mappings", "bulk_save_objects"}


def public_functions(module) -> set[str]:
    return {
        name
        for name, member in inspect.getmembers(module, inspect.isfunction)
        if not name.startswith("_") and member.__module__ == module.__name__
    }


def test_audit_repository_can_only_add_events():
    assert public_functions(repository) == {"add_event"}


def test_audit_service_can_only_record_events():
    assert public_functions(services) == {"record_event"}


def test_audit_repository_source_has_no_delete_update_or_merge_call():
    tree = ast.parse(inspect.getsource(repository))
    called = {
        node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
    }
    assert called & FORBIDDEN_CALLS == set()
    assert "add" in called  # the scan sees the real calls, so it is not vacuous
