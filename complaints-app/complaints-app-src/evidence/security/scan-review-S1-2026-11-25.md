# S1 Security Scan Review — 2026-11-25

Slice: S1 (Foundations). Scans were run on the S1 code on branch `s1-foundations`. Raw outputs are saved beside this file as `pip-audit-S1-2026-11-25.txt` and `bandit-S1-2026-11-25.txt`.

## Dependency audit

Command: `pip-audit -r requirements.txt`

Result: No known vulnerabilities found.

Scope: `requirements.txt` as pinned in S1 (Flask, Flask-SQLAlchemy, Flask-Login, Flask-WTF, alembic) and the dependencies that resolve with them. The result reflects the vulnerability data available on the day of the run. It does not guarantee future results.

## Bandit

Command: `bandit -r app`

Result: 134 Low findings, 0 Medium, 0 High. No files skipped. (S0: 31 Low, 0 Medium, 0 High.)

### B101 — 126 findings

All reported occurrences are `assert` statements in automated test files under `app/core/audit/tests/` and `app/features/*/tests/` (10 files). The count rose from 28 in S0 because S1 added 71 tests.

Reviewed as expected test assertions, not production security checks.
Disposition: retain assertions; no code change.

### B105 and B106 — 8 findings

All 8 are matches on variable or argument names containing "password" or "secret". None is a credential used by the running application.

| Location | Reported value | Review | Disposition |
|---|---|---|---|
| app/config.py:120 | `'bad_password'` | The value of `LOGIN_FAIL_BAD_PASSWORD`, a reason code written to the audit log on a failed login. It is not a password. | False positive; no change |
| app/config.py:131 | `'SECRET_KEY'` | The value of `ENV_SECRET_KEY`, the name of the environment variable the key is read from. It is not a key. | False positive; no change |
| app/config.py:154 | `'test-only-key-not-a-secret'` | The signing key in `TestConfig`, used only by the automated tests. The default `Config` class holds no key. Outside the tests the key comes from the `SECRET_KEY` environment variable, or is a random per-process key with a logged warning. A test asserts that `Config` has no hard-coded key. | Accepted: test-only value; no change |
| app/features/auth/tests/test_auth_provision.py:12 | `'provisioned-password-1'` | A synthetic password constant used by the provisioning tests. | Accepted: test data; no change |
| app/features/auth/tests/test_auth_provision.py:83 | `'short'` | A deliberately too-short password, passed to prove the minimum-length rule rejects it. | Accepted: test data; no change |
| app/sample_data.py:53, 62, 71 | `None` | `"password_hash": None` in the three synthetic sample users. These records hold no password data, and the login system does not use them. | False positive; no change (same as S0) |

## Credential handling (follow-up from S0)

The S0 review said to revisit credential handling when authentication was implemented. In S1:

- Passwords are hashed with `werkzeug.security` before storage, and only the hash is stored. The login and provisioning tests check that the stored hash is not the password.
- `provision-user` reads the password through a hidden prompt with confirmation. It is never a command-line argument, and a test confirms an attempt to pass one is refused. The tests also confirm it is not printed.
- The failed-login audit event stores a reason code and the user id only. It holds no password, no hash and no attempted email address. A test checks this.
- `SECRET_KEY` and `DATABASE_URL` are read from the environment. No key or password is committed.

## Scope and limitations

- Bandit ran on `app/` only. It does not cover `migrations/`, the root-level `tests/` folder or the HTML templates, and it is static analysis of Python source only.
- `pip-audit` finds known published vulnerabilities in dependencies. It does not find flaws in this application's own code.
- No dynamic or penetration testing was done. Security behaviour is evidenced by the automated tests (CSRF, default-deny on every route, cookie flags, idle expiry, open-redirect refusal), not by these scans.
- These scans are supporting evidence, not proof that the application is secure.
- Known S1 limits recorded elsewhere: any logged-in user sees all sample complaints (L-19); audit entries are append-only by convention only until M1, so SC-06 is not met (L-18); there is no login throttling or MFA (L-14); the cookie Secure flag is off for local http and must be on at D1 (decision log, 20 November 2026).
