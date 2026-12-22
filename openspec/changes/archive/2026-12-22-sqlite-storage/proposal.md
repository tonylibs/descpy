## Why

Templates, session history and app settings all need a place to keep data, and the sidecar owns app data (ADR-0001). Building that foundation once, before the first feature needs it, means that each feature only adds its own tables instead of also deciding where the file lives, how it is upgraded and what happens when it can't be opened.

## What Changes

- Turn the reserved `SqliteBase` into a working foundation: one SQLite file, opened through SQLAlchemy, with sessions that repositories use from a worker thread.
- Keep the file in a per-user app data folder, with a `DESCPY_DATA_DIR` setting to move it.
- Add Alembic migrations with an empty baseline. descpy brings the file up to date before it first uses it, one step at a time, and each step happens completely or not at all.
- Add a storage error that the API reports as `503` without database text.
- `GET /health` also checks storage and explains a problem in plain words.
- Extend the architecture test: only `infrastructure/` may import `sqlalchemy`, `alembic` or `sqlite3`.

Out of scope: feature tables, repositories, endpoints, changes to the Flutter app, backups, and encryption.

## Capabilities

### New Capabilities

- `local-storage`: Where descpy keeps its data, how that data is created and upgraded, how parallel sidecars share it, and how failures are reported.

### Modified Capabilities

- `app-health`: descpy is healthy only when its storage also works, and storage problems get their own reason and hint.

## Impact

- **Code**: `descpy-api` only: `infrastructure/core/`, a new migrations folder inside the package, `domain/errors.py`, `api/errors.py`, `api/deps.py`, the health router, `config.py` and tests.
- **API**: the shape of `GET /health` and the OpenAPI schema stay the same. A storage problem makes `healthy` false, so the current app shows its "Can't mirror devices" banner and disables the Mirror buttons, although mirroring itself doesn't need storage yet.
- **Dependencies**: `sqlalchemy` 2.1, `alembic` and `platformdirs`.
- **Depends on**: the `api-architecture` change, which must be merged and archived first. Its rule that composing the app touches no storage still holds.
- **Docker**: the file is inside the container and is lost with it. No volume is added until a feature stores something.
