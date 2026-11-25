# Decision log

Format: `date | decision | reason | consequence`.

| Date | Decision | Reason | Consequence |
|---|---|---|---|
| 11 November 2026 | Database staged: sample data (S0), then SQLite (S1 to S2b), then PostgreSQL at M1 | Follows the lecturer's instruction to start with SQLite; the delivered build needs PostgreSQL | Three data stages; the suite is re-run unchanged on PostgreSQL at M1 |
| 11 November 2026 | Repository layer chosen so each switch of data store changes one file per feature | Keeps routes, services and templates unchanged between stages | Only `repository.py` files import the data store; a test enforces this for the sample data in S0 |
| 11 November 2026 | PostgreSQL required for the delivered build | SQLite has no database roles or privilege revocation, and ignores row locks | SC-06 and R-SEC-03 can only be built and proven at M1; M1 cannot be cut or pushed past S3 |
| 11 November 2026 | Deployment deferred from S0 to D1, and D1 moved to after M1 | Local-first development; the hosted database test needs PostgreSQL | S0 deploys nothing; hosting is researched in S0 and deployed at D1 in week 8 |
| 11 November 2026 | AWS adopted as the working hosting assumption pending the lecturer's hosting sessions; claims to verify before M1 | The course is expected to cover hosting later; AWS is the provider researched in S0 | Claims listed in `evidence/deployment/hosting-options.md` must be checked by the end of week 7; no AWS account until about week 7 |
| 20 November 2026 | audit_events.complaint_id is a plain nullable integer with no foreign key until S2b | The complaints table does not exist until S2b | S2b adds the foreign key in its own migration; until then the database does not check that the complaint exists |
| 20 November 2026 | The audit service, model and repository live in app/core/audit, not in a feature | Build Plan 8.2 places the audit service in core/; it serves every feature | Features call it through app.core.audit.services only; it is not in the FEATURES list |
| 20 November 2026 | core.db.transaction() lets services own the transaction without importing the session | Build Plan 8.3.4 and 8.3.8: services own transactions but never import the database session or models | Services import transaction() only; repositories never commit; a test scans the source |
| 20 November 2026 | The session cookie Secure flag is off by default and set from the SESSION_COOKIE_SECURE environment variable | Local development runs over plain http, where a Secure cookie would not be sent | Must be ON at D1, when the app is served over https |
| 20 November 2026 | If SECRET_KEY is not set, create_app uses a random key for that process and logs a warning | Never a hard-coded key (Core Spec 10.1); a random key keeps local runs simple | Sessions reset on restart for local runs without SECRET_KEY; a hosted run must set SECRET_KEY from the environment |
| 20 November 2026 | require_role is proved only by a route registered inside the tests until S2b | S1 has no product route that is restricted to a role | The first real uses come with S2b (handler-only complaint creation) and S3 (reviewer-only approvals); SC-07 is only partly met until then |
