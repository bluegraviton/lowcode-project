# S1 hardening scan review — 27 November 2026

## Dependency audit

`pip-audit -r requirements.txt` reported no known vulnerabilities. The hardening patch did not change dependencies. [Saved pip-audit output](pip-audit-S1-hardening-2026-11-27.txt)

## Code scan

`bandit -r app` scanned 1,555 lines with zero lines skipped via `#nosec`. It reported **161 Low-severity findings, 0 Medium, and 0 High**, up from 134 Low findings in the original S1 scan. Bandit classified 151 detections as High confidence and 10 as Medium confidence. [Saved Bandit output](bandit-S1-hardening-2026-11-27.txt) · [Original S1 review](scan-review-S1-2026-11-25.md)

- **B101 — 151 findings, up from 126.** These are assertions in automated tests. Keep them as test checks.
- **B105 and B106 — 10 findings, up from 8.** The two new B105 findings are test data. The existing config findings now appear at lines 122, 135 and 159. The provisioning test findings remain at lines 12 and 83.

| New finding | Review | Disposition |
|---|---|---|
| `app/core/audit/tests/test_audit_details.py:32` | Dummy value used to check that an audit validation error omits the supplied value | Accepted as test data |
| `app/features/auth/tests/test_auth_hardening.py:151` | Synthetic password used to check that passwords can contain spaces | Accepted as test data |

No code changes were required for the scan findings. The full pytest suite passed all 135 tests after the two Windows SQLite URL tests were corrected to compare decoded paths. Those tests are under the top-level `tests/` folder, outside the scope of `bandit -r app`.
