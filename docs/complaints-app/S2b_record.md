# S2b record: intake and milestones

**Date:** 30 November 2026
**Branch:** `s2b-intake-milestones`
**Core Spec / Build Plan:** V1.3.1 / V1.3.2
**Database stage:** SQLite (PostgreSQL arrives at M1)
**Status:** Built in three parts and planned for one combined S2b commit. All 483 tests passed locally on Windows, and the manual checks passed.

## 1. What S2b delivers

**Part 1 (models, migration, holidays, seed, scoped list).** Complaint, Milestone, Correspondence and PublicHoliday models; migration `0002_intake_schema` (also adds the `audit_events.complaint_id` foreign key promised in the decision log); `app/core/holidays` (load, completeness check); `load-holidays` and `seed` commands; the complaints repository on SQLite; `milestones` and `correspondence` features registered with empty blueprints; scoped list; local-date helpers (Europe/Dublin); audit value checks (type and length); `tzdata` dependency.

**Part 2 (intake service).** `create_complaint` in one transaction (A-2): validation (SC-03, R-SEC-01), reference `CMP-<year>-<nnnn>`, complaint, three milestones, acknowledgement draft, `complaint_created` audit event. Receipt date has no update path.

**Part 3 (screens and countdown).** Intake form, `POST /complaints`, case page, countdown text, "Next deadline" column, navigation link for handlers, flashed messages, updated banner and captions.

## 2. Files

See the NEW and MODIFIED tables in the delivery message (one per zip). Migration: `migrations/versions/0002_intake_schema.py`. Template file: `app/features/correspondence/message_templates/acknowledgement.txt`.

## 3. Tests

Baseline 199. After part 1: 328. After part 2: 394. After part 3: 483. Tests were written first and run red before the code in each part. Expected dates are hand-derived literals (the six intake dates and the eight seeded complaints' milestone dates were derived by hand from the calendar, then matched by the code). One existing test (`test_every_get_route_is_covered`) was replaced by `test_every_path_parameter_has_a_sample_value` as the prompt asked.

Mutation check (sandbox only, not kept): six breakages, each caught by the suite: future-date check removed; handler scoping removed (list, and case page); transaction removed from intake; overdue decided by the count's sign instead of the dates; a `received_date` update function added.

### 3.1 My local checks — 1 December 2026

I ran the full suite in VS Code on Windows and all **483 tests passed**. I then migrated a fresh SQLite database to `0002 (head)`, ran the holiday loader twice to check that it did not add duplicates, and seeded eight synthetic complaints. I signed in as a sample handler and checked that the list showed only their cases, with a next deadline and a way to log a complaint.

I logged a synthetic complaint received on **22 October 2026**. The case page showed the acknowledgement due on **30 October**, the progress update due on **20 November**, and the day-40 notification due on **18 December**. The first two were overdue when I tested. The last was still upcoming, and the acknowledgement was shown as a draft. I also tried a future receipt date and an invalid email. The form refused both and did not create a case.

I signed in as the reviewer and checked that I could open cases across both handlers but could not log a complaint. As the other handler, I opened the new case URL and got the **Not allowed** page. I checked the list, intake form, and case page at **375 CSS pixels** for horizontal page scrolling and used Tab to check the form's keyboard order.

[A-2 screenshot 1](../../complaints-app/complaints-app-src/evidence/automations/A-2-intake-2026-12-01_1.png) · [Screenshot 2](../../complaints-app/complaints-app-src/evidence/automations/A-2-intake-2026-12-01_2.png) · [Screenshot 3](../../complaints-app/complaints-app-src/evidence/automations/A-2-intake-2026-12-01_3.png) · [Access denial](../../complaints-app/complaints-app-src/evidence/automations/A-2-intake-2026-12-01_4.png) · [S2b scan review and test evidence](../../complaints-app/complaints-app-src/evidence/security/scan-review-S2b-2026-12-01.md)

## 4. Decisions (D-1 to D-12)

D-1 list stays at `GET /` (`complaints.index`); `GET /complaints/new`, `POST /complaints`, `GET /complaints/<int:complaint_id>` added. D-2 not-assigned case is a 403 with a `permission_denied` event carrying the complaint id and reason `not_assigned`; missing id is 404; only handlers create. D-3 reference `CMP-<Dublin year>-<highest+1>`, UNIQUE as backstop, collision becomes `DuplicateReference` then "please try again". D-4 `app/core/holidays`, idempotent loader, completeness check per present year. D-5 seed by email and reference, hidden password prompt only when needed, SD-3 milestone rules. D-6 `milestones` and `correspondence` features. D-7 audit value type and length checks. D-8 `tzdata==2026.6`. D-9 Bootstrap utilities only. D-10 one acknowledgement template. D-11 400 on failure, 303 on success. D-12 overdue by comparing dates.

## 5. Deviations and small decisions to confirm

1. `create_complaint` calls `require_role` **before** opening the transaction (a denial commits its own audit event; nesting it inside would commit the same way but read confusingly).
2. `ValidationFailed` gained an optional `problems` list so the form can show every problem in the error summary. Backward compatible.
3. The email shape check in `complaints/services.py` copies the regex in `auth/services.py` (the prompt allowed no other auth change).
4. Each feature `__init__.py` imports its own models so `create_app()` always puts every table in the metadata (the correspondence model otherwise would not be imported until it has a repository).
5. Only the acknowledgement template version is defined in `TEMPLATE_VERSIONS` (the prompt said "per type", but the other three templates do not exist until S4).
6. The countdown falls back to date-only text (no working-day count) if the holiday calendar is empty or incomplete or today is outside it, rather than failing the page.
7. Redress is shown with a euro sign (`CURRENCY_SYMBOL`): an assumption, the Core Spec names no currency.
8. Seeded complaints use `clock.now()` for their audit events (the audit service cannot back-date), so audit times show the seed run, not the sample dates.
9. The `forbidden.html` wording changed from "Your role does not allow this action" to "You are not allowed to do this", because a not-assigned denial is not a role problem.
10. The countdown for the seeded closed complaint 2 shows its day-40 notification as waived "missed" (rule SD-3 / R-CLOSE-03), although its sample `day40_outcome` is `notified_before_outcome`. Seed data keep the sample values; no correspondence is seeded.

11. Codex reviewed S2b for correctness, structure and security and presented five findings: rollback after a populated downgrade (L-28), extra holiday rows (L-29), case detail lookup outside repository scoping (decision log, 1 December 2026), denial auditing on GET requests (decision log, 1 December 2026), and partial seed failures (L-30). Claude confirmed the rollback issue on a seeded database. Codex and Claude agreed that none of the findings justified a separate S2b hardening patch, so I recorded the findings and their follow-ups in the project documentation.

## 6. Existing tests changed

| Test file | Before | After | Why |
|---|---|---|---|
| `complaints/tests/test_complaints_repository.py` (3 tests) | Called `list_complaints()` with no app or data | Same assertions, using the `seeded` fixture and an app context | Repository now reads SQLite |
| `complaints/tests/test_complaints_services.py` (4 tests) | `list_complaint_rows()` | Same assertions, `list_complaint_rows(<reviewer actor>)` on seeded data | Service is scoped by actor; reviewers see all |
| `complaints/tests/test_complaints_routes.py` (2 tests) | `handler_client` listed every sample complaint and every status | Reviewer client on seeded data; assertions unchanged. Docstring updated | Handlers see assigned cases only |
| `tests/test_no_get_writes.py` | Users and audit snapshot; guard that no GET route has path parameters | All six tables snapshotted; parameterised routes exercised with a real complaint id; unknown parameter fails loudly; new test that the case routes are covered | Prompt Section 6 |
| `tests/test_default_deny.py` | `assert not rule.arguments` | Sample value per path parameter, loud failure otherwise; the 302-to-login assertions, `("GET", "/")` and `("POST", "/logout")` still checked | Prompt Section 6 |
| `conftest.py` | n/a | Fixtures added only: `holidays_loaded`, `seeded`, `actor_for`, `login_as`, `make_complaint` | New data |
| `test_every_get_route_is_covered` | Failed if any GET route had parameters | Replaced by `test_every_path_parameter_has_a_sample_value` | The old guard's rule (extend the test before adding routes) now lives in the mapping |

Unchanged: `test_architecture.py`, `test_sample_data.py`, all audit tests, all auth tests, `test_migrations.py`, `test_timestamps.py`, `app/deadlines` tests.

## 7. Stage sweep (file, old premise, new premise)

| File | Old premise | New premise |
|---|---|---|
| `app/config.py` | Banner "Prototype S1: complaints are sample data only" | "Prototype S2b: all data is synthetic..." |
| `app/config.py` | Audit section "S1 events only"; comment claims a narrative cannot be stored | All current events; comment says keys, types and lengths are checked |
| `app/core/audit/models.py` | `complaint_id` is a plain integer until S2b | Foreign key to `complaints.id` |
| `app/core/audit/services.py` | Docstring: keys only | Keys, value types and lengths |
| `app/core/clock.py` | Only `now()` | Plus `local_date()` and `local_today()` |
| `app/cli.py` | "In S1 there is one" command | Three commands |
| `app/features/complaints/__init__.py` | "sample complaints list (temporary until S1)" | Scoped list, intake, case page, seed |
| `app/features/complaints/repository.py` | "In S0 the store is app.sample_data" | SQLite; sample data only for the seed |
| `app/features/complaints/routes.py` | "Temporary: S1 puts this behind login" | Scoped list, form, case page |
| `app/features/complaints/templates/complaints/index.html` | Caption "Sample complaints (synthetic data)" | "Complaints you can see (all data is synthetic)" |
| `app/sample_data.py` | "slice S0"; dates "approximate ... recalculated once S2a exists" | Source for the seed; dates fixed and drift (L-23) |
| `app/features/auth/templates/auth/forbidden.html` | "Your role does not allow this action" | "You are not allowed to do this" |
| `README.md` | Slice S1, complaints still sample data, `Where SQLite plugs in` | Slice S2b; new commands, folders, SQLite for all tables |
| Test docstrings (routes, services, repository, no-get-writes, default-deny) | Premises of sample data / every user sees every complaint | Updated; new tests tagged "Stage-specific: SQLite" |
| `app/deadlines/holiday_data.py` (not changed: out of scope) | "S2b's load-holidays command will copy these rows ... until then the functions take ie_holiday_dates() directly" | Stale. Suggested wording: "load-holidays copies these rows into the PublicHoliday table; the date functions take the stored dates." Owner to decide. |

## 8. Limitations

See the register text in the delivery message (L-19 deleted, L-11 reworded, L-22 to L-26 added).

In addition:  L-27: Handlers cannot correct complainant contact details or add notes after intake | S2b captures the initial complaint and has no post-intake correction or notes workflow, a validly formatted but incorrect email can remain on the case and in an acknowledgement draft. Corrections require manual operator action.

## 9. Sandbox limits

Claude used Python 3.12.3 on Linux and exercised the hidden password prompt through Click's test runner and with piped input. Section 3.1 records my later Windows and browser checks, including a fresh SQLite migration.

## 10. AI assistance

Claude generated the code, tests, migration (Alembic autogenerate, then hand edit), templates and this record from the Core Spec, Build Plan and the build prompt. The owner reviewed, ran and verified before commit with Codex guidance.


## 11. **Future feature — Audited contact corrections and case notes**

To Be Considered

Allow the assigned handler to correct the complainant’s contact details and add timestamped notes to an open case. Require a reason for each correction and record who made it, when, and which fields changed. Keep the original receipt date, complaint reference, and deadlines. If the email changes, flag any unsent draft addressed to the old email and require the handler to confirm the recipient before sending. Approved and sent correspondence stays in the case history.
