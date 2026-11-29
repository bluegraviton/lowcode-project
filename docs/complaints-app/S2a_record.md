# S2a record: deadline engine

**Date:** 28 November 2026
**Branch:** `s2a-deadline-engine`
**Core Spec / Build Plan:** V1.3.1
**Database stage:** SQLite (S2a touches no database)
**Status:** S2a is built. The full local suite passed 199 tests after hardening. The smoke test passed and all 22 calendar dates were verified. 

*Format note: S1_record.md was not available when this was written, so the headings are a reasonable guess. Rename or reorder to match S1_record.md.*

## 1. What S2a delivers

A pure working-day module and a version-controlled Irish holiday dataset (Build Plan 3.1; Core Spec Section 5). Nothing else: no model, migration, repository, CLI command, route, template or FEATURES entry.

- **R-DATE-01:** a working day is not a Saturday, Sunday, Good Friday or a listed holiday. Easter Monday is a holiday. No "roll to Monday" logic.
- **R-DATE-02 / V-09:** day 1 is the first working day after the day of receipt. A date outside the years present in the holiday set raises `HolidayRangeError`; an empty set always raises.
- **Rule 8.3.3:** the package takes dates and returns dates, with no clock, database or framework.

## 2. Files

| File | Purpose |
|---|---|
| `app/deadlines/__init__.py` | Package docstring only |
| `app/deadlines/working_days.py` | `is_working_day`, `add_working_days`, `working_days_remaining`, `HolidayRangeError` |
| `app/deadlines/holiday_data.py` | `IE_PUBLIC_HOLIDAYS`, `ie_holiday_dates()`, `CALENDAR` |
| `app/deadlines/tests/test_working_days.py` | 47 tests |
| `app/deadlines/tests/test_holiday_data.py` | 10 tests |
| `tests/test_deadlines_purity.py` | 5 tests (AST scan, rule 8.3.3) |
| `app/config.py` (edited) | Nine added lines: four working-day offsets (5, 20, 40, 5) and `HOLIDAY_CALENDAR_IE` |
| `docs/complaints-app/S2a_record.md` | This file |

## 3. Tests

62 new tests, written before the code. First run: both test files failed to import (missing config constants and modules). All 62 passed after implementation (Python 3.12 sandbox, pytest 9.2.0). Expected full-suite total on the owner's machine: 135 + 62 = 197.

- **Literal expected dates.** Every expected date is a hand-calculated literal with a calendar comment, re-derived independently of the code. No expected value is computed by calling the function under test. The round-trip test is labelled as a consistency check only.
- **Cases (SC-02):** both worked examples; weekends; Good Friday and Easter Monday 2026 and 2027; the October holiday 2026 and 2027; late-Friday receipt; receipt on a holiday Monday; year boundary; day 20, 39, 40 and 41; countdown values around the day-40 due date; range errors; empty set.
- **Dataset tests:** years present are exactly 2026 and 2027; Good Friday and Easter Monday present every year (Easter computed by the Meeus/Jones/Butcher algorithm inside the test file); October holiday is the last Monday; no duplicates; sorted; names non-empty; no fixed total count asserted.
- **Mutation check (sandbox, not kept):** deliberately broke the code in seven ways. Six were caught by the suite (count day of receipt, drop Good Friday 2027, weekend off by one, assume working day out of range, wrong overdue sign, call `date.today()`). The seventh (importing `app.core.clock`) errored at collection only because the sandbox has no `app.core`; the scanner's own self-test covers that import form.
- **Existing architecture scanners** (`test_architecture.py`) were applied to the new files in the sandbox: no sample_data import, no data-store import, no layer file names. The full `test_architecture.py` could not be run in the sandbox.

## 4. Decisions

1. Holiday dataset is a Python module, not a data file: no file access, trivially testable, loaded into the `PublicHoliday` table by S2b's `load-holidays`.
2. Covered years are derived from the holiday set passed in, so an out-of-range date raises instead of being assumed a working day, and an empty set raises.
3. `working_days_remaining` added for the S2b countdown ("due in 2 working days", "overdue by 2").
4. Good Friday is stored in the dataset as a non-working day (it is not a public holiday), named as such.
5. `datetime` arguments are rejected with `TypeError`: a `datetime` never equals a `date`, so it would silently miss every holiday. The Europe/Dublin conversion is S2b's job (R-DATE-02).
6. `HolidayRangeError` subclasses `ValueError` (core/errors.py was not available to check for a project convention).
7. `holiday_data.CALENDAR = "IE"` repeats `HOLIDAY_CALENDAR_IE` from config because the package may not import config; a test keeps them equal.

## 5. Deviations from the build prompt

- Added the `datetime` guard (decision 5) and `CALENDAR` constant (decision 7), both small and tested.
- Four pre-flight files were not attached (`core/errors.py`, `requirements-dev.txt`, `S1_record.md`, the S1 scan review). Work proceeded on stated assumptions: error base class, record format, scan commands.
- Test folder has no `__init__.py`, matching the root `tests/` folder; test file names are unique so either convention works.

## 6. Holiday verification

The calendar uses the Irish statutory holiday dates. A weekend Christmas Day or St Stephen's Day does not automatically make the following Monday a public holiday. Monday 28 December 2026 remains a working day for the deadline engine. The WRC confirms the February rule, the first Mondays in May, June and August, and the last Monday in October.

- [Workplace Relations Commission public holidays](https://www.workplacerelations.ie/en/what_you_should_know/public-holidays)
- [S.I. No. 111 of 2026, regulation 3(1), p. 2](https://www.irishstatutebook.ie/eli/2026/si/111/made/en/pdf#page=2) separately excludes Good Friday from CPC working days.

## 7. Verified holiday dataset

| Date | Name | Verified |
|---|---|---|
| Thu 1 Jan 2026 | New Year's Day | ☑ |
| Mon 2 Feb 2026 | St Brigid's Day | ☑ |
| Tue 17 Mar 2026 | St Patrick's Day | ☑ |
| Fri 3 Apr 2026 | Good Friday (non-working, not a public holiday) | ☑ |
| Mon 6 Apr 2026 | Easter Monday | ☑ |
| Mon 4 May 2026 | May public holiday | ☑ |
| Mon 1 Jun 2026 | June public holiday | ☑ |
| Mon 3 Aug 2026 | August public holiday | ☑ |
| Mon 26 Oct 2026 | October public holiday | ☑ |
| Fri 25 Dec 2026 | Christmas Day | ☑ |
| Sat 26 Dec 2026 | St Stephen's Day | ☑ |
| Fri 1 Jan 2027 | New Year's Day | ☑ |
| Mon 1 Feb 2027 | St Brigid's Day | ☑ |
| Wed 17 Mar 2027 | St Patrick's Day | ☑ |
| Fri 26 Mar 2027 | Good Friday (non-working, not a public holiday) | ☑ |
| Mon 29 Mar 2027 | Easter Monday | ☑ |
| Mon 3 May 2027 | May public holiday | ☑ |
| Mon 7 Jun 2027 | June public holiday | ☑ |
| Mon 2 Aug 2027 | August public holiday | ☑ |
| Mon 25 Oct 2027 | October public holiday | ☑ |
| Sat 25 Dec 2027 | Christmas Day | ☑ |
| Sun 26 Dec 2027 | St Stephen's Day | ☑ |



## 8. Limitations

- **L-21:** the dataset covers 2026 and 2027 only. A complaint whose deadline needs 2028 dates raises `HolidayRangeError` rather than guessing.


## 9. Evidence (to be saved by the owner)

`evidence/security/pytest-S2a-2026-11-28.txt`, `bandit-S2a-2026-11-28.txt`, `pip-audit-S2a-2026-11-28.txt`. Expected: no new dependencies; bandit finds nothing in `app/deadlines` source (108 lines); 45 `B101` assert findings appear only if test folders are scanned, as with S1. The scan-review file is the owner's to write.

## 10. Sandbox limits

The sandbox had only `config.py`, `app/__init__.py`, `clock.py`, `conftest.py` and `test_architecture.py`, with a stub `app/__init__.py`. It could not run the 135 existing tests, the app, or the full `test_architecture.py`. None of that is claimed here.

## 11. AI assistance

Claude generated the module, dataset, tests, config additions and this record from the Core Spec, Build Plan and the build prompt. The owner reviews, runs and verifies before commit.

## 12. Hardening patch (28 November 2026)

Codex critiqued Claude's files. Claude reviewed Codex's findings and largely agreed and designed the fixes.

- `add_working_days` now checks that the start date is within the loaded years, matching `working_days_remaining`. A regression test covers an unsupported start date immediately before the supported range.
- A regression test pins the existing countdown behavior for a Friday deadline across the weekend. The docstring explains why a zero count can still mean a deadline has passed.
- Updated the calendar documentation and test comments to reflect the verified dates and the weekend holiday rule.
- The full local suite passed **199 tests**, including 64 S2a tests. Bandit found no findings in the deadline source. The app-wide scan reported six existing Low findings with tests excluded.

Carried into S2b:

1. Determine overdue status with `today > due` when displaying the countdown.
2. Load holidays in one transaction and check the imported dates against the full expected dataset before using a year, including Good Friday and Easter Monday.
3. Validate audit detail values per action using types, lengths and allowed values. Clarify the config comment to reflect the validation.


### Hardening Patch Detailed

Codex reviewed Claudes files for correctness, structure and security and suggested as follows:

**A small correctness pass is worth doing before S2b.** I reviewed `complaints-app-src`, reran the full suite, and got **197 passed**. No files were changed.

|Priority|Finding|File and line|
|---|---|---|
|**Medium · Correctness**|**An unsupported start date can slip through.** With the shipped calendar, adding one working day to 31 December 2025 returns 2 January 2026. `add_working_days()` advances the date before checking calendar coverage, so the unsupported start date is never checked. I reproduced this.|[working_days.py (line 59)](C:/Users/blueg/lowcode-project/complaints-app/complaints-app-src/app/deadlines/working_days.py:59)|
|**Medium · Integration**|**A partial holiday import is treated as a complete year.** `_covered_years()` considers a year covered as soon as it sees one holiday in that year. If S2b loads an incomplete calendar from SQLite, missing holidays will silently count as working days. The shipped calendar does not have this problem. Validate completeness when S2b loads the calendar.|[working_days.py (line 28)](C:/Users/blueg/lowcode-project/complaints-app/complaints-app-src/app/deadlines/working_days.py:28)|
|**Low · Correctness**|**An overdue deadline can return zero working days.** A Friday deadline checked on Saturday returns `0`, the same count as a deadline due today. That is a valid working-day count, but S2b must compare the dates separately to determine overdue status. The sign of the count alone is insufficient. I reproduced this.|[working_days.py (line 81)](C:/Users/blueg/lowcode-project/complaints-app/complaints-app-src/app/deadlines/working_days.py:81)|
|**Low · Structure**|**The calendar docstring still says verification is pending.** It also calls weekend substitute dates an open item. Both statements are stale now that all 22 dates are checked and the weekend rule has been resolved.|[holiday_data.py (line 7)](C:/Users/blueg/lowcode-project/complaints-app/complaints-app-src/app/deadlines/holiday_data.py:7)|
|**Low · Security, inherited from S1**|**The audit allowlist checks keys only.** The docstring says passwords and narrative text cannot be stored, but arbitrary values under permitted keys still reach the database. Current callers supply limited metadata. The risk grows as S2b adds audit events.|[audit/services.py (line 18)](C:/Users/blueg/lowcode-project/complaints-app/complaints-app-src/app/core/audit/services.py:18)|

I’d fix the start-date check and stale docstring in S2a. Handle calendar completeness and overdue status in S2b, where the database loader and countdown are introduced.

Claude critiqued this, largely but not completely agreed and proposed this:

**Short answer: do a small S2a hardening patch before S2b (about 30 minutes), and defer the rest into S2b.** ChatGPT's review is mostly accurate, but it mis-rates two findings. One of its Low findings is the most important one.

I reproduced the two claims it said it reproduced, against your shipped code, and both are real.

|#|Finding|My rating|When|
|---|---|---|---|
|1|Start date not range-checked|**Low**, not Medium|Now (consistency fix)|
|2|Year counted as covered after one holiday|Real, **low risk**|S2b (loader)|
|3|Overdue shows 0|**Should be higher: the real catch**|Pin it now, fix in S2b|
|4|Stale docstring|Valid, trivial|Now|
|5|Audit allowlist checks keys only|Valid, inherited from S1|Start of S2b, certainly before S3|

**1. Start date.** The output is not wrong. Adding one working day to Wed 31 Dec 2025 gives Fri 2 Jan 2026, because Thu 1 Jan is a holiday, so the answer is correct. Every day the function actually examines is range-checked, and 29 Dec 2025 does raise. What is true is an inconsistency: `working_days_remaining` checks both endpoints, but `add_working_days` doesn't check the start. Add one line and one test. I'd call it a consistency fix, not a correctness bug.

**2. Partial year.** This is a fair design weakness, but the exposure is small. `PublicHoliday` is read-only to the app (Core Spec Section 3), and the only writer is the `load-holidays` CLI. So a partial calendar can only come from a failed or partial load. The fix belongs in S2b: load in one transaction, then check each year before use. SC-02 already requires every seeded year to contain Good Friday and Easter Monday, so extend that assertion to the database contents.

**3. Overdue returning 0. This is the one to take seriously.** Friday 20 Nov due, checked on Saturday or Sunday, returns 0, the same as "due today". Monday correctly gives -1. That follows from my own spec (working days after due, up to and including today), and my tests only pinned the same-day case. A handler checking at the weekend would see a missed regulatory deadline as "0 working days", so the count alone cannot give the overdue status. The fix belongs in S2b: overdue status must come from `today > due`, and the countdown must use that comparison. Do two small things now: a docstring warning on `working_days_remaining`, and a test pinning the Saturday and Sunday behaviour, so S2b can't forget it.

**4. Stale docstring.** Fix it now. A marker reading `holiday_data.py` ("not yet verified", "open verification item") against a record saying all 22 dates are ticked will see a documentation integrity problem. The same stale wording is in the `test_holiday_data.py` docstring and possibly the record, so check all three. State the decision instead: no substitute days are listed because none were adopted.

**5. Audit values.** I haven't seen `audit/services.py`, so I can't confirm the line. But the claim fits the comment in `config.py`, which says a "password, hash or narrative cannot be stored by mistake". That is only true for keys, since any value under a permitted key still goes through. S2b adds new audit actions, so add per-action value checks (types, lengths, enumerated values) at the start of S2b, and reword that config comment. Do not leave it until S3, which adds approval comments.

### Proposed patch (on the S2a branch, before merging)

- `add_working_days` checks the start date's coverage, with one test.
- `working_days_remaining` docstring note, with a test pinning Saturday and Sunday returning 0.
- Fix the stale docstrings in `holiday_data.py` and `test_holiday_data.py`, and the record if needed.
- Re-run the suite and bandit. No full new evidence set is needed for a change this size. Note it in the S2a record.


