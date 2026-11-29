# S1 record

## Initial S1 build — 25 November 2026

Claude built the S1 foundations for the Flask complaints app. S1 introduced SQLite and Alembic migrations for user accounts and audit events, login and logout with CSRF protection, authentication by default for private routes, service-level role checks, and the `provision-user` command. The complaints list moved behind login and continued to use synthetic sample data.

The initial S1 test suite passed **107 tests**. The baseline scan review recorded no known dependency vulnerabilities and 134 Low-severity Bandit findings, with zero Medium or High. The review and hardening work below brought the suite to **135 passing tests**.

[Initial S1 commit](https://github.com/bluegraviton/lowcode-project/commit/e4b57c7038b154333ecb54754112cea7fb0a836b) · [Initial pytest output](../../complaints-app/complaints-app-src/evidence/security/pytest-S1-2026-11-25.txt) · [Initial scan review](../../complaints-app/complaints-app-src/evidence/security/scan-review-S1-2026-11-25.md)

## S1 hardening notes

Written 26 November 2026. Codex reviewed the S1 code. I asked it specifically: "Review this Flask application for correctness, structure and security. List concrete problems with file and line. Do not rewrite it." It raised six findings. Claude checked the findings and prepared the hardening patch. Each finding was reproduced against the S1 code before any change was made. Codex applied the patch and ran the tests on Windows after an independent review of the S1 code.





ChatGPT Findings:



\#	Priority	Finding	File and line

1	Medium · Correctness	Migrations and the app can use different SQLite files. If DATABASE\_URL contains a relative SQLite path, Flask-SQLAlchemy resolves it under Flask’s instance directory, while Alembic’s plain SQLAlchemy engine resolves it from the working directory. A migration can succeed while the app opens a different database and fails at login because the users table is missing. The default absolute path avoids this.	\[app/core/db.py (line 40)](C:/Users/blueg/lowcode-project/complaints-app/complaints-app-src/app/core/db.py:40), \[migrations/env.py (line 26)](C:/Users/blueg/lowcode-project/complaints-app/complaints-app-src/migrations/env.py:26)

2	Medium · Security	Logout clears the browser session but leaves previously issued session cookies valid. The app signs its sessions client-side and keeps no server-side record of logout. A copy of a valid cookie can still authenticate after logout until it expires, provided the account remains active.	\[app/features/auth/routes.py (line 68)](C:/Users/blueg/lowcode-project/complaints-app/complaints-app-src/app/features/auth/routes.py:68), \[app/features/auth/session.py (line 35)](C:/Users/blueg/lowcode-project/complaints-app/complaints-app-src/app/features/auth/session.py:35)

3	Medium · Security	Permanent sessions weaken the configured strong session protection. Every successful login marks the session permanent. In the installed Flask-Login version, a session fingerprint mismatch on a permanent session marks it non-fresh without signing the user out. The app’s access check only requires is\_authenticated, so it still accepts that session.	\[app/features/auth/session.py (line 14)](C:/Users/blueg/lowcode-project/complaints-app/complaints-app-src/app/features/auth/session.py:14), \[app/features/auth/routes.py (line 43)](C:/Users/blueg/lowcode-project/complaints-app/complaints-app-src/app/features/auth/routes.py:43), \[app/features/auth/routes.py (line 62)](C:/Users/blueg/lowcode-project/complaints-app/complaints-app-src/app/features/auth/routes.py:62)

4	Medium · Deployment security	A missing environment setting silently leaves the session cookie without Secure. The factory also overwrites a SESSION\_COOKIE\_SECURE=True value supplied through the config class. This is intentional for local HTTP, but an HTTPS deployment can start with insecure cookie settings despite the config class explicitly enabling the flag.	\[app/\\\\\_\\\\\_init\\\\\_\\\\\_.py:41 (line 41)](C:/Users/blueg/lowcode-project/complaints-app/complaints-app-src/app/\_\_init\_\_.py:41)

5	Low · Correctness	Provisioning can create accounts that the login form always rejects. The CLI service accepts an email longer than 254 characters if it matches the regex, and accepts a password made entirely of spaces if it meets the minimum length. The login form rejects both. The operator receives a success message for an account that cannot sign in through the UI.	\[app/features/auth/services.py (line 83)](C:/Users/blueg/lowcode-project/complaints-app/complaints-app-src/app/features/auth/services.py:83), \[app/features/auth/routes.py (line 23)](C:/Users/blueg/lowcode-project/complaints-app/complaints-app-src/app/features/auth/routes.py:23)

6	Low · Structure	The audit service relies on callers to keep sensitive data out of audit records. Its docstring forbids passwords, hashes and narrative text, but the service validates only the action and persists the supplied dictionary unchanged. Current callers pass limited metadata. A future caller could accidentally store sensitive content without any error.	\[app/core/audit/services.py (line 16)](C:/Users/blueg/lowcode-project/complaints-app/complaints-app-src/app/core/audit/services.py:16)









## Why Fix now

The Build Plan puts these in S1 or in the steps straight after it: S1 lists "secure cookies, idle expiry" and "`DATABASE\\\\\\\\\\\\\\\_URL` from the environment"; D1 needs a synthetic user to log in on the hosted URL, which needs a working Secure cookie; M1 removes "SQLite-only settings". So the fixes are not made redundant by later slices. One of them (finding 1) is SQLite-only code and is removed at M1.

## Fixed

|#|Problem|Fix|
|-|-|-|
|3|Sessions were marked permanent, and with a permanent session Flask-Login's "strong" protection only marks the session non-fresh. A copied session cookie replayed from another browser or address still worked. The S1 report's claim of strong protection was wrong in practice.|Sessions are no longer permanent. The 30-minute idle limit is enforced by a last-seen time in the session, checked on each request through `core/clock`. A session with no last-seen time counts as expired. A cookie replayed from another browser or address is now refused.|
|1|A relative `DATABASE\\\\\\\\\\\\\\\_URL` such as `sqlite:///name.db` was resolved into `instance/` by the app but into the working directory by Alembic, so a migration could succeed on a different file from the one the app opened.|`database\\\\\\\\\\\\\\\_url()` turns a relative SQLite path into an absolute path in `instance/`, so both always open the same file. SQLite-only; remove at M1.|
|4|The factory overwrote `SESSION\\\\\\\\\\\\\\\_COOKIE\\\\\\\\\\\\\\\_SECURE` from the environment, so a config class that set it to `True` was ignored.|The flag is on if either the config class or the environment turns it on. Neither can switch it off. It must still be on at D1.|
|5|`provision-user` could create accounts the login form always rejects: an email longer than 254 characters, or a password of only spaces.|Provisioning now applies the same limits. The email limit is one constant (`EMAIL\\\\\\\\\\\\\\\_MAX\\\\\\\\\\\\\\\_LENGTH`) used by both the form and the service. Passwords with spaces inside are still allowed.|
|6|The audit service trusted callers not to put passwords, hashes or narrative text in `change\\\\\\\\\\\\\\\_details`.|`config.AUDIT\\\\\\\\\\\\\\\_DETAIL\\\\\\\\\\\\\\\_KEYS` lists the keys each action may carry. `record\\\\\\\\\\\\\\\_event` rejects any other key, naming the key but never its value. Each new audit action in S2 and later needs a key list in `config.py`.|
|Additional|On Windows, two tests in tests/test\_database\_url.py failed because they compared URL strings and SQLAlchemy rendered C: as C%3A.|The tests now compare the decoded database paths using make\_url() and Path. No application code changed. All 135 tests passed on rerun.|

Tests went from 107 to 135. Three existing tests in `test\\\\\\\\\\\\\\\_auth\\\\\\\\\\\\\\\_security.py` were rewritten because they encoded the old permanent-cookie design (the cookie `Expires` check and the two idle-expiry tests). Two of those drove the wrong clock after the change, so one of them would have passed whatever the app did. All three now move the app's own clock. No assertion was deleted without a replacement, and no other existing test changed. Each fix was checked by undoing it and confirming a test fails.

## Not fixed

* **#2: Logout does not invalidate a cookie that was already issued (review finding 2).** Sessions are stateless signed cookies. A copy of the cookie works until the idle limit passes, and the thief's own requests keep it alive. Revoking it would need server-side session state: a new table and a migration, which is outside S1. Recorded as L-20. Controls that remain: HttpOnly, the Secure flag at D1, idle expiry, and the active-user check on every request. Put this in the F-1 STRIDE row as a session-replay risk with that residual.
* **No absolute session lifetime.** Expiry slides with each request. The Core Spec asks for idle expiry only, so this is a known property and not a defect.
* **CSRF token lifetime.** Flask-WTF's default one hour applies, so a login page left open longer fails on submit with a 400. Left as it is.
* **Login throttling and database-enforced append-only audit.** Already recorded as L-14 and L-18.

## 

## Additional Actions

Limitations register updated
Decision log updated.

Security scan run again. After S1 hardening, pip-audit reported no known dependency vulnerabilities. Bandit scanned 1,555 lines and reported 161 Low-severity findings, with no Medium- or High-severity findings and no lines skipped via #nosec. These totals match Claude’s hardening run.

Security scan documentation updated.

