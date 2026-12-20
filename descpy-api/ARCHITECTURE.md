# Architecture

The sidecar has four layers ([ADR-0006](../docs/adr/0006-organize-sidecar-with-inward-layer-boundaries.md)).
Imports point inward only, and `tests/test_architecture.py` checks this.

| Layer | Holds | May import |
|---|---|---|
| `domain/` | Entities, errors and ports (`Protocol` classes) | Standard library, Pydantic |
| `application/` | Use cases: one class per action, with an `execute()` method | `domain`, standard library |
| `infrastructure/` | Adapters that implement ports with tools, files or storage | `domain`, other infrastructure, any library |
| `api/` | Routers, request and response schemas, error mapping, providers | Every layer |

`domain` and `application` may not import standard library modules that start processes or
open databases, such as `subprocess` and `sqlite3`. Infrastructure doesn't read settings:
`api/deps.py` passes it the values. Only infrastructure may import `sqlalchemy`, `alembic`
or `sqlite3`.

- `main.py` creates the app: the lifespan, the error handlers and the routers.
- `api/deps.py` builds what handlers need with ordinary constructors. It does so for each
  request, so that a test's settings override applies. There is no DI container.
- `infrastructure/core/process_runner.py` starts every process. `ProcessRunner` finds
  binaries, runs short commands, launches detached processes and follows the output of
  long-running ones. Arguments, timeouts and parsing belong in the adapter of the tool.
- Importing or composing the app starts no process and touches no storage
  (`tests/test_composition.py`).

## Add an action

`GET /scrcpy/version` is the example to follow.

1. **Port**: describe what the action needs in `domain/<feature>/ports.py`, with its
   values in `entities.py`. A failure is an error from `domain/errors.py`.
2. **Use case**: add a class to `application/<feature>/` that gets the port in its
   constructor.
3. **Adapter**: implement the port in `infrastructure/`.
4. **HTTP**: add the models to `api/schemas/`, the handler to `api/routers/` and a
   provider to `api/deps.py`. The handler gets the use case from the provider and never
   imports an adapter. Map a new error type to a status in `api/errors.py`.
5. **Tests**: run the use case with a small in-memory fake of the port, as in
   `tests/application/test_get_scrcpy_version.py`. It needs no HTTP client, settings or
   process. Test the adapter with a fake executable.

## Add a feature or an option

What the user can run, such as Mirror and Dex, is defined in `domain/features/catalogue.py`
([ADR-0008](../docs/adr/0008-define-features-in-code-as-named-choices.md)). Adding to it is
usually the whole change: the API, the remembered choices and the app follow from it.

- An `Option` has named choices, and each `Choice` sets fields of `ScrcpyOptions`. Clients
  send only ids and values, never scrcpy arguments. Two options must not set the same field.
- Behavior that the user can't change goes into the feature's `fixed`.
- Ids and values are stored and used by scripts. Don't change them, and don't use an old one
  for something else. A remembered value that no longer exists is ignored.
- When the device decides what there is to choose from, add a subclass of `Option`, as
  `ScreenOption` does for the screens. `ListChoices` asks the device.
- `tests/test_features_catalogue.py` builds every combination of choices by itself. Add the
  arguments that you expect for the new choices to it.

## Store data

All app data is in one SQLite file
([ADR-0007](../docs/adr/0007-store-app-data-in-one-sqlite-file.md)). `SqliteBase` in
`infrastructure/core/` creates it, upgrades it and runs all work on it. To store something
for a feature:

1. **Port**: describe the repository in `domain/<feature>/ports.py`, with domain entities.
2. **Tables**: add models based on `OrmBase` (`infrastructure/core/orm.py`) to
   `infrastructure/repositories/<feature>/models.py`. Give the folder an `__init__.py`.
3. **Migration**: run `uv run alembic revision --rev-id 0003 -m "add templates"` with the
   next free number, and write its `upgrade()` by hand. The file goes to
   `infrastructure/migrations/versions/`. Never change a migration that was released.
   Change an existing table with `op.batch_alter_table`. There are no downgrades.
4. **Repository**: implement the port next to the models. It gets a `SqliteBase` in its
   constructor, and does its work in `await storage.run(work)`. `work` gets a session, runs
   in one transaction in a worker thread, and returns domain entities, not ORM objects.
   Keep it short: other work on the database waits for it.
5. **Errors**: `run` raises `StorageError` when the database doesn't work, which the API
   answers with `503`. It passes on an `IntegrityError`, for example for a duplicate name:
   turn one that you expect into an error of the feature.
6. **Tests**: use a real database in the `data_dir` fixture. Test a migration that changes
   existing tables with rows in them, as in `tests/test_sqlite_base.py`.

`test_shipped_migrations_match_the_models` fails when a table has no migration, or when two
branches both added a migration after the same one.

## Exceptions

These handlers are older than the layers and call infrastructure directly: health, device
list and device events (`api/routers/{health,devices}.py`). Move each one behind a use case when its feature next changes. Don't add to this list.

`tools/` only keeps the import paths that the README documents for Python callers. The
sidecar itself doesn't use it.

## Reserved places

Templates, sessions and events have empty packages in each layer and empty routers.
