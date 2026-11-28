# S2a scan review — 28 November 2026

## Dependency audit

`python -m pip_audit -r requirements.txt` reported **no known vulnerabilities** in the audited dependencies. PowerShell formatted the result message as an error-stream record in the saved output. [pip-audit output](pip-audit-S2a-2026-11-28.txt)

## Code scan

Bandit scanned 1,076 lines under `app/` with test directories excluded (`-x "*/tests/*"`). It reported **6 Low, 0 Medium, and 0 High** severity findings. All six were B105 findings reviewed in earlier slices. [Bandit output](bandit-S2a-2026-11-28.txt)

| Location | Review |
|---|---|
| `app/config.py:131` | Login failure label |
| `app/config.py:144` | Environment variable name |
| `app/config.py:168` | Test-only signing key |
| `app/sample_data.py:53, 62, 71` | Empty password hash fields in synthetic records |

No code changes were needed for these findings. The earlier S1 hardening scan included tests, so its total covers a different set of files.

## Automated tests

The full pytest suite passed **197 tests**. [pytest output](pytest-S2a-2026-11-28.txt)
