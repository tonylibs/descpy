---
type: storage concept
title: SQLite storage and migrations
description: Sidecar SQLite lifecycle, transaction and migration invariants, storage-error boundary, and persisted settings and template data.
tags: [sqlite, sqlalchemy, alembic, migrations, persistence]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T18:08:56.856Z
sources:
  - id: openwiki-source-50d8bbea8d88b1e9f333707c
    resource: repo://descpy-api/src/descpy_api/api/errors.py
  - id: openwiki-source-e869e72a1310a056d3098507
    resource: repo://descpy-api/src/descpy_api/api/routers/health.py
  - id: openwiki-source-6c527f76f24a4eb541d1a205
    resource: repo://descpy-api/src/descpy_api/config.py
  - id: openwiki-source-bfadccd60d0a628d902faa78
    resource: repo://descpy-api/src/descpy_api/domain/templates/entities.py
  - id: openwiki-source-20dd2b72aa252e016448b4fb
    resource: repo://descpy-api/src/descpy_api/infrastructure/core/migrator.py
  - id: openwiki-source-de56829d453f8b5305c5bb1a
    resource: repo://descpy-api/src/descpy_api/infrastructure/core/sqlite_base.py
  - id: openwiki-source-b691a050dde86b5cca48213a
    resource: repo://descpy-api/src/descpy_api/infrastructure/migrations/versions/0002_mirror_and_dex_settings.py
  - id: openwiki-source-f8dc5589a4abbb0481a713c9
    resource: repo://descpy-api/src/descpy_api/infrastructure/migrations/versions/0003_camera_settings.py
  - id: openwiki-source-f08292129f68d78991beb5fe
    resource: repo://descpy-api/src/descpy_api/infrastructure/migrations/versions/0004_app_templates.py
  - id: openwiki-source-08190e1f6f6f70a98e92e857
    resource: repo://descpy-api/src/descpy_api/infrastructure/repositories/templates/models.py
  - id: openwiki-source-294d5ebc0d6f57de6f2d2856
    resource: repo://descpy-api/src/descpy_api/infrastructure/repositories/templates/repository.py
generated: { by: "openwiki/0.11.0", at: "2026-12-28T18:08:56.856Z" }
---

# SQLite storage and migrations

The sidecar keeps its persistent application data in one SQLite database, `descpy.db`, under the configured data directory. `Settings.data_dir` defaults to the platform-specific user data directory for `descpy` and can be set with `DESCPY_DATA_DIR`; an empty environment value falls back to that default. `SqliteBase` is the storage boundary repositories receive: constructing it does not touch the filesystem; its first use creates the data directory, upgrades the database, and verifies that it can actually write. A separate `check()` performs that preparation without repository work.

## Lifecycle and transaction boundary

```mermaid
sequenceDiagram
    participant Caller
    participant Store as SqliteBase
    participant Migrator
    participant Database
    Caller->>Store: run work or check
    Store->>Migrator: prepare when needed
    Migrator->>Database: apply one missing migration
    Store->>Database: verify write
    Store->>Database: begin immediate transaction
    Store-->>Caller: result or storage error
```

This shows first-use preparation followed by the transaction used for a storage operation.

`run(work)` executes synchronous repository work in a worker thread and wraps it in one session transaction. Work must return domain values rather than ORM rows because the session closes when the callback returns. If callback work raises, the transaction is rolled back. Cancellation of the awaiting coroutine does not stop its worker thread, so its work can still commit.

Each connection uses `BEGIN IMMEDIATE`: writers acquire their lock before reads and writes in the transaction, preventing a read-then-write lost update. The default busy timeout is five seconds. SQLite is put in WAL mode, including a retry while switching to WAL if another process temporarily holds a lock. The engines use `NullPool`, so no database file remains open between uses and users can move or delete it.

Normal repository sessions enforce foreign keys. `IntegrityError`, `DataError`, and `ProgrammingError` deliberately remain visible to repositories; all other SQLAlchemy database errors reset the prepared flag and become `StorageError`. A subsequent call will therefore prepare again if a database was deleted or replaced.

## Preparation and storage failures

Preparation creates the data directory with mode `0700`, applies pending migrations, then issues a no-op update against `alembic_version`. That final write matters because SQLite can begin a transaction against a read-only database. Any preparation failure is exposed as `StorageError("storage could not be prepared")`, without embedding the underlying cause in the public message. A database that cannot be used during repository work becomes `StorageError("storage could not be used")`.

Callers should treat `StorageError` as the infrastructure boundary rather than expose database-specific details. The health endpoint calls `storage.check()` alongside tool checks and reports a storage problem as an unhealthy health response; an unhandled `StorageError` in the API is logged and returned as HTTP `503` with the fixed detail `storage unavailable`. In contrast, repositories may translate an expected constraint failure into a domain error, as the template repository does for a duplicate normalized name. See [Sidecar layers and HTTP API](../architecture/sidecar.md) for the HTTP boundary.

## Migrations

Migrations live in `descpy-api/src/descpy_api/infrastructure/migrations/versions/` and `core/migrator.py` applies them one at a time. For each step, it opens a transaction, reads the current Alembic revision while holding the write lock, applies exactly the next missing revision, and runs `PRAGMA foreign_key_check`. This ordering means concurrent sidecars do not apply a step twice.

Migration connections disable foreign-key enforcement because SQLite table rebuilds can otherwise delete referencing rows; reference validation after the step preserves the invariant. A failed migration is rolled back independently, leaving earlier revisions intact and allowing a corrected later revision to be retried. A database newer than the supplied migration set is refused and left unchanged.

Write a new, forward-only revision for every schema change. Use a fresh revision number and, when changing an existing SQLite table, use `op.batch_alter_table`. **Never alter a released migration**: deployed databases may already record its revision and changing it would make history inconsistent. The model/schema test imports all repository models and checks Alembic’s database schema against `OrmBase.metadata`.

## Persisted-data inventory

| Data | Storage model | Persistence rules |
| --- | --- | --- |
| Mirror, DeX, and camera settings | Feature-specific settings tables | Stored as the last-used settings for their features. |
| User app templates | `app_templates` | Each row has an autoincremented id, display name, normalized unique `name_key`, and the six template setting values: starting size, close behavior, open behavior, keyboard destination, audio, and quality. SQLite autoincrement means a deleted id is never reused. |
| Selected app template | `app_template_selection` | The sole logical selection row has `id = 1`; its nullable `template_id` references a user template and is set to `NULL` when that template is deleted. A missing row or `NULL` means Default is selected. |

`Default` is a built-in `AppTemplate` with id `0`; it is never stored. User template ids begin at `1`. Loading templates orders user rows by id and returns the selected id, defaulting to `0`. Selecting Default stores `NULL`; selecting a user template verifies that it exists. Deleting the selected user template lets the database set its nullable selection to `NULL`, returning the effective selection to Default.

Template settings are stored as enum string values plus a boolean audio value. When reading historical or otherwise invalid stored enum values, `TemplateSettings.from_stored()` falls back independently for each invalid field, preserving valid fields.

## Repository guidance

A repository receives `SqliteBase` and runs each atomic operation through `await storage.run(...)`; do not retain sessions or return ORM objects. Define the domain port first, add the ORM model and a forward-only migration, then implement the repository and composition provider. Protect semantic uniqueness in the database, not only in application code, so concurrent writers cannot both claim the same template name.

`TemplateRepository` uses `name_key` for case-insensitive name uniqueness and turns the corresponding SQLite unique-constraint failure into `TemplateNameTakenError`. Missing user-template ids produce `TemplateNotFoundError`. Its `add`, replace, delete, and selection operations each execute through the SQLite transaction boundary.

## Tests

Use a real per-test database. Storage tests cover untouched construction, first use, upgrade from an older revision, independently rolled-back migration failures, concurrent migrators, locking, WAL, foreign-key enforcement, transaction rollback, and recovery after replacement or deletion. `test_shipped_migrations_match_the_models` prevents model changes without matching migrations. Template repository tests additionally cover durable creation-order listing, permanently monotonic ids, case-insensitive uniqueness under concurrent writers, Default selection, deletion behavior, invalid stored choices, and upgrading an existing settings database.

Related: [Sidecar layers and HTTP API](../architecture/sidecar.md), [scrcpy profiler](scrcpy-profiler.md), [Testing](../operations/testing.md), and [Launching sessions](../workflows/launching-sessions.md).
