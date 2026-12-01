# Complaints App

Coursework prototype of an internal complaints-handling web app. All data is synthetic. This is **slice S2b (Intake and milestones)** on SQLite: login, an audit service, the working-day deadline engine, complaints, milestones and the holiday calendar stored in the database, and the `provision-user`, `load-holidays` and `seed` commands. See Core Spec V1.3.1 and Build Plan V1.3.2.

## Run it on Windows (PowerShell, from VS Code)

Tested with Python 3.12; Python 3.10 or later is expected to work. Open the project folder in VS Code, then open a terminal (Terminal > New Terminal).

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

If activation is blocked ("running scripts is disabled"), allow scripts for this terminal session only, then activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### Set the secret key

Sessions are signed with `SECRET_KEY`, which comes from the environment and is never stored in the code. Generate one and set it for this terminal (repeat in each new terminal):

```powershell
$env:SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
```

If it is not set, the app uses a random key and prints a warning; everyone is logged out whenever it restarts.

### Create the database, the holiday calendar and the first users

The SQLite file is created at `instance/complaints.db` (not committed to Git). To use a different database, set `DATABASE_URL` first, for example `$env:DATABASE_URL = "sqlite:///C:/temp/complaints.db"`.

```powershell
alembic upgrade head
flask --app app provision-user --name "Aoife Marlowe" --email aoife.marlowe@example.com --role handler
flask --app app provision-user --name "Niamh Kilbride" --email niamh.kilbride@example.com --role compliance
```

Each `provision-user` asks for a password (at least 12 characters) twice. The prompt is hidden, and the password is never an argument. Use synthetic names and `example.com` addresses.

Load the holiday calendar (needed for every deadline; safe to run again, the second run inserts 0):

```powershell
flask --app app load-holidays
```

To fill the database with the synthetic sample complaints, run `seed`. It reuses sample users that already exist (matched by email) and asks for a hidden password only if it has to create one. It never changes a complaint that is already there. Sample dates are fixed, so the deadlines of seeded complaints drift into "overdue" as real time passes.

```powershell
flask --app app seed
```

The sample users are `aoife.marlowe@example.com` and `cathal.reddin@example.com` (handlers) and `niamh.kilbride@example.com` (compliance reviewer).

### Run the app and log in

```powershell
flask --app app run --debug
```

`--debug` is for local use only. Never use it on a network-facing server.

Open http://127.0.0.1:5000/ . You are sent to the login page; sign in with a user you created. The complaints list (only the cases assigned to you, if you are a handler) appears, with your name and role and a **Log out** button at the top. Handlers also see a **Log a complaint** button; each reference opens the case page with its deadlines. http://127.0.0.1:5000/health needs no login. Stop the server with Ctrl+C.

### Run the tests

```powershell
pytest
```

Tests use their own temporary databases and a fixed test key. They need no `SECRET_KEY`, no migration and no users.

### Select the interpreter in VS Code

Press Ctrl+Shift+P, choose **Python: Select Interpreter**, then pick the one under `.venv` (it shows `.\.venv\Scripts\python.exe`). Open a new terminal afterwards; it should show `(.venv)` at the start of the prompt.

### macOS and Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
alembic upgrade head
flask --app app load-holidays
flask --app app seed
flask --app app run --debug
pytest
```

## Security scan

With the virtual environment active, from the project root:

```powershell
pip-audit -r requirements.txt
bandit -r app
```

Save each output under `evidence/security/` with the date and a one-line caption.

## Folder layout

```
app/
  __init__.py       create_app() and the ONE FEATURES list
  config.py         all enumerations and tunables; Config and TestConfig
  cli.py            operator commands (provision-user, load-holidays, seed)
  sample_data.py    synthetic users and complaints (loaded by `seed`; repository files only)
  templates/        shared layout (base.html)
  core/             shared code, not a feature
    db.py           database object, DATABASE_URL, UTC timestamps, transaction()
    clock.py        the one now()
    clock.py        the one now(), plus local_date() and local_today() (Europe/Dublin)
    errors.py       typed errors
    audit/          AuditEvent model, repository and service (append-only)
    holidays/       PublicHoliday model, repository and service (load-holidays)
  deadlines/        pure working-day functions and the holiday dataset
  features/
    health/         GET /health
    auth/           login, logout, default-deny, users, role checks
    complaints/     the scoped complaints list and the seed
    milestones/     milestones (deadlines) of a complaint
    correspondence/ outgoing messages (table only so far)
alembic.ini, migrations/   schema history; every schema change is a migration
tests/              cross-cutting tests only
conftest.py         app, client and logged-in client fixtures for all tests
evidence/           automations, security, diagrams, deployment, ai
docs/               limitations register, decision log
```

Request chain: route, then service, then repository, then model. Routes only validate and render. Services hold logic, own the transaction (`core.db.transaction()`) and call only their own repository or another module's public services. Only `repository.py` files import models, the database session or (for the seed) `app.sample_data`; tests enforce this by scanning the source. Repositories never commit.

## Add a feature

1. Create `app/features/<name>/` with `__init__.py` (containing `register(app)`), `routes.py`, `services.py`, `repository.py`, `models.py` (if it has tables), `templates/<name>/` and `tests/`. Use the Blueprint name `<name>`; test file names must be unique across the project (prefix with the feature name).
2. Add one line to `FEATURES` in `app/__init__.py`, with its import.
3. Put any new enumerations in `app/config.py`.
4. Add a migration for any schema change: `alembic revision --autogenerate -m "message"`, then review it by hand.

Every route except login and health requires login by default, so a new route needs no decorator. A test fails if a feature folder is missing from `FEATURES`, or if a route with path parameters is added without extending the default-deny and no-GET-write tests. Full checklist: Build Plan Section 8.6.

## Where SQLite plugs in

Users, audit events, complaints, milestones, correspondence and holidays are all stored in SQLite through their own `repository.py` files. `app/sample_data.py` is now only the source for the `seed` command. PostgreSQL arrives at step M1 with no repository edits expected: the models, migrations and `database_url()` are written to run on both. The `tzdata` package is a dependency because Windows has no timezone database for `zoneinfo`.
