## Context

`SqliteBase` in `infrastructure/core/` is an empty class, reserved by the `api-architecture` change. The stack was chosen before this design: SQLAlchemy 2.1 ORM with a synchronous engine on the standard `sqlite3` module, run in worker threads, and Alembic for migrations.

In-force ADRs that constrain the design: ADR-0001 (the sidecar owns app data), ADR-0002 (blocking work runs in worker threads) and ADR-0006 (dependencies point inward, so domain and application know nothing about SQLAlchemy). None of them needs to change.

The facts below marked "tested" come from a prototype with SQLAlchemy 2.1.10, Alembic 1.20.1, Python 3.13 and SQLite 3.50.4 on Windows. It is not part of the repository.

## Goals / Non-Goals

**Goals:**

- A feature adds tables and a repository without deciding anything about files, transactions, locking or errors.
- Data survives a failed upgrade, two sidecars, and going back to an older version.

**Non-Goals:**

- Tables, repositories, endpoints, a Flutter change, backups, encryption, downgrades.

## Decisions

### Location: the platform's app data folder, found with `platformdirs`

`Settings.data_dir` defaults to `platformdirs.user_data_path("descpy", appauthor=False)`, which on Windows is `%LOCALAPPDATA%\descpy`. `DESCPY_DATA_DIR` overrides it. The setting names a folder, not a file, because WAL mode adds `-wal` and `-shm` files next to the database. `platformdirs` is small, has no dependencies and already handles XDG and macOS.

*Alternative*: next to the sidecar's program files. Rejected: those may be read-only, and reinstalling would delete the data.

### Create and upgrade on first use, not when the server starts

`SqliteBase` prepares the database the first time that something uses it. A health check counts, and the app sends one at start, so in practice the upgrade runs at start.

*Alternative*: upgrade in the FastAPI lifespan. Rejected: starting the server only to read `/docs` would create files, every test that starts the app would too, and a storage problem would have to be kept somewhere until a client asks. It also would not be retried.

### One transaction per migration, with the version read inside it

Alembic's own loop reads the version once and, for SQLite, does not use transactions for schema changes. Two sidecars could then both decide to apply the same step. `SqliteBase` therefore runs its own short loop:

1. `BEGIN IMMEDIATE`, which lets only one process continue.
2. Read the current version. Stop if it is the newest.
3. Run `alembic upgrade` for the next version only, on this connection.
4. Run `PRAGMA foreign_key_check`, and fail if it finds anything.
5. Commit, and repeat.

Tested: in 10 rounds of 6 processes starting together on a new file, each of 3 steps ran exactly once. A step that created a table and then failed left no table and kept the earlier steps.

Migrations run with `foreign_keys` off, as SQLite recommends for rebuilding a table. With it on, the batch mode that Alembic needs on SQLite deletes the rows that refer to the rebuilt table. The setting can't be changed inside a transaction, so migrations get their own engine.

### Every transaction starts with `BEGIN IMMEDIATE`

Python's `sqlite3` by default does not start a transaction before schema changes. The engine turns that off (`isolation_level = None`) and sends `BEGIN IMMEDIATE` from SQLAlchemy's `begin` event. With a plain `BEGIN`, a transaction that reads first and then writes can fail at once when another process wrote in between, without waiting for the busy timeout.

*Trade-off*: transactions that only read also wait for each other. They take milliseconds in a desktop app. A read-only session can be added when a feature needs one.

### A new connection for each piece of work

The engine uses `NullPool`. Opening a local file is cheap, and no file stays open between requests, so that the user can move or delete the folder on Windows and tests can clean up. Each new connection sets WAL, a busy timeout of 5 seconds and `foreign_keys`. Switching a new file to WAL ignores the busy timeout (tested: "database is locked" at once when processes start together), so it is retried for the same 5 seconds.

### `SqliteBase.run(work)` is the only way to a session

```python
async def run[T](self, work: Callable[[Session], T]) -> T: ...
```

It moves to a worker thread, prepares the database if needed, opens a session in a transaction, calls `work`, commits and translates errors. A repository gets a `SqliteBase` in its constructor. `work` returns domain entities, not ORM objects, because the session is closed afterwards. No method that blocks is public, so a repository can't block the event loop by mistake.

`api/deps.py` builds one `SqliteBase` for each data folder and keeps it, so that the upgrade check runs once and a test's settings override still applies.

### One domain error

`StorageError` in `domain/errors.py`, mapped to `503` with the fixed `detail` "storage unavailable". It is not a `ToolError`. It covers every failure to prepare the database, and a database error while working, which is how SQLite also reports file errors. `IntegrityError`, `DataError` and `ProgrammingError` are passed on: they say something about the data or the code, and the repository has to turn an expected one into its own domain error. The cause is kept with `raise ... from` and logged.

### Health

The health check runs the tool checks and `SqliteBase.check()` in parallel. `check()` always reads the version again and then writes it back unchanged. SQLite lets a transaction start on a read-only file, so only a real write shows that the file can be written. The check therefore also notices a file that was deleted, replaced or made read-only after the first use. A tool problem is reported before a storage problem.

`healthy` becomes false, because the response has no other way to report a problem and this change doesn't touch the app. The app then blocks mirroring.

### Migrations are in the package, and written by hand

They are in `infrastructure/migrations/versions/`, named `0001_baseline.py` and so on, and are found relative to the module, not the working directory. `[tool.alembic]` in `pyproject.toml` makes `uv run alembic revision -m "..."` work. A bundled sidecar must include this folder as files.

A test compares the ORM models with a database made by the migrations, so a forgotten migration fails CI. Another fails when two branches both add a migration after the same one.

## Risks / Trade-offs

- [A storage problem blocks mirroring in the app, which doesn't need storage yet] → Accepted for now. Showing it without blocking needs a new response field and an app change.
- [A damaged database keeps descpy unhealthy until the user acts] → descpy never deletes or replaces the file, since it may hold the only copy of the data. The log names the cause.
- [An older descpy can't open a newer database] → It refuses, changes nothing, and the hint says to install the latest version.
- [A migration that is correct on an empty database loses data on a real one] → Each step is undone if it fails or breaks a reference. Feature migrations need a test with data. No backup is made.
- [WAL does not work on network drives] → The default folder is local. `DESCPY_DATA_DIR` is documented as a local folder.
- [Importing SQLAlchemy and Alembic makes starting slower] → Measure it, and import Alembic only when the database is prepared.
- [The health check can wait 5 seconds for a lock] → It runs in parallel with the tool checks, and stays below the app's timeout of 10 seconds.

## Migration Plan

There is no existing data. Merge after the `api-architecture` change. To go back, revert the change and delete the data folder.

## Open Questions

None. The project owner accepted ADR-0007 on 2026-12-19.
