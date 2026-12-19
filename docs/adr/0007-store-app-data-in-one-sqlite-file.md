# ADR-0007: Store app data in one SQLite file that upgrades itself on first use

**Date**: 2026-12-19
**Status**: accepted
**Deciders**: TonyVu

## Context

The sidecar owns app data ([ADR-0001](0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md)), and templates, session history and settings will need to keep some. Users install and update descpy without running database commands, may run two sidecars at once, and may go back to an older version. SQLAlchemy with Alembic was already chosen as the stack. What remains is where the data lives, when its schema is upgraded and what happens when that fails.

## Decision

Keep all app data in one SQLite file, `descpy.db`, in the operating system's per-user app data folder, or in `DESCPY_DATA_DIR`. The sidecar creates the file and applies missing Alembic migrations before it first uses storage in each run, including for a health check, but not when it is imported or started. Each migration runs in its own exclusive transaction that reads the schema version first, so it is applied completely or not at all, and only once when several sidecars start together.

When storage doesn't work, `GET /health` reports descpy as unhealthy. descpy never deletes, replaces or downgrades the file, and refuses a file from a newer version.

## Alternatives Considered

### Alternative 1: Upgrade when the server starts
- **Pros**: a fixed moment; the first request doesn't wait
- **Cons**: starting the sidecar only to read its documentation creates files; a failure must be remembered or stops the server
- **Why not**: the app checks health at start anyway, so users get the same result, and a failed upgrade is tried again at the next use

### Alternative 2: Let Alembic run all migrations in one go
- **Pros**: no code of our own
- **Cons**: on SQLite, Alembic doesn't use transactions for schema changes by default, and it reads the version before it has a lock
- **Why not**: a failed step could leave half a change, and two sidecars could apply the same step

### Alternative 3: One file for each feature, or JSON files
- **Pros**: a damaged file affects one feature
- **Cons**: no references between features, and each feature needs its own upgrade and locking code
- **Why not**: sessions will refer to templates and devices

## Consequences

### Positive
- A feature only adds ORM models, a migration and a repository
- Users never run an upgrade, and a failed one doesn't damage their data

### Negative
- A storage problem also blocks mirroring in the app, although mirroring doesn't need storage yet
- Migrations are written by hand, and table changes use Alembic's batch mode
- Going back to an older version needs the newer one to be installed again, or the data to be deleted

### Risks
- A migration can be valid and still lose data. Feature migrations need a test with existing rows, because descpy makes no backup.
- The file can't be on a network drive, because of SQLite's WAL mode. `DESCPY_DATA_DIR` is documented as a local folder.
