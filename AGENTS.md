# AGENTS.md

This file provides guidance to AI coding agents when working with code in this repository.

## Project

descpy is a desktop GUI for scrcpy (Android screen mirroring). Per [ADR-0001](docs/adr/0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md), it is a Flutter desktop frontend, `descpy-app/` (currently a one-screen POC), talking to a local Python FastAPI sidecar, `descpy-api/`. The sidecar API must also serve non-GUI clients (scripts, AI agents).

## Commands

Sidecar Python work happens in `descpy-api/` and uses `uv` (Python 3.13):

```sh
uv sync
uv run fastapi dev src/descpy_api/main.py          # dev server on 127.0.0.1:8000
uv run pytest                                      # all tests
uv run pytest tests/test_router.py::test_missing_binary_returns_503   # single test
uv run pytest -m integration                       # needs real scrcpy and adb on PATH, else skipped
uv run pytest --cov=descpy_api --cov-report=term-missing
uv run ruff check src tests
uv run ruff format src tests
uv sync --frozen --group packaging                 # installs pyinstaller for frozen Windows builds
uv run --group packaging pyinstaller --noconfirm --clean packaging/descpy-api.spec
docker compose up --build -d                       # image bundles static scrcpy 5.0 Linux
```

Flutter work happens in `descpy-app/` (the Dart package is named `descpy_app`):

```sh
flutter run -d windows                             # start the sidecar by hand first
flutter test
flutter analyze                                    # includes riverpod_lint
dart format lib test
```

CI (`.github/workflows/ci.yml`) runs these checks on every PR and on pushes to `main`, unless they change only files that the OpenWiki workflow commits: `openwiki/`, `AGENTS.md`, `CLAUDE.md` and `.github/workflows/openwiki-update.yml` (`paths-ignore`, keep both workflows in sync). The manual `.github/workflows/release.yml` calls that same CI workflow, always with every check, before building a portable Windows release. Keep the Flutter version (`3.50.3`), `subosito/flutter-action` SHA, and `astral-sh/setup-uv` SHA in sync in both workflows. Run these checks before pushing, and keep this list and the workflows in sync:

```sh
# Repository root (CI: Ubuntu; release scripts use only the Python standard library)
python -m unittest discover -s .github/scripts

# descpy-api/ (CI: Ubuntu and Windows; Ubuntu also installs the Dockerfile's scrcpy, so integration tests run)
uv sync --frozen
uv run ruff check src tests
uv run ruff format --check src tests
uv run pytest

# descpy-app/ (CI: Windows, Flutter 3.50.3)
flutter pub get
dart format --output=none --set-exit-if-changed lib test
flutter analyze
flutter test
flutter build windows --debug
```

The release workflow additionally runs `flutter build windows --release` with the resolved version and workflow run number (which also puts the Visual C++ runtime DLLs next to the app, so that it starts on a computer without them), freezes `descpy-api` with PyInstaller `--onedir` (`uv sync --frozen --group packaging` + `uv run --group packaging pyinstaller --noconfirm --clean packaging/descpy-api.spec`), and runs `.github/scripts/package_windows_release.py` to download and SHA-256-verify the Windows `scrcpy` release pinned in `descpy-api/packaging/scrcpy-win64.json` (kept in sync with `SCRCPY_CLI_VERSION`), stage `sidecar/`, `tools/`, `LICENSE`, and `THIRD_PARTY_NOTICES/`, smoke-test the staged `sidecar/descpy-api.exe` against `tools/tools.json` and a temporary `DESCPY_DATA_DIR`, smoke-test the staged `descpy_app.exe` (its sidecar starts, and it and its adb server end when the app is closed or killed; it reads `started as process` and `ready on port` from `sidecar.log`), and package the zip and `SHA256SUMS.txt`. Run a release build and frozen smoke test locally when changing the release workflow or packaging; test the complete pipeline with `draft=true` after merging to `main`.

In Docker only the version check works: mirroring needs a display and adb access to a device.

## Architecture (descpy-api)

- **Layers** ([ADR-0006](docs/adr/0006-organize-sidecar-with-inward-layer-boundaries.md), [ARCHITECTURE.md](descpy-api/ARCHITECTURE.md)): `domain/`, `application/`, `infrastructure/` and `api/`, with imports pointing inward only (`tests/test_architecture.py`). A new action gets a port, a use case, an adapter, and a provider in `api/deps.py`. Health still calls infrastructure directly; don't copy that. `sdk/` (the Profiler, `ScrcpyOptions` and the command helpers) and `tools/` (older paths) hold only documented import paths for outside callers: the sidecar never imports them.
- **Features** ([ADR-0009](docs/adr/0009-model-mirror-and-dex-as-dedicated-features.md), [ADR-0010](docs/adr/0010-introduce-grouped-scrcpy-profiler-layer.md), "Built-in features (Mirror, Dex and Camera)" and "Grouped scrcpy Profiler" in [ARCHITECTURE.md](descpy-api/ARCHITECTURE.md)): Mirror, Dex and Camera are dedicated built-in features with typed domain models (`domain/mirror/`, `domain/dex/`, `domain/camera/`), typed Pydantic schemas (`GET/POST /mirror/*`, `GET/POST /dex/*`, `GET/POST /camera/*`), dedicated SQLite tables (`mirror_settings`, `dex_settings`, `camera_settings`), and `GET /devices/{serial}/displays`. Feature settings translate into the grouped, device-independent `Profiler` (`domain/scrcpy/profiler/`) via `to_profiler()`, and use cases compile `to_profiler().to_scrcpy_options(serial)` through the per-group `OptionsDecorator` chain before launching scrcpy. Give a `ProfilerBuilder` group its config (`.audio(AudioConfig(enabled=False))`) or a function that returns the sub-builder. A builder must never pass on a default as if it was set, because `Profiler.merge` applies what `model_fields_set` names. Do not reintroduce a generic feature/option/choice catalogue.
- **Apps** ("Apps" in [ARCHITECTURE.md](descpy-api/ARCHITECTURE.md)): `GET /devices/{serial}/apps` lists the apps of a device (up to 30 seconds), including those that the phone has put to sleep (`asleep`, found through adb because scrcpy leaves them out), and `POST /apps/run` opens one with the template `template_id`, or with the built-in `DEFAULT_TEMPLATE` (`domain/templates/entities.py`), which must not need the database. `RunApp` refuses a package that the device doesn't have, using the `KnownApps` of its last list. The package, and the `+` for a restart, are added by a decorator at launch; don't add `start_app` to `Profiler`. The window title is the app's name from `KnownApps`, never from the client.
- **Templates** ([ADR-0017](docs/adr/0017-store-templates-as-named-choices.md), "Templates" in [ARCHITECTURE.md](descpy-api/ARCHITECTURE.md)): `/templates` stores named choices for opening apps, never a `Profiler` or scrcpy options, and remembers the picked one. `TemplateSettings.to_profiler()` gives the choices their meaning, always with `flex` and `keep_active`, and never a size for the quality. Default has the `id` 0 and isn't stored.
- **Audio** ([ADR-0018](docs/adr/0018-play-phone-sound-without-a-window.md), "Audio" in [ARCHITECTURE.md](descpy-api/ARCHITECTURE.md)): `POST /audio/start`, `/audio/stop` and `/audio/button`, and `GET /devices/{serial}/audio/events`. `PhoneSound` holds the state, and reports `playing` only once the phone shows the capture, or after 10 seconds. Never log, store or put into an error what plays. Send a media button once, never again after a failure.
- **Errors**: infrastructure raises `ToolError` subclasses from `domain/errors.py` and knows nothing about HTTP. `api/errors.py` maps them globally: `ToolUnavailableError` → 503, `ToolExecutionError` → 502, `UnsupportedDeviceError` (not a `ToolError`: the device can't do it) → 409, `AppNotFoundError` and `TemplateNotFoundError` (not one either) → 404, `TemplateNameTakenError` and `AudioOffError` (the sound isn't on) → 409. A new tool error type must be added to `_STATUS_BY_ERROR`. `StorageError` → 503 with a fixed `detail`. The `detail` message must never echo raw tool output (tests assert this).
- **Binary resolution** (`infrastructure/core/resolver.py`): if `DESCPY_TOOLS_MANIFEST` points to a `tools.json` (`{"scrcpy": {"path": "..."}, "adb": {"path": "..."}}`), that manifest is authoritative. There is **no PATH fallback** when it is set, and relative paths resolve against the manifest's directory, not the CWD. Without a manifest, binaries come from `PATH`. Flutter will share the same manifest.
- **Config**: `pydantic-settings` with the `DESCPY_` env prefix. `get_settings()` is `lru_cache`d and injected via `Depends`. Tests override it through `app.dependency_overrides` (the `use_settings` fixture), not through env vars, except for the data folder.
- **Storage** ([ADR-0007](docs/adr/0007-store-app-data-in-one-sqlite-file.md), "Store data" in [ARCHITECTURE.md](descpy-api/ARCHITECTURE.md)): `SqliteBase.run(work)` is the only way to a database session. Only `infrastructure/` imports `sqlalchemy`, `alembic` or `sqlite3`. The database is created and upgraded on first use, never when the app is imported or started. Add tables with a hand-written Alembic migration in `infrastructure/migrations/versions/`, and never change a released one. Migrations run with foreign keys off, or rebuilding a table would delete the rows that refer to it. `DESCPY_DATA_DIR` moves the data folder, and the automatic `data_dir` fixture does so for every test.
- **Subprocesses**: start every process through `ProcessRunner` (`infrastructure/core/process_runner.py`): `run` for short commands, `launch` for a process that must not be waited on, `launch_watched` to also learn if it ends within some seconds (Camera, whose failures take up to 7 seconds), `launch_owned` for a process that must end with the sidecar, `stream` for long-running output. It makes blocking `subprocess` calls in `asyncio.to_thread`, and a daemon thread waits for every `Popen`, or the child stays a zombie on POSIX. **Do not use `asyncio.create_subprocess_exec`**: it raises `NotImplementedError` under the `fastapi dev` reload loop on Windows, and unit tests do not catch this ([ADR-0002](docs/adr/0002-scrcpy-version-subprocess-worker-thread.md)). Merge `SCRCPY_ENV` into the inherited environment when starting scrcpy, or on Windows it can hang instead of exiting after a failed connection ([ADR-0003](docs/adr/0003-scrcpy-exit-hang-on-windows.md)). Start scrcpy with `ADB` set to the sidecar's adb: two adb versions stop each other's server, which ends running mirrors. Start a scrcpy that connects to a device only through `ScrcpyAdapter`: its `StartQueue` waits until the last start on the device is over, or that one can delete the server file that the next one needs. `ProcessRunner` passes `CREATE_NO_WINDOW` on Windows (otherwise a console window flashes when the sidecar runs console-less) and `stdin=DEVNULL`; set a timeout when waiting. If the tool is a batch file, `ProcessRunner` refuses arguments with characters that cmd.exe reads as commands (`_UNSAFE_IN_BATCH`), also inside quotes, so keep `&&`, `|`, `>` and `"` out of `adb shell` commands. Ruff rule `PLW1510` requires an explicit `check=`.
- **Phone sound** ([ADR-0013](docs/adr/0013-play-phone-sound-with-one-hidden-scrcpy.md)): scrcpy captures the sound of the whole phone, so two scrcpy with sound give an echo. Say in the `Profiler` whether a window wants sound, and start it with `ScrcpyAdapter.launch`: it opens every such window with `--no-audio`, and `PhoneSound` plays the sound with one scrcpy without a window per device while one of them is open or Audio is on ([ADR-0018](docs/adr/0018-play-phone-sound-without-a-window.md)). Don't start a scrcpy with the phone's sound in any other way.
- **adb** ([ADR-0015](docs/adr/0015-talk-to-the-adb-server-over-its-socket.md), `infrastructure/adb/server.py`): ask adb through `AdbServer` (`ask`, `shell`, `follow`), which talks to adb's server over its socket and starts it if needed. Run the adb program through `ProcessRunner` only to start the server, for its version and for app icons. Services and shell commands are constants: a serial from a client goes only into the `serial` argument, and `host-serial:<serial>:...` is never used, because a serial could name another service there. Pass `repeat=False` for a request that changes something.
- **Event streams** ([ADR-0005](docs/adr/0005-push-sidecar-events-over-server-sent-events.md)): push changes as server-sent events with `response_class=EventSourceResponse` on a `yield` path operation, each event the full state. Start the work in a dependency with `yield` (see `open_device_feed`), so that failures get a `503`/`502` before the stream starts and the work stops when the client leaves. Wrap the loop in `end_on_shutdown(...)` from `api/shutdown.py`: uvicorn waits for open responses before shutting down, so an endless stream would block stopping and `fastapi dev` reloads. Follow adb with `AdbServer.follow` (see `infrastructure/adb/tracker.py`), and read a long-running process with `ProcessRunner.stream`: its daemon thread decodes the output, hands results to the event loop with `call_soon_threadsafe` and then waits for the process.
- **Event loop**: `entrypoint.py` picks the selector loop on Windows (`EVENT_LOOP`), as `fastapi dev` does by itself when it reloads. On the default proactor loop, the sidecar can hang when stopping after a client reset its connection, until Python is 3.14.11 or 3.15.3 or later ([python/cpython#160429](https://github.com/python/cpython/issues/160429)). `fastapi run` and `fastapi dev --no-reload` still use the proactor loop and have no option to change it.
- **Reset connections**: if requests to `127.0.0.1` fail with WinError 10054 on Windows, first compare with `::1` and with two plain sockets. AdGuard's "Filter localhost" setting causes it ("Reset connections on Windows" in [README.md](descpy-api/README.md)), and closing the server's socket in another way did not help there.
- **Client input**: never accept raw scrcpy arguments from a client. Expose only typed feature settings (`MirrorRunRequest`, `DexRunRequest`, `CameraRunRequest`, `AppRunRequest` with only a serial, a package and a template's `id`, `AudioRequest` and `MediaButtonRequest` with only a serial and one of three named buttons, and the choices in `/templates`, all with `extra="forbid"`) that build a safe grouped `Profiler` and compile explicitly (`to_profiler().to_scrcpy_options(serial)`) to validated `ScrcpyOptions`, because flags such as `--record=<path>` write files.
- **Web page protection**: every endpoint that changes something or returns private data, such as device serials, must reject web pages. `reject_web_pages` in `api/web_pages.py` checks `Origin` and `Host` for `/mirror`, `/dex`, `/camera`, `/apps`, `/templates`, `/audio`, and `/devices` (including `/devices/events`, `/devices/{serial}/displays`, `/devices/{serial}/apps` and `/devices/{serial}/audio/events`). Apply it app-wide when the sessions API is added.
- **Tests** need no device or real scrcpy. Use fake executables, not a mocked `subprocess`, so that tests cover real process behavior. The `fake_executable` fixture in `tests/conftest.py` writes a `.cmd` script on Windows or a `sh` script elsewhere, with configurable output, exit code and a hang, also per argument list. `fake_adb` builds on it and prepares `adb_server`, a fake adb server (`tests/fake_adb_server.py`) that every test gets on a port of its own, so that none reaches the real one. It listens on `::1`, because AdGuard resets connections to a Python server on `127.0.0.1`. `fake_tracker` makes the device lists that it sends. Only tests marked `integration` touch real scrcpy and adb, and only the device named in `DESCPY_TEST_SERIAL`, if any. `tests/test_real_adb_server.py` attaches a fake phone (`tests/fake_phone.py`) to a real adb server. TestClient can't read an endless stream, so `tests/test_shutdown.py` runs a real uvicorn server (`tests/serve_app.py`) for leaving and shutdown.

## Architecture (descpy-app)

- **Layers** ([ADR-0016](docs/adr/0016-layer-the-app-around-blocs-and-inject-with-riverpod.md), [ARCHITECTURE.md](descpy-app/ARCHITECTURE.md)): `core/` and each folder in `features/` have `domain/`, `application/`, `data/` and `presentation/`, with imports pointing inward (`test/architecture_test.dart`). Features never import each other. State lives in blocs and cubits. Riverpod only injects dependencies, in `di/`, `app_blocs.dart` and `main.dart`, and never holds state. Read "Add a feature" in ARCHITECTURE.md before adding one.
- The sidecar URL comes from `--dart-define=DESCPY_API_URL`, defaulting to `http://127.0.0.1:8000`. That is fixed at build time. A Windows release without it starts the sidecar itself: `AppConfig.load()` picks a free port before the app runs, and `main` overrides `appConfigProvider` with it. The port stays the same across restarts of the sidecar, so nothing has to follow a changing address.
- `lib/core/data/sidecar/` starts, watches and restarts the app's own sidecar (`OwnSidecar`). `ExternalSidecar` is always `SidecarRunning`, for when someone else starts it. Test the first with the compiled `test/support/fake_sidecar.dart`, and use `FakeSidecar` in bloc and widget tests.
- The app ends everything it started through a job object ([ADR-0012](docs/adr/0012-end-the-sidecar-with-the-app-through-a-job-object.md), `windows/runner/app_lifetime.cpp`), including children of children. A program that should outlive the app, such as a browser, must be started outside the job. Only a release build allows a single running app.
- API failures are `SidecarException` subclasses whose `message` is shown to the user. Map every failure to one in `SidecarClient` or the repository, including malformed responses, so that widgets only show a message. Widget tests replace every repository with one `FakeSidecarApi` (`pumpApp`).
- `lib/core/ui/` holds the design tokens, `AppTheme` and shared styles ([ADR-0004](docs/adr/0004-flutter-ui-mix-remix.md)). Use Remix for a control it has, Naked UI with Mix for a custom control, and Mix alone for anything not interactive. Put custom controls in `core/ui/`. Use `AppButton`, `AppIconButton` and `SelectableRow`, not `RemixButton` or `RemixIconButton`: naked_ui 2.0.0-rc.4 ignores a click held for half a second or longer, and a new control built on a naked_ui button needs `ClickOfAnyLength` and a test that holds a click for two seconds.
- In features, use tokens such as `$accent()` and `$bodyText.mix()`, never raw colors or `Theme.of`. Don't use `MixScope.withMaterial` (reads the wrong theme), or `.onDark()` and `.onLight()` (follow the system, not the app's theme).
- Every control needs a disabled, hovered, pressed and `.onFocusVisible()` style. `remix` is pinned to an exact prerelease: read its changelog before updating it.
- Readiness lives in `HealthMonitor`. Every session action is disabled unless `canMirror` is true, and asks for a health check when it fails. To decide what to show, use `isHealthy`: it stays true while the app restarts its sidecar, so that the page keeps its state. Texts in `GET /health` must not name internal tools.
- Live data comes from the sidecar's event streams: the repository returns a `Stream` that closes its connection when cancelled, and `DeviceMonitor` reconnects after a second when it ends. Keep the last value while reconnecting, and key list rows by a stable id. In tests, `FakeSidecarApi.watch` drives the stream, and `test/support/fake_event_server.dart` serves raw bytes to the HTTP client.
- In blocs, drop outdated results: loads use `restartable()` and check `emit.isDone` after an `await`, and launches compare an attempt number. An outdated failure must not ask for a health check. Blocs live as long as the page, and `app.dart` sends `…Opened` and `…Closed` events when the mode changes.
- Give each screen a widget test in a narrow window with 2x text. Prefer `Wrap` to `Row` for controls next to text of varying length.
- `lib/features/mirror/`, `lib/features/dex/` and `lib/features/camera/` own the dedicated Mirror, Dex and Camera settings, drafts, blocs and forms. Their blocs share the test cases in `test/support/settings_bloc_cases.dart`. `lib/app.dart` switches between the `AppMode`s. `POST /camera/run` answers after about 10 seconds, or up to 21 if scrcpy has just started on the device, so `runCamera` has a longer timeout than other calls.
- `lib/features/apps/` owns the Apps screen. It is a sliver, as `HealthShell` takes slivers: put a list that can get long in a `SliverGrid` or `SliverList`, so that only what is visible is built. `AppsBloc` keeps the last list of each device while the app runs. A tile counts as opening for at least `minOpeningTime`, because `202` comes before the window. Tiles ask for their launcher icon when they are built, and `AppIconCache` requests those of one frame in batches. `TemplatesBloc` holds the templates, the picked one and the open editor. The widget passes the template on to `AppsBloc`, and a failed launch keeps it for Retry.
- `lib/features/audio/` owns the Audio screen. `AudioBloc` shows only what the sidecar's stream says, also after a failed request, and keeps following a phone that is gone, so that the reason stays visible. Keep `stringify` false on what holds a track, so that it never gets into a log. Read event streams with `watchSidecarEvents` in `core/data/`.
- For a dropdown, menu, side panel or confirmation, use `AppDropdown`, `AppSelect`, `AppPopup`, `showSidePanel` and `confirm` in `core/ui/`, not `NakedMenu` or `RemixSelect`, whose items ignore a click held for half a second or longer ("Show a panel or a menu" in [ARCHITECTURE.md](descpy-app/ARCHITECTURE.md)). A radio group with pictures is `ChoiceTiles`, and a switch is `AppSwitch`.
- Flutter's radio button, and so `ChoiceGroup`, shows no hover on Android, the platform that tests use by default. Test its look with `TargetPlatformVariant.only(TargetPlatform.windows)`.

## Practices for both projects

- The Dart client and the Python models are written by hand, and no test compares them yet. Change both in the same PR. When the sessions API is added, commit FastAPI's `openapi.json` with a test that fails when it changes unexpectedly.
- Check that a new test fails without the change it covers.
- Try each user-facing feature once with a real device and once without one, and list both in the PR test plan. The automated tests never run a real mirror.

## Design constraints (ADR-0001)

- Integrate scrcpy only by launching the bundled, version-pinned `scrcpy` CLI. Do not implement the scrcpy wire protocol or add third-party scrcpy Python SDKs.
- Single-owner rule: the sidecar owns scrcpy sessions, adb operations and app data. Flutter owns only the sidecar process, UI-local OS helpers and read-only `--version` diagnostics while the sidecar is down. Flutter never spawns scrcpy or adb sessions.
- Planned sidecar hardening: bind to `127.0.0.1`, require a per-launch token, validate the `Host` header, and expose no raw `adb shell` endpoint.
- Session state should come from scrcpy exit codes (0 normal, 1 initial connection failed, 2 device disconnected), not log parsing, except for the one line in [ADR-0003](docs/adr/0003-scrcpy-exit-hang-on-windows.md). A scrcpy that has not exited is not proof of a working mirror.

## Workflow

- Spec-driven via OpenSpec (`openspec/`). Current capability specs live in `openspec/specs/`. In-flight changes go in `openspec/changes/<name>/` (proposal, design, specs delta, tasks) and are moved to `openspec/changes/archive/` when done. Use the project `openspec-*` skills in `.claude/skills/` (propose, apply, verify, archive). `.agents/skills/` mirrors them for other agents.
- Record architectural decisions as ADRs in `docs/adr/` using `template.md`, and add each one to the index table in `docs/adr/README.md`.

<!-- OPENWIKI:START -->

## OpenWiki

This repository has a generated `openwiki/` evidence index. It is optional just-in-time context, not required startup reading.

- Do not enumerate, preload, or search wikis at task start. Use retrieval when the user asks for it, when unfamiliar architecture or dependency behavior materially affects the task, or when source inspection leaves an important uncertainty. Stop once the question is grounded.
- When those conditions apply and OpenWiki retrieval tools are available, use `openwiki_search` for just-in-time context and `openwiki_read` for the relevant complete sections. If search returns `workspace_required`, ask which listed workspace to use and retry with its ID.
- Use `openwiki_list_workspaces` or `openwiki_list_wikis` when workspace membership itself needs to be discovered.
- If the retrieval tools are unavailable, read `openwiki/quickstart.md` and follow its links to the relevant pages.
- Treat source code and tests as authoritative. A brief's unknowns and review items are verification gaps, not automatic requirements.
- Prefer the narrowest quiet validation that proves the changed behavior. Preserve complete failure output.

Use the repository's documented maintenance process to refresh generated pages after source changes. Check its configuration and completed runs before relying on automatic updates. Do not hand-edit generated OpenWiki pages unless explicitly asked; prefer updating source code/docs and letting OpenWiki regenerate.

<!-- OPENWIKI:END -->

## Project Conventions

### Architecture
- Clean Architecture: Presentation → Domain ← Data
- Domain layer has zero dependencies on Flutter or external packages
- One use case per business action with a single `call()` or `execute()` method

### State Management
- BLoC for complex event-driven flows, Cubit for simple state
- Events use sealed classes, states use status enum + copyWith

### Data Layer
- Repository pattern: abstract interface in domain, implementation in data
- DTOs are nullable, mappers handle defaults
- Response conversion chain: Network → Repository → UseCase → BLoC State

<!-- For full details, reference the skill files in chat -->
