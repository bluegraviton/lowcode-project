# Decision log

Format: `date | decision | reason | consequence`.

|Date|Decision|Reason|Consequence|
|-|-|-|-|
|11 November 2026|Database staged: sample data (S0), then SQLite (S1 to S2b), then PostgreSQL at M1|Follows the lecturer's instruction to start with SQLite; the delivered build needs PostgreSQL|Three data stages; the suite is re-run unchanged on PostgreSQL at M1|
|11 November 2026|Repository layer chosen so each switch of data store changes one file per feature|Keeps routes, services and templates unchanged between stages|Only `repository.py` files import the data store; a test enforces this for the sample data in S0|
|11 November 2026|PostgreSQL required for the delivered build|SQLite has no database roles or privilege revocation, and ignores row locks|SC-06 and R-SEC-03 can only be built and proven at M1; M1 cannot be cut or pushed past S3|
|11 November 2026|Deployment deferred from S0 to D1, and D1 moved to after M1|Local-first development; the hosted database test needs PostgreSQL|S0 deploys nothing; hosting is researched in S0 and deployed at D1 in week 8|
|11 November 2026|AWS adopted as the working hosting assumption pending the lecturer's hosting sessions; claims to verify before M1|The course is expected to cover hosting later; AWS is the provider researched in S0|Claims listed in `evidence/deployment/hosting-options.md` must be checked by the end of week 7; no AWS account until about week 7|
|20 November 2026|audit\_events.complaint\_id is a plain nullable integer with no foreign key until S2b|The complaints table does not exist until S2b|S2b adds the foreign key in its own migration; until then the database does not check that the complaint exists|
|20 November 2026|The audit service, model and repository live in app/core/audit, not in a feature|Build Plan 8.2 places the audit service in core/; it serves every feature|Features call it through app.core.audit.services only; it is not in the FEATURES list|
|20 November 2026|core.db.transaction() lets services own the transaction without importing the session|Build Plan 8.3.4 and 8.3.8: services own transactions but never import the database session or models|Services import transaction() only; repositories never commit; a test scans the source|
|20 November 2026|The session cookie Secure flag is off by default and set from the SESSION\_COOKIE\_SECURE environment variable|Local development runs over plain http, where a Secure cookie would not be sent|Must be ON at D1, when the app is served over https|
|20 November 2026|If SECRET\_KEY is not set, create\_app uses a random key for that process and logs a warning|Never a hard-coded key (Core Spec 10.1); a random key keeps local runs simple|Sessions reset on restart for local runs without SECRET\_KEY; a hosted run must set SECRET\_KEY from the environment|
|20 November 2026|require\_role is proved only by a route registered inside the tests until S2b|S1 has no product route that is restricted to a role|The first real uses come with S2b (handler-only complaint creation) and S3 (reviewer-only approvals); SC-07 is only partly met until then|
|26 November 2026|Idle expiry is enforced by a last-seen time in the session, and sessions are never permanent|Flask-Login's strong protection only signs a user out on a changed address or browser if the session is not permanent|The session cookie ends when the browser closes. A user whose address or browser changes is signed out|
|26 November 2026|Relative SQLite paths in `DATABASE_URL` are made absolute inside `instance/` by `database_url()`|Flask-SQLAlchemy and Alembic resolved relative paths differently and opened two databases|Remove this SQLite-only code at M1 with the other SQLite settings|
|26 November 2026|The Secure cookie flag is on if the config class or the environment turns it on. Neither can turn it off|The factory used to overwrite a `True` setting from the config class|The flag must be on at D1. Add this to the D1 checklist|
|26 November 2026|The audit service accepts only the `change_details` keys listed per action in `config.AUDIT_DETAIL_KEYS`|A docstring alone could not prevent a caller from passing unexpected fields|Each new audit action needs a key list in `config.py`|
|26 November 2026|Provisioning applies the same limits as the login form (email up to 254 characters, no whitespace-only password)|Accounts could be created that the login form always rejected|Invalid credentials are rejected before an account is created|
|26 November 2026|Logout does not revoke session cookies already issued (see L-20)|Sessions are stateless signed cookies. Revocation needs server-side state and a migration|Accepted until a later slice. Include this risk in the F-1 STRIDE row|
|28 November 2026 | Complaint-record retention set at six years from the later of case closure and end of service, rather than from closure alone | Reg. 117(1)(b) anchors the period to the date the firm ceased to provide any financial service; closure alone could be shorter than the statutory minimum. Applying limb (b) to complaint records is an interpretation | The prototype retains everything and records no end-of-service date; a production system would need that date from the policy system. GDPR write-up cites Regs 115(1)(f), (m) and 117(1)(b)|



