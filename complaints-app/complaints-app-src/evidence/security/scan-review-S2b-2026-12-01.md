# S2b scan review — 1 December 2026

## Dependency audit

`python -m pip_audit -r requirements.txt` reported **no known vulnerabilities** in the audited dependencies. PowerShell captured the result message as a native error-stream record. [Saved pip-audit output](pip-audit-S2b-2026-12-01.txt)

## Code scan

`bandit -r app -x "*/tests/*"` excluded test directories and scanned 2,490 lines. It reported **6 Low, 0 Medium, and 0 High** severity findings. All six were B105 findings with Medium confidence. No lines were skipped via `#nosec`. [Saved Bandit output](bandit-S2b-2026-12-01.txt)

| Location | What Bandit flagged | Disposition |
|---|---|---|
| `app/config.py:156` | `bad_password` login failure label | False positive. The string is a failure reason code. |
| `app/config.py:277` | `SECRET_KEY` environment variable name | False positive. The string names the environment variable. |
| `app/config.py:301` | Fixed signing key in `TestConfig` | Accepted as test-only configuration. |
| `app/sample_data.py:53, 62, 71` | Three `None` values in sample password hash fields | False positives. The synthetic seed records contain no password hashes. |

These are the same six flags as in S2a. No code change was required for these findings.

## Automated tests

The full pytest suite passed **483 tests** on Windows. [Saved pytest output](pytest-S2b-2026-12-01.txt)
