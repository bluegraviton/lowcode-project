# S2b first Ruff cleanup record

**Date:** 2 December 2026  
**Branch:** `chore-ruff-cleanup`

After S2b, I ran Ruff to get a baseline for Python lint and formatting. I pinned Ruff 0.17.6 and targeted Python 3.10 to match the README. I excluded the existing Alembic migration versions and kept the cleanup separate from M1.

I tightened one test so it expects the specific error raised when a frozen record is edited. I previewed and applied selected safe lint fixes, ran the formatter in its own commit, and made three small style edits in tests. I left the remaining nested context managers, fixture `dict()` calls and SQLite URL condition in place because rewriting them offered little benefit.

Lint findings fell from **116 to 22**, and all **98 files in scope** pass the formatting check. The formatting pass left the parsed structure of all 91 tracked Python files unchanged. The full suite passed **483 tests** after the final code changes. The dependency audit reported no known vulnerabilities, and Bandit reported the same six Low findings as S2b, with test directories excluded.

[Before summary](../../complaints-app/complaints-app-src/evidence/quality/ruff-summary-before-2026-12-02_211212.txt) · [After summary](../../complaints-app/complaints-app-src/evidence/quality/ruff-summary-after-2026-12-02_220143.txt) · [Dependency audit](../../complaints-app/complaints-app-src/evidence/security/pip-audit-ruff-cleanup-2026-12-02_220143.txt) · [Bandit scan](../../complaints-app/complaints-app-src/evidence/security/bandit-ruff-cleanup-2026-12-02_220143.txt)
