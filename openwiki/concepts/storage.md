---
type: concept
title: SQLite storage and migrations
description: How the sidecar creates, upgrades and uses its single SQLite file, what repositories must respect, and how storage failures surface.
tags: [sqlite, sqlalchemy, alembic, migrations, persistence]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T07:31:24.357Z
sources:
  - id: openwiki-source-c1ae8fafcced84e15723fe97
    resource: repo://descpy-api/src/descpy_api/application/mirror/run_mirror.py
  - id: openwiki-source-20dd2b72aa252e016448b4fb
    resource: repo://descpy-api/src/descpy_api/infrastructure/core/migrator.py
  - id: openwiki-source-de56829d453f8b5305c5bb1a
    resource: repo://descpy-api/src/descpy_api/infrastructure/core/sqlite_base.py
  - id: openwiki-source-f74690f24d481db498f8176d
    resource: repo://descpy-api/src/descpy_api/infrastructure/migrations/env.py
generated: { by: "claude-code", at: "2026-12-28T07:31:24.357Z" }
---

# SQLite storage and migrations

All app data is in one file, `descpy.db`, in the user's data folder: `%LOCALAPPDATA%\descpy` on Windows, or the folder in `DESCPY_DATA_DIR`. Only the sidecar uses it. The reasons are in ADR-0007.

Today it holds three tables with one row each: `mirror_settings`, `dex_settings` and `camera_settings`, the last-used settings of each feature. The list of known apps is in memory only, on purpose.

## Lifecycle

`SqliteBase` (`infrastructure/core/sqlite_base.py`) is the only way to a session.

1. Creating the object touches no file.
2. The first `run`, or a health check, creates the folder and applies missing migrations.
3. It then performs a real write, because SQLite lets a transaction start on a read-only file.
4. Later calls skip the preparation. If the database fails, the next call prepares again, as the file may have been deleted or replaced.

`GET /health` always prepares, so opening the app also upgrades the database.

## Using a session

`await storage.run(work)` runs `work(session)` in one transaction in a worker thread.

- Return domain entities, not ORM objects: the session is closed afterwards.
- Keep the work short. Each transaction starts with `BEGIN IMMEDIATE`, so other work on the database waits for it, for up to 5 seconds.
- An exception undoes the transaction.
- Cancelling the call does not stop the thread, so the work may still be stored.

The database uses WAL mode, and no file stays open between uses, so the user can move or delete it.

## Failures

- A database that cannot be prepared or used raises `StorageError`, which the API answers with `503` and a fixed text.
- `IntegrityError` is passed on, so that a repository can turn an expected one, such as a duplicate name, into a domain error.
- Launching a feature does not fail because of storage: scrcpy is already open by then, so a failed save is only logged.
- A database from a newer version is refused and left alone.

## Migrations

Migrations are written by hand in `infrastructure/migrations/versions/` and run by `core/migrator.py`.

- Each step runs in its own transaction that locks out other writers. The current version is read inside the lock, so two sidecars that start together apply each step once.
- Foreign keys are off during migrations. SQLite changes a table by rebuilding it, and enforced keys would delete the rows that refer to it. The migrator checks the references after each step instead.
- There are no downgrades. Only `alembic revision` works from the command line.

To add one:

```sh
cd descpy-api
uv run alembic revision --rev-id 0004 -m "add templates"
```

Use the next free number, write `upgrade()` yourself, and use `op.batch_alter_table` for an existing table. **Never change a released migration.** Frozen builds include the scripts through `packaging/descpy-api.spec`.

## Adding a repository

1. Describe it as a port in `domain/<feature>/ports.py`.
2. Add a model based on `OrmBase` in `infrastructure/repositories/<feature>/models.py`. `OrmBase` names constraints predictably, which SQLite needs to change them later.
3. Add the migration.
4. Implement the port next to the model, with a `SqliteBase` in the constructor.
5. Add a provider in `api/deps.py`.

## Tests

The automatic `data_dir` fixture gives every test its own folder. Use a real database, and test a migration of an existing table with rows in it. `test_shipped_migrations_match_the_models` in `tests/test_sqlite_base.py` fails if a table has no migration.

Related: [Sidecar layers and HTTP API](../architecture/sidecar.md).
