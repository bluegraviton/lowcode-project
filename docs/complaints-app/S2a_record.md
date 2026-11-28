# S2a record: deadline engine

**Date:** 28 November 2026
**Branch:** `s2a-deadline-engine`
**Core Spec / Build Plan:** V1.3.1
**Database stage:** SQLite (S2a touches no database)
**Status:** Built and tested in a sandbox (62 new tests pass there). The full suite, the app smoke test and the holiday verification are still to be done on the owner's machine.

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

## 6. Open verification items (owner)

1. Whether a substitute public-holiday date applies when 25 and 26 December fall on a weekend (26 Dec 2026 is a Saturday; 25 Dec 2027 is a Saturday and 26 Dec 2027 a Sunday). No substitutes are in the dataset. No S2a test depends on the answer.
2. The St Brigid's Day rule (believed to be the first Monday in February, or 1 February itself if that is a Friday; unverified).
3. The first and last Monday rules for the May, June, August and October holidays.
4. Source: https://www.workplacerelations.ie/en/what_you_should_know/public-holidays

## 7. Holiday dataset (tick once checked against the WRC page)

| Date | Name | Verified against WRC |
|---|---|---|
| Thu 1 Jan 2026 | New Year's Day | ☐ |
| Mon 2 Feb 2026 | St Brigid's Day | ☐ |
| Tue 17 Mar 2026 | St Patrick's Day | ☐ |
| Fri 3 Apr 2026 | Good Friday (non-working, not a public holiday) | ☐ |
| Mon 6 Apr 2026 | Easter Monday | ☐ |
| Mon 4 May 2026 | May public holiday | ☐ |
| Mon 1 Jun 2026 | June public holiday | ☐ |
| Mon 3 Aug 2026 | August public holiday | ☐ |
| Mon 26 Oct 2026 | October public holiday | ☐ |
| Fri 25 Dec 2026 | Christmas Day | ☐ |
| Sat 26 Dec 2026 | St Stephen's Day | ☐ |
| Fri 1 Jan 2027 | New Year's Day | ☐ |
| Mon 1 Feb 2027 | St Brigid's Day | ☐ |
| Wed 17 Mar 2027 | St Patrick's Day | ☐ |
| Fri 26 Mar 2027 | Good Friday (non-working, not a public holiday) | ☐ |
| Mon 29 Mar 2027 | Easter Monday | ☐ |
| Mon 3 May 2027 | May public holiday | ☐ |
| Mon 7 Jun 2027 | June public holiday | ☐ |
| Mon 2 Aug 2027 | August public holiday | ☐ |
| Mon 25 Oct 2027 | October public holiday | ☐ |
| Sat 25 Dec 2027 | Christmas Day | ☐ |
| Sun 26 Dec 2027 | St Stephen's Day | ☐ |

## 8. Limitations to record

- **L-20 (proposed):** the dataset covers 2026 and 2027 only. A complaint whose deadline needs 2028 dates raises `HolidayRangeError` rather than guessing.
- **L-21 (proposed, delete once verified):** substitute public-holiday dates for weekend Christmas holidays are not in the dataset (open item 1).

## 9. Evidence (to be saved by the owner)

`evidence/security/pytest-S2a-2026-11-28.txt`, `bandit-S2a-2026-11-28.txt`, `pip-audit-S2a-2026-11-28.txt`. Expected: no new dependencies; bandit finds nothing in `app/deadlines` source (108 lines); 45 `B101` assert findings appear only if test folders are scanned, as with S1. The scan-review file is the owner's to write.

## 10. Sandbox limits

The sandbox had only `config.py`, `app/__init__.py`, `clock.py`, `conftest.py` and `test_architecture.py`, with a stub `app/__init__.py`. It could not run the 135 existing tests, the app, or the full `test_architecture.py`. None of that is claimed here.

## 11. AI assistance

Claude generated the module, dataset, tests, config additions and this record from the Core Spec, Build Plan and the build prompt. The owner reviews, runs and verifies before commit.
