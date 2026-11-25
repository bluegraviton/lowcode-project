# Complaints App

Coursework prototype of an internal complaints-handling web app. All data is synthetic. This is **slice S1 (Foundations)**: SQLite, login, an audit service and the `provision-user` command. The complaints list is still sample data (it moves to SQLite in S2b). See Core Spec V1.3 and Build Plan V1.3.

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

### Create the database and the first users

The SQLite file is created at `instance/complaints.db` (not committed to Git). To use a different database, set `DATABASE_URL` first, for example `$env:DATABASE_URL = "sqlite:///C:/temp/complaints.db"`.

```powershell
alembic upgrade head
flask --app app provision-user --name "Aoife Marlowe" --email aoife.marlowe@example.com --role handler
flask --app app provision-user --name "Niamh Kilbride" --email niamh.kilbride@example.com --role compliance
```

Each `provision-user` asks for a password (at least 12 characters) twice. The prompt is hidden, and the password is never an argument. Use synthetic names and `example.com` addresses.

### Run the app and log in

```powershell
flask --app app run --debug
```

`--debug` is for local use only. Never use it on a network-facing server.

Open http://127.0.0.1:5000/ . You are sent to the login page; sign in with a user you created. The complaints list appears, with your name and role and a **Log out** button at the top. http://127.0.0.1:5000/health needs no login. Stop the server with Ctrl+C.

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
flask --app app provision-user --name "Aoife Marlowe" --email aoife.marlowe@example.com --role handler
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
  cli.py            operator commands (provision-user)
  sample_data.py    synthetic users and complaints (repository files only)
  templates/        shared layout (base.html)
  core/             shared code, not a feature
    db.py           database object, DATABASE_URL, UTC timestamps, transaction()
    clock.py        the one now()
    errors.py       typed errors
    audit/          AuditEvent model, repository and service (append-only)
  features/
    health/         GET /health
    auth/           login, logout, default-deny, users, role checks
    complaints/     the sample complaints list
alembic.ini, migrations/   schema history; every schema change is a migration
tests/              cross-cutting tests only
conftest.py         app, client and logged-in client fixtures for all tests
evidence/           automations, security, diagrams, deployment, ai
docs/               limitations register, decision log
```

Request chain: route, then service, then repository, then model or sample data. Routes only validate and render. Services hold logic, own the transaction (`core.db.transaction()`) and call only their own repository or another module's public services. Only `repository.py` files import models, the database session or `app.sample_data`; tests enforce this by scanning the source. Repositories never commit.

## Add a feature

1. Create `app/features/<name>/` with `__init__.py` (containing `register(app)`), `routes.py`, `services.py`, `repository.py`, `models.py` (if it has tables), `templates/<name>/` and `tests/`. Use the Blueprint name `<name>`; test file names must be unique across the project (prefix with the feature name).
2. Add one line to `FEATURES` in `app/__init__.py`, with its import.
3. Put any new enumerations in `app/config.py`.
4. Add a migration for any schema change: `alembic revision --autogenerate -m "message"`, then review it by hand.

Every route except login and health requires login by default, so a new route needs no decorator. A test fails if a feature folder is missing from `FEATURES`, or if a route with path parameters is added without extending the default-deny and no-GET-write tests. Full checklist: Build Plan Section 8.6.

## Where SQLite plugs in

S1 is done: users and audit events are stored in SQLite through their own `repository.py` files. Complaints are still sample data. In S2b only `app/features/complaints/repository.py` is rewritten to read from SQLite; its function names, arguments and returned field names stay the same (they already match the Core Spec Section 7 tables), so services, routes and templates do not change. PostgreSQL arrives at step M1 with no repository edits expected: the models, migrations and `database_url()` are written to run on both.
