Follow `docs/adr/0001`, `0002`, `0006` and `0007`. Write each test first and see it fail.

## 1. Dependencies and settings

- [x] 1.1 Add `sqlalchemy` 2.1, `alembic` and `platformdirs` to `pyproject.toml` and the lock file
- [x] 1.2 Add `Settings.data_dir` with the platform's app data folder as default and `DESCPY_DATA_DIR` as override, with tests
- [x] 1.3 Make every test use a temporary data folder, including tests that run the sidecar in another process

## 2. Storage foundation

- [x] 2.1 Add `StorageError` to `domain/errors.py`
- [x] 2.2 Add the migrations folder with `env.py`, the revision template and the empty `0001` baseline, and `[tool.alembic]` in `pyproject.toml`
- [x] 2.3 Apply migrations one by one, each in its own `BEGIN IMMEDIATE` transaction that reads the version first and checks references before the commit
- [x] 2.4 Implement `SqliteBase.run` and `SqliteBase.check`: worker thread, preparation on first use, WAL with retry, busy timeout, foreign keys, commit or undo, error translation

## 3. Storage tests

- [x] 3.1 First run creates the folder and an up-to-date database; a second run applies nothing and keeps the data
- [x] 3.2 An older database gets only the missing migrations and keeps rows that refer to a rebuilt table
- [x] 3.3 A failing migration is undone alone and is tried again later; a migration that breaks a reference is undone
- [x] 3.4 Unwritable folder, damaged file, locked file and newer database each give `StorageError`, and the file is unchanged
- [x] 3.5 Several processes that start together on one new file all succeed and apply each migration once
- [x] 3.6 References are enforced, failed work is undone, and the event loop stays free while storage waits for a lock
- [x] 3.7 The shipped migrations have one newest version and produce the same tables as the ORM models

## 4. API

- [x] 4.1 Build one `SqliteBase` for each data folder in `api/deps.py`
- [x] 4.2 Map `StorageError` to `503` with a fixed `detail` and log the cause, with a test that looks for leaked text
- [x] 4.3 Check storage in `GET /health`, in parallel with the tools, with tests for the texts, the order of problems and the log
- [x] 4.4 Test that starting the sidecar and opening `/docs` leave the data folder alone, and compare the OpenAPI schema with the one before the change

## 5. Boundaries and documentation

- [x] 5.1 Make the architecture test reject `sqlalchemy`, `alembic` and `sqlite3` outside `infrastructure/`, including `api/`, `config.py` and `main.py`
- [x] 5.2 Explain in `descpy-api/ARCHITECTURE.md` where a feature puts its tables, migrations and repository
- [x] 5.3 Document the data folder and `DESCPY_DATA_DIR` in `descpy-api/README.md`, and the storage rules in `AGENTS.md`

## 6. Verification

- [x] 6.1 Run the sidecar checks listed in `AGENTS.md`
- [x] 6.2 Break the code behind each new kind of test once and see the test fail
- [x] 6.3 Install the built wheel in an empty environment and check that it creates the database there
- [x] 6.4 Build the Docker image and check `/health` and `/scrcpy/version`
- [x] 6.5 Run `fastapi dev` and the Flutter app with a working and a damaged database. Done on 2026-12-19, with a phone attached: health with a new, a working and a damaged database, the file unchanged when damaged, and the app calling the sidecar. Not done: looking at the banner in the app window. Marked done by the project owner on 2026-12-22.
- [x] 6.6 Run `openspec validate sqlite-storage --type change --strict`
