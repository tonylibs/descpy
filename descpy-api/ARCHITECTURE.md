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
  binaries, runs short commands, launches detached processes, optionally watching them for
  an early exit, launches processes that must not outlive the sidecar, and follows the output of long-running ones. Arguments, timeouts and
  parsing belong in the adapter of the tool.
- `infrastructure/adb/server.py` talks to adb's server over its local socket
  ([ADR-0015](../docs/adr/0015-talk-to-the-adb-server-over-its-socket.md)). `AdbServer` asks
  a host service (`ask`), runs a shell command on a phone (`shell`), or follows a service that
  keeps sending (`follow`). Use it for every question to adb, and `ProcessRunner` only for what
  needs the adb program: starting the server, its version, and the app icons, whose output has
  to be limited. It uses the port in `ANDROID_ADB_SERVER_PORT` or 5037, like the program, and
  starts a missing server itself. `api/deps.py` holds one `AdbServer` per manifest, so that
  requests at the same time start the server once.
  - Services and shell commands are constants. Never put text from a client into them: a serial
    goes only into the `serial` argument, which can't name another service.
  - A lost connection is tried again once. Pass `repeat=False` for what changes something.
  - Errors have fixed texts, because the server's own can contain a serial. Those are logged.
  - It uses plain sockets through the event loop, not asyncio's streams: closing a stream can
    fail on Windows with the proactor loop, which leaves its socket open.
- `infrastructure/scrcpy/start_queue.py` lets scrcpy start on a device only when the start
  before it is over. They share a file on the device, and the second of two quick starts can
  fail without it, after the API has answered `202`. `ScrcpyAdapter` waits for its turn
  before each listing and launch, and `api/deps.py` holds the one queue of the process.
  Tests don't wait (`start_at_once` in `conftest.py`), except for those of the queue.
- `infrastructure/scrcpy/phone_sound.py` plays the sound of each phone once
  ([ADR-0013](../docs/adr/0013-play-phone-sound-with-one-hidden-scrcpy.md)). If the options
  of a launch ask for the phone's sound, `ScrcpyAdapter` opens the window without it, and
  `PhoneSound` starts one scrcpy without a window for all windows of that device. It counts
  the windows, whose end `ProcessRunner` reports from another thread, and `api/deps.py` holds
  the one object of the process. `api/lifespan.py` stops the sound with the sidecar. On
  Windows, `infrastructure/core/ending_with_sidecar.py` also covers a crash. In tests, leave
  the player out with `without_sound` from `tests/sound_processes.py`: it can start at any
  time after a window. Audio uses the same player without a window (see "Audio").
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

## Built-in features (Mirror, Dex and Camera)

Mirror, Dex and Camera are dedicated, hard-coded built-in features with explicit models in each
layer ([ADR-0009](../docs/adr/0009-model-mirror-and-dex-as-dedicated-features.md),
superseding ADR-0008):

- **Domain**: `domain/mirror/entities.py` (`MirrorSettings`, `MirrorQuality`,
  `PhoneScreen`) and `domain/dex/entities.py` (`DexSettings`, `DexResolution`,
  `DexOnClose`), sharing `WindowMode` in `domain/scrcpy/entities.py`, and
  `domain/camera/entities.py` (`CameraSettings`, `CameraFacing`, `CameraQuality`,
  `CameraRotation`). Each settings class
  builds a grouped, device-independent `Profiler` (`to_profiler()`) rather than assembling
  raw `ScrcpyOptions` dictionaries, and falls back per field when reading outdated stored
  values (`from_stored`).
- **Storage**: dedicated single-row tables `mirror_settings`, `dex_settings` (migration
  `0002`) and `camera_settings` (migration `0003`), each with a repository in
  `infrastructure/repositories/<feature>/`.
- **Use cases & API**: `application/mirror/`, `application/dex/`, `application/camera/`, and
  `application/devices/list_displays.py`, exposed via `api/routers/mirror.py`,
  `api/routers/dex.py`, `api/routers/camera.py`, and `GET /devices/{serial}/displays` with typed Pydantic schemas
  (`extra="forbid"`). `RunMirror` and `RunDex` compile
  `settings.to_profiler().to_scrcpy_options(serial)` before calling `ScrcpyLauncher`.
- **Camera's launch**: `RunCamera` first reads the Android version from the device, and
  refuses one below API level 31 with `UnsupportedDeviceError` (`409`). It then uses
  `ScrcpyLauncher.launch_watched`, which reports scrcpy ending with an error within 10
  seconds. The daemon thread that waits for the process hands its exit code to the event
  loop, so no worker thread is blocked, and scrcpy keeps running afterwards. The use case
  replaces technical errors by sentences for the user, and logs the originals.
- **Tests**: `tests/test_mirror_and_dex_domain.py` and `tests/test_camera_domain.py` test
  every enum combination and structured `Profiler` output against `ScrcpyOptions`. Adding a new setting updates the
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
- **Known packages**: `RunApp` only starts an app that the device has. `ListApps` puts each
  list into the `KnownApps` port, and `RunApp` lists again only for a package that isn't
  there. `InMemoryKnownApps` keeps the apps per serial until the sidecar stops.
  `api/deps.py` holds one for the process, and tests get a fresh one from `conftest.py`.
- **Template**: `RunApp` gets the settings of the given template, or `DEFAULT_TEMPLATE` without
  the database, so that apps still open when that is broken. `app_options` adds the package
  with `StartAppDecorator` around `build_options_compiler()`, so a `Profiler` names no app, as
  it names no serial. The decorator also adds the `+` that restarts the app, because scrcpy
  takes it together with the package.
- **Window title**: `app_options` sets the title to the app's name from `KnownApps`, never
  from the request. A sleeping app has its package as name, so its window shows that. The name
  comes from the phone and can hold anything: it stays inside the one `--window-title=`
  argument, and `app_options` drops NUL and what is over 200 characters, so that no name can
  keep its app from opening. If scrcpy is a batch file (a wrapper on `PATH`; releases have
  `scrcpy.exe`), Windows runs it with cmd.exe, so `build_launch_args` in the adapter also
  replaces the characters that cmd.exe would read as commands. `ProcessRunner` refuses every
  other argument with such a character for a batch file, such as a serial from a client, because
  a changed serial could name another device.
- **Package names** must match `PACKAGE_PATTERN`: `--start-app` gives a leading `+` or `?`
  a meaning of its own.

## Templates

A template is a named set of choices for opening apps (`/templates` in
`api/routers/templates.py`). It is stored as these choices, not as a `Profiler` or scrcpy
options, so that what a choice means can change later
([ADR-0017](../docs/adr/0017-store-templates-as-named-choices.md)):

- **Settings**: `TemplateSettings` in `domain/templates/entities.py` has one enum per choice,
  and `to_profiler()` gives them their meaning. Every template sets `flex`, so that the display
  follows the window, and `keep_active`. `flex` also sets `--render-fit=letterbox`, or a window
  that starts smaller than its display would show only a part of the app. No quality sets a
  size, because that would shrink the display and change the app's layout. System decorations
  are off, or the phone would show its taskbar in every window.
- **Default** has the `id` 0, is defined in code and is never stored.
- **Names**: `domain/templates/names.py` cleans a name and derives the key by which names
  count as the same. The key is `UNIQUE` in the database, so two requests at once can't store
  a name twice. The repository turns that `IntegrityError` into `TemplateNameTakenError`
  (`409`).
- **Storage**: `app_templates` and the single-row table for the picked template (migration
  `0004`), with a repository in `infrastructure/repositories/templates/`. An `id` is never
  used again, and deleting the picked template picks Default. `from_stored` replaces a value
  that this version doesn't know by Default's.
- **A new setting** needs the domain class, the schemas, the ORM model with a migration, and
  the template in the Flutter app.

## Audio

Audio plays the sound of a phone without a window
([ADR-0018](../docs/adr/0018-play-phone-sound-without-a-window.md)). It has no settings, so
nothing is stored.

- **One owner**: `PhoneSound` holds for each phone whether Audio is on, next to the number of
  its windows. The player runs while one of them wants it. A client never starts a second one.
- **State**: `off`, `connecting`, `playing`, or `ended` with a reason. `playing` needs proof,
  because scrcpy keeps running for a moment when a phone refuses its sound:
  `infrastructure/adb/recordings.py` looks for the recorder of scrcpy in `dumpsys audio`. If
  the phone doesn't show it, a scrcpy that has run for 10 seconds counts as proof. The player
  gets `--require-audio`, or it would go on in silence.
- **Reasons** come from the exit code: `2` is a disconnect. Audio never restarts by itself.
- **Media buttons**: `infrastructure/adb/media_session.py` maps the three buttons to constant
  commands. They are sent with `repeat=False`, because a repeated press skips two tracks.
- **What plays** comes from `dumpsys media_session`, which is made for people and can change:
  a format that isn't known is a `ToolExecutionError`, and `FollowAudio` then reports nothing.
  It asks once a second, only while the sound plays and a client follows the phone.
- **Privacy**: never log or store a track, and never put it into an error. `NowPlaying`
  leaves it out of its `repr`.
- **Tests**: `tests/test_audio_sound.py` (the shared player), `tests/test_audio_adb.py` (the
  output of phones), `tests/application/test_audio_use_cases.py`, `tests/test_audio_api.py`,
  and the event stream in `tests/test_shutdown.py`.

## Grouped scrcpy Profiler

`domain/scrcpy/profiler/` sits between feature settings (and templates) and the flat
112-flag `ScrcpyOptions` model ([ADR-0010](../docs/adr/0010-introduce-grouped-scrcpy-profiler-layer.md)):

- **Seven explicit groups**: `display`, `virtual_display`, `camera`, `video`, `audio`,
  `window`, and `device`. All configs and `Profiler` are frozen, strict Pydantic models (`extra="forbid"`)
  with positive domain semantics, no device `serial`, and no side-effecting CLI flags
  (such as `--record` or `--push-target`). At most one of `display`,
  `virtual_display` and `camera` can be set, because scrcpy shows one of them, and `virtual_display` dimensions are validated as positive paired
  signed-32-bit integers.
- **Construction & runtime edits**: `Profiler.builder()` returns a `ProfilerBuilder` owning
  one standalone sub-builder per group (`DisplayBuilder`, `VirtualDisplayBuilder`,
  `CameraBuilder`, `VideoBuilder`, `AudioBuilder`, `WindowBuilder`, `DeviceBuilder`). Group methods accept
  either the group's config, such as `.audio(AudioConfig(enabled=False))`, which replaces
  what the group had, or a function that changes the sub-builder and returns it, so inline
  lambdas and reusable presets (such as Mirror's `_QUALITY_PRESETS`) both work; anything else
  raises `TypeError`. Calls with functions add up, so a preset must set every option it is
  responsible for, or values of an earlier preset stay. `.apply(*presets)` runs presets that
  change several groups (`Preset`). `profiler.to_builder()` copies existing
  groups for independent runtime overrides without mutating built snapshots; `.clear(group)`
  and sub-builder `.reset()` remove a single group.
- **Capture sources**: `Profiler.for_display()`, `.for_virtual_display()` and `.for_camera()`
  return a builder that already has its source. Setting a second one fails at `build()`, so
  call `.clear_source()` first to switch. `for_display()` names display 0, so it also replaces
  another `id` in a merge. The other two leave out what they aren't given.
- **Merging**: `base.merge(override)` returns a new `Profiler` with the fields that
  `override` sets. It goes by Pydantic's `model_fields_set`, so a default that nobody gave
  changes nothing, and an explicit `None` clears a field. Another capture source replaces the
  one of `base`. Builders therefore never pass on a default as if it was set. `to_json()`
  writes defaults out, so a profile loaded from its output overrides every field but the
  empty ones.
- **Decorator compilation**: each group module provides a `GroupOptionsDecorator` that adds
  its group's scrcpy options to those of the compiler it wraps. The default chain
  (`DEFAULT_OPTIONS_COMPILER`, built by `build_options_compiler()`) starts from
  `BaseOptionsCompiler`, which copies the given options. The outermost decorator runs last:
  to limit or change what the groups set, wrap `build_options_compiler()` in your own
  `OptionsDecorator` and pass it as `compiler=`. `OptionsPipeline` does the same without a
  class: `.default()` or `.empty()`, then `.use(...)` for a decorator class or a function that
  wraps the compiler, and `.hook(...)` for a function that changes the options in place. Each
  returns a new pipeline, and the step added last runs last. Callers bind the target device serial only
  at compilation (`profiler.to_scrcpy_options(serial)`), which validates the final result
  as `ScrcpyOptions`.
- **JSON round-trips**: `profiler.to_json()` emits compact JSON omitting absent (`None`)
  fields and device serials; `Profiler.from_json(raw)` restores strict models and enums
  and compiles through the exact same decorator chain. Templates don't use it: they are stored
  as choices ([ADR-0017](../docs/adr/0017-store-templates-as-named-choices.md)). The full 112-option `ScrcpyOptions` model
  and command helpers remain independently available.

## Store data

All app data is in one SQLite file
([ADR-0007](../docs/adr/0007-store-app-data-in-one-sqlite-file.md)). `SqliteBase` in
`infrastructure/core/` creates it, upgrades it and runs all work on it. To store something
for a feature:

1. **Port**: describe the repository in `domain/<feature>/ports.py`, with domain entities.
2. **Tables**: add models based on `OrmBase` (`infrastructure/core/orm.py`) to
   `infrastructure/repositories/<feature>/models.py`. Give the folder an `__init__.py`.
3. **Migration**: run `uv run alembic revision --rev-id 0005 -m "add sessions"` with the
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

Health (`api/routers/health.py`) is older than the layers and calls infrastructure directly.
Move it behind a use case when it next changes. Don't add to this list.

`sdk/` and `tools/` are import paths that the README documents for Python callers. `sdk/`
gives them the Profiler, `ScrcpyOptions` and the command helpers in one place, and `tools/`
keeps the older paths of the last two. Both only pass on names from `domain/` and
`infrastructure/scrcpy/command.py`, and importing them starts nothing. The sidecar itself
doesn't use them, and `tests/test_architecture.py` checks this.

## Reserved places

Sessions and events have empty packages in each layer and empty routers.
