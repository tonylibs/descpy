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
- `infrastructure/scrcpy/start_queue.py` lets scrcpy start on a device only when the start
  before it is over. They share a file on the device, and the second of two quick starts can
  fail without it, after the API has answered `202`. `ScrcpyAdapter` waits for its turn
  before each listing and launch, and `api/deps.py` holds the one queue of the process.
  Tests don't wait (`start_at_once` in `conftest.py`), except for those of the queue.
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

## Built-in features (Mirror and Dex)

Mirror and Dex are dedicated, hard-coded built-in features with explicit models in each
layer ([ADR-0009](../docs/adr/0009-model-mirror-and-dex-as-dedicated-features.md),
superseding ADR-0008):

- **Domain**: `domain/mirror/entities.py` (`MirrorSettings`, `MirrorQuality`,
  `PhoneScreen`) and `domain/dex/entities.py` (`DexSettings`, `DexResolution`,
  `DexOnClose`), sharing `WindowMode` in `domain/scrcpy/entities.py`. Each settings class
  builds a grouped, device-independent `Profiler` (`to_profiler()`) rather than assembling
  raw `ScrcpyOptions` dictionaries, and falls back per field when reading outdated stored
  values (`from_stored`).
- **Storage**: dedicated single-row tables `mirror_settings` and `dex_settings`
  (`infrastructure/repositories/mirror/` and `infrastructure/repositories/dex/`, migration
  `0002`).
- **Use cases & API**: `application/mirror/`, `application/dex/`, and
  `application/devices/list_displays.py`, exposed via `api/routers/mirror.py`,
  `api/routers/dex.py`, and `GET /devices/{serial}/displays` with typed Pydantic schemas
  (`extra="forbid"`). `RunMirror` and `RunDex` compile
  `settings.to_profiler().to_scrcpy_options(serial)` before calling `ScrcpyLauncher`.
- **Tests**: `tests/test_mirror_and_dex_domain.py` tests every enum combination and
  structured `Profiler` output against `ScrcpyOptions`. Adding a new setting updates the
  domain dataclass, Pydantic schemas, ORM model + Alembic migration, and the matching
  Flutter module.

## Apps

Any app of a device can be opened in a window of its own (`GET /devices/{serial}/apps` and
`POST /apps/run` in `api/routers/apps.py`):

- **Listing**: `ScrcpyAdapter.list_apps` runs `scrcpy --list-apps`, and `parse_apps` reads
  its output app by app, not by columns: a long name moves the package to the next line. The
  limit is 30 seconds, and the Flutter client waits 35.
- **Sleeping apps**: scrcpy leaves out disabled apps, but Samsung phones disable unused ones
  and still show them. `infrastructure/adb/sleeping_apps.py` finds disabled packages with a
  launcher entry, and `list_apps` adds them with `asleep=True` and their package as name.
  Where Android can't open a disabled app, it has no launcher entry. A failure is logged, and
  the other apps are listed.
- **Known packages**: `RunApp` only starts an app that the device has. `ListApps` puts the
  packages of each list into the `KnownApps` port, and `RunApp` lists again only for a
  package that isn't there. `InMemoryKnownApps` keeps them per serial until the sidecar
  stops. `api/deps.py` holds one for the process, and tests get a fresh one from
  `conftest.py`.
- **Default template**: `DEFAULT_TEMPLATE` in `domain/templates/entities.py` is a `Profiler`
  defined in code. `app_options` adds the package with `StartAppDecorator` around
  `build_options_compiler()`, so a `Profiler` names no app, as it names no serial.
- **Package names** must match `PACKAGE_PATTERN`: `--start-app` gives a leading `+` or `?`
  a meaning of its own.

## Grouped scrcpy Profiler

`domain/scrcpy/profiler/` sits between feature settings (and future templates) and the flat
112-flag `ScrcpyOptions` model ([ADR-0010](../docs/adr/0010-introduce-grouped-scrcpy-profiler-layer.md)):

- **Six explicit groups**: `display`, `virtual_display`, `video`, `audio`, `window`, and
  `device`. All configs and `Profiler` are frozen, strict Pydantic models (`extra="forbid"`)
  with positive domain semantics, no device `serial`, and no side-effecting CLI flags
  (such as `--record` or `--push-target`). Physical `display` and `virtual_display` are
  mutually exclusive, and `virtual_display` dimensions are validated as positive paired
  signed-32-bit integers.
- **Construction & runtime edits**: `Profiler.builder()` returns a `ProfilerBuilder` owning
  one standalone sub-builder per group (`DisplayBuilder`, `VirtualDisplayBuilder`,
  `VideoBuilder`, `AudioBuilder`, `WindowBuilder`, `DeviceBuilder`). Group methods accept
  a function that changes the sub-builder and returns it, so inline lambdas and reusable
  presets (such as Mirror's `_QUALITY_PRESETS`) both work; returning anything else raises
  `TypeError`. Calls add up, so a preset must set every option it is responsible for, or
  values of an earlier preset stay. `profiler.to_builder()` copies existing
  groups for independent runtime overrides without mutating built snapshots; `.clear(group)`
  and sub-builder `.reset()` remove a single group.
- **Decorator compilation**: each group module provides a `GroupOptionsDecorator` that adds
  its group's scrcpy options to those of the compiler it wraps. The default chain
  (`DEFAULT_OPTIONS_COMPILER`, built by `build_options_compiler()`) starts from
  `BaseOptionsCompiler`, which copies the given options. The outermost decorator runs last:
  to limit or change what the groups set, wrap `build_options_compiler()` in your own
  `OptionsDecorator` and pass it as `compiler=`. Callers bind the target device serial only
  at compilation (`profiler.to_scrcpy_options(serial)`), which validates the final result
  as `ScrcpyOptions`.
- **JSON round-trips**: `profiler.to_json()` emits compact JSON omitting absent (`None`)
  fields and device serials; `Profiler.from_json(raw)` restores strict models and enums
  and compiles through the exact same decorator chain, keeping `Profiler` ready for future
  template storage without coupling it to SQLite. The full 112-option `ScrcpyOptions` model
  and command helpers remain independently available.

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

Sessions and events have empty packages in each layer and empty routers. So do templates,
except for the built-in one in `domain/templates/entities.py`.
