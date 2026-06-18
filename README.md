# Komunikator — business team communicator (desktop)

A Slack-like team messenger built as a **Python desktop application**. It is a
rewrite of the web full-stack project `Projekt_Komunikator_Slack_IO2/` (React +
Flask + PostgreSQL) onto the stack required by the project specification
(`Specyfikacja_projektu_slack (1).pdf`).

> **Zespół:** Konrad Stefański, Filip Tomczyk, Damian Osiński — grupa 3ID12A
> **Temat:** Komunikator biznesowy typu Slack — Inżynieria Oprogramowania 2

---

## What it does

* **Accounts & roles** — register, log in, log out. Two global roles:
  **Administrator** and **User** (passwords hashed with bcrypt).
* **Personnel management** (admin only) — list / create / edit / delete accounts,
  change roles, reset passwords. The last Administrator is protected from
  deletion/demotion.
* **Workspaces** — multi-tenant; create your own, invite members, rename, delete,
  leave. The workspace *creator* manages it; a global Administrator can manage any.
* **Channels** — public topic channels per workspace; create / rename / delete.
* **Direct messages** — private 1-to-1 conversations.
* **Messages** — send, **edit**, **delete** (soft delete). Live updates via a
  background thread.
* **Attachments** — send files (stored in the database, size-capped).
* **Presence** — per-user status (online / away / in a meeting / do not disturb /
  offline).
* **Unread badges** — per channel / DM.

## Technology (per the specification)

| Spec requirement | Used here |
|---|---|
| Język: **Python** | Python 3.11+ (tested on 3.14) |
| Wielowątkowość: **Threading** | `threading.Thread` background message poller (`app/realtime/poller.py`) |
| Baza danych: **PostgreSQL** | PostgreSQL (free cloud hosting — Neon) |
| GUI: **PySide** | **PySide6** (Qt for Python) |
| Testy: **Pytest** | pytest (`tests/`) |
| Wzorce projektowe | Singleton, Repository, Observer, Facade, Data Mapper, DI — see `DESIGN_PATTERNS.md` |
| Klient-serwer (**Flask**) | **Deliberately dropped** — see note below |

### Note on the client–server / Flask requirement

The specification lists a Flask client–server layer. For a desktop app that must
compile to a **single executable**, you approved collapsing that separation into a
direct **app ↔ database** design. PySide6 talks to PostgreSQL through a repository
layer; the "networking + multithreading" requirement is satisfied by the
background polling **thread** that keeps conversations live. This keeps the build
to one binary with no separate server process to deploy.

## Architecture

```
ui (PySide6)         presentation: windows, dialogs, widgets
   │  calls
services             use-case logic + validation (Facade over repositories)
   │  calls
repositories         data access — parameterized SQL only (Repository pattern)
   │  uses
db.Database          PostgreSQL connection pool (Singleton, thread-safe)

realtime             threading.Thread poller -> EventBus (Observer) -> Qt signals
domain               entities, enums, errors (pure, no I/O)
security             bcrypt password hashing
```

See `DESIGN_PATTERNS.md` for where each pattern lives and how it is tested.

## Getting started (development)

Requires **Python 3.11+** (developed and tested on 3.14 with PySide6 6.11) and a
PostgreSQL database — follow **[SETUP_DATABASE.md](SETUP_DATABASE.md)** to create a
free one on Neon in a couple of minutes.

```bash
cd Komunikator_Slack_Desktop
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env .env                 # then paste your Neon connection string
python main.py
```

If you skip the `.env`, the app shows a **first-run dialog** to enter and test the
connection string; it is then remembered in your per-user config.

**Default Administrator** (created automatically on first run, configurable in
`.env`):

```
e-mail:   admin@komunikator.local
password: ChangeMe123!
```

Change this password after the first login.

## Build a single executable

```bash
pip install -r requirements-dev.txt
pyinstaller komunikator.spec
# -> dist/Komunikator   (Windows: dist/Komunikator.exe)
```

or simply `./build.sh`. Ship the binary next to a `.env` file, or let users enter
the connection string in the first-run dialog.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The suite (39 tests) covers password hashing, the service layer (auth, users,
messaging, workspaces, channels), the Observer event bus and the poller. Database
access is mocked, so **no live database is needed to run the tests**.

## Project layout

```
app/
  config.py              settings (Singleton)
  main.py                entry point + flow controller
  db/        connection.py (pool Singleton), schema.sql, bootstrap.py
  domain/    enums.py, models.py, errors.py
  security/  passwords.py (bcrypt)
  repositories/          one per aggregate (parameterized SQL)
  services/              auth, user, workspace, channel, messaging, container (DI)
  realtime/  events.py (EventBus/Observer), poller.py (threading)
  ui/        auth_window, main_window, dialogs, widgets, helpers, qss, qt_relay
tests/                   pytest suite (DB mocked)
komunikator.spec         PyInstaller one-file build
SETUP_DATABASE.md        free PostgreSQL (Neon) setup
DESIGN_PATTERNS.md       design patterns reference
```
