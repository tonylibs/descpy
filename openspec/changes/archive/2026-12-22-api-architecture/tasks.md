All work is in `descpy-api/` unless a path says otherwise. Honor ADR-0001 (CLI-only scrcpy integration, sidecar ownership), ADR-0002 (blocking subprocess in worker threads, no asyncio subprocess), ADR-0003 (`SCRCPY_ENV` overlay), ADR-0005 (SSE lifecycle and shutdown) and ADR-0006 (layer rule and bounded migration scope) in `docs/adr/`.

Sections 1–7 retain the original migration and its recorded progress. Sections 8–12 add the 2026-12-21 grouped Profiler extension based on ADR-0010 and `design.md` decisions 6–9. Implement against the current dedicated Mirror/Dex features (ADR-0009) and lazy SQLite storage (ADR-0007); do not restore the POC mirror route or inert storage marker referenced by historical tasks. The owner explicitly accepted ADR-0010 on 2026-12-21, completing the ADR review checkpoint. No extension task below has been implemented by this proposal update.

## 1. Baseline and failing checks

- [x] 1.1 Run `uv run pytest` and record the pass/skip counts as the regression baseline.
- [x] 1.2 Dump `app.openapi()` to a temporary JSON file outside the repository (scratch directory) as the normalized OpenAPI baseline, including paths, operation IDs, component schema names, validation constraints and documented error responses.
- [x] 1.3 Add `tests/test_architecture.py`: an AST-based check (standard library only) over `src/descpy_api/` that collects absolute and relative imports and fails, naming the module and import, when `domain/` imports `fastapi`, `pydantic_settings`, `subprocess`, `sqlite3`, `descpy_api.config` or any of `application`/`infrastructure`/`api`; when `application/` imports anything outside `domain` and the standard library; or when `infrastructure/` imports `application` or `api`. Also check `__init__.py` files and forbid canonical modules from importing the `descpy_api.tools.scrcpy_options` / `scrcpy_command` shims.
- [x] 1.4 Add checker self-tests with deliberately invalid in-memory/tmp fixtures (a domain module importing `fastapi`, an application module importing infrastructure via a relative import) and confirm each is reported.
- [x] 1.5 Add `tests/application/test_get_scrcpy_version.py`: an in-memory fake provider returning version `5.0` and a fixed absolute path (call counted), and a second fake raising `ToolUnavailableError`, propagated unchanged. No TestClient, settings, executable or subprocess patching. Confirm both new test files fail before the layout exists.

## 2. Domain and application

- [x] 2.1 Create `domain/` with `errors.py` holding `ToolError`, `ToolUnavailableError` and `ToolExecutionError` (same names, docstrings and messages as `tools/errors.py`).
- [x] 2.2 Create `domain/scrcpy/entities.py` (frozen `ScrcpyVersion(version, path)`), `domain/scrcpy/ports.py` (`ScrcpyVersionProvider` Protocol with `async get_version() -> ScrcpyVersion`) and move `ScrcpyOptions` and its validation into `domain/scrcpy/options.py`.
- [x] 2.3 Move `Device` and `DeviceState` into `domain/devices/entities.py`; keep `AttachedDevice`, frame parsing and the adb state mapping in infrastructure.
- [x] 2.4 Create `application/scrcpy/get_version.py` with `GetScrcpyVersion(provider).execute()`, delegating to the provider without resolving binaries or re-wrapping errors.
- [x] 2.5 Add docstring-only reserved packages `domain/{templates,sessions,events}/` and `application/{templates,sessions,devices,events}/`, with no invented models, ports or methods.
- [x] 2.6 Run the tests from 1.3–1.5; the use-case tests and the domain/application boundary checks pass.

## 3. Infrastructure core and adapters

- [x] 3.1 Move manifest/PATH resolution to `infrastructure/core/resolver.py` unchanged (manifest authoritative, relative to its directory, no PATH fallback).
- [x] 3.2 Create `infrastructure/core/process_runner.py` with `ProcessRunner`: binary resolution through the resolver, short runs (the current `run_tool` contract: `check=False`, `stdin=DEVNULL`, separate stdout/stderr, `NO_WINDOW_FLAGS`, timeout with kill-and-wait, UTF-8 replacement decoding, sanitized `ToolUnavailableError`/`ToolExecutionError`), async wrappers via `asyncio.to_thread`, detached launches (`Popen` to `DEVNULL` plus daemon reaper) taking an environment overlay from the caller, and the tracker's streamed-bytes process setup, reader-thread handoff with `call_soon_threadsafe` and bounded terminate/wait cleanup. No scrcpy- or adb-specific constants.
- [x] 3.3 Create `infrastructure/scrcpy/adapter.py`: a `ScrcpyVersionProvider` implementation using `ProcessRunner` with the 5-second version timeout and `parse_version`, plus the launch helper supplying `SCRCPY_ENV` and the resolved sidecar `ADB`. Move command building and preview formatting to `infrastructure/scrcpy/command.py`.
- [x] 3.4 Move adb version/listing/naming to `infrastructure/adb/adapter.py` and the track-devices decoder, `DeviceTracker` and `DeviceFeed` to `infrastructure/adb/tracker.py`, built on `ProcessRunner`. Keep framing, state mapping, naming, settling, duplicate suppression, first-result validation and post-start exit interpretation in the adb adapter.
- [x] 3.5 Create inert `infrastructure/core/sqlite_base.py` (`SqliteBase`: no driver import, no path, no connection or table creation) and docstring-only `infrastructure/repositories/` and `infrastructure/events/`.
- [x] 3.6 Move `test_resolver.py`, `test_process.py`, `test_scrcpy.py`, `test_adb.py`, `test_adb_tracker.py` and `test_scrcpy_command.py` to the canonical modules and patch targets, keeping every behavioral assertion (timeout kill-and-wait, stderr separation, Windows flags, inherited environment with the SDL workaround and `ADB`, reaper thread, tracker shutdown). Add one test that `SqliteBase` import and construction touch no file system.

## 4. API layer and composition root

- [x] 4.1 Move `routers/errors.py` to `api/errors.py` (`ToolErrorResponse`, `_STATUS_BY_ERROR` keyed by the domain errors), `routers/web_pages.py` to `api/web_pages.py`, and `shutdown.py` to `api/shutdown.py`.
- [x] 4.2 Move response/request models to `api/schemas/{scrcpy,health,devices,poc}.py`, keeping class names, fields and constraints (`ScrcpyVersionResponse`, `HealthResponse`, `DeviceResponse`, `DevicesResponse`, `MirrorRequest`).
- [x] 4.3 Create `api/deps.py`: per-request providers that take `Annotated[Settings, Depends(get_settings)]`, build `ProcessRunner`, the scrcpy adapter and `GetScrcpyVersion` with plain constructors (no module-level singletons, no DI container), plus an unused `SqliteBase` provider location.
- [x] 4.4 Move the version router to `api/routers/scrcpy.py`, calling `GetScrcpyVersion` from its provider; keep the function name `scrcpy_version`, path, response model and 502/503 documentation; import no concrete adapter.
- [x] 4.5 Move health, devices (including `/devices/events` and `open_device_feed`) and POC to `api/routers/` as compatibility paths: change only imports, schema references and runner wiring. Keep health's parallel checks and messages, `reject_web_pages` placement, the SSE stream with `end_on_shutdown`, and the POC launch-only contract (DESCPY-2).
- [x] 4.6 Add empty `APIRouter` instances in `api/routers/{templates,sessions,events}.py`, with no prefix collision with `/devices/events`.
- [x] 4.7 Rewrite `main.py` as the composition root: `FastAPI(lifespan=end_streams_on_shutdown)`, the error handlers, and the existing and empty routers. Keep `descpy_api.main:app` and `config.py` at their paths.
- [x] 4.8 Update `test_router.py`, `test_health.py` (including the `get_scrcpy_version` timeout patch target), `test_devices.py`, `test_poc.py`, `test_shutdown.py`, `serve_app.py`, `conftest.py` and `scrcpy_inventory.py` imports.
- [x] 4.9 Add a test that two `use_settings` overrides in one session each reach the version provider (no cached manifest), and a test that composing the app runs no process and touches no storage.

## 5. Compatibility shims and cleanup

- [x] 5.1 Replace `tools/scrcpy_options.py` and `tools/scrcpy_command.py` with thin re-exports of the canonical modules; keep a test that the README example imports, validates and formats as before without starting a process or resolving a binary.
- [x] 5.2 Delete the other `routers/` and `tools/` modules; grep `src/` and `tests/` for leftover imports of removed modules.
- [x] 5.3 Compare `app.openapi()` with the baseline from 1.2; they must be identical. Confirm a request to `/templates` or `/sessions` still returns the same 404 as before.
- [x] 5.4 Temporarily break each new check (add a forbidden import to `domain/`, make `GetScrcpyVersion` return a constant) and confirm the corresponding test fails, then revert.

## 6. Documentation

- [x] 6.1 Write `descpy-api/ARCHITECTURE.md`: the four layers, the dependency rule, `main.py` and `deps.py` roles, where a new action's port, use case, adapter, schema, router, wiring and fake-based test go, the named compatibility paths (health, devices, device events, POC mirror), the `SqliteBase` reservation, and ADR-0006.
- [x] 6.2 Update `AGENTS.md` "Architecture (descpy-api)" paths (`routers/` → `api/routers/`, `tools/` → `infrastructure/`, `tools/errors.py` → `domain/errors.py`, `_STATUS_BY_ERROR` in `api/errors.py`, `run_tool`/`_launch_scrcpy`/`tools/adb_tracker.py` → `ProcessRunner` and adapters, `shutdown.py` → `api/shutdown.py`, `routers/web_pages.py` → `api/web_pages.py`) and the single-test example path; keep the CI command list in sync with `.github/workflows/ci.yml`.
- [x] 6.3 Update `descpy-api/README.md` where it names moved modules; keep the documented `descpy_api.tools.*` imports working.

## 7. Verification

- [x] 7.1 From `descpy-api/`: `uv sync --frozen`, `uv run ruff check src tests`, `uv run ruff format --check src tests`, `uv run pytest`; pass count is the baseline plus the new tests, with no new skips.
- [x] 7.2 Run `uv run pytest -m integration` with real scrcpy and adb on PATH, or record that they are unavailable.
- [x] 7.3 `docker compose up --build -d`, request `/scrcpy/version` and confirm `200`, version `5.0` and the absolute bundled path; then `docker compose down`.
- [ ] 7.4 Start the sidecar with `uv run fastapi dev src/descpy_api/main.py` on Windows and run the Flutter app once with a device attached (health, device list, live updates, Mirror) and once without one; record both results for the PR test plan. Done on 2026-12-19: health, the device list and the event stream from the app, and Mirror through the API, with a phone attached; health and an empty list from the app without one. Not done: clicking Mirror in the app and unplugging the phone, because the phone was in use.
- [x] 7.5 Run `openspec validate api-architecture --type change --strict` and fix any findings.

## 8. Profiler baseline and failing contract checks

- [x] 8.1 Record the current `uv run pytest` baseline and capture a temporary normalized `app.openapi()` snapshot outside the repository for the current dedicated Mirror/Dex endpoints; preserve their schemas, operation IDs, errors, and validation constraints.
- [x] 8.2 Add focused tests in `tests/test_scrcpy_profiler.py` for six optional immutable groups, strict and extra-field validation, serial-free configuration, physical/virtual exclusivity, paired dimensions, positive dimensions/DPI, and NUL-free titles. Confirm they fail before the new package exists.
- [x] 8.3 Add tests for callable presets, atomic multi-field setters, default-versus-absent virtual displays, `to_builder()` snapshot independence, group `clear`/`reset`, and physical-to-virtual switching; demonstrate failure when the protected behavior is absent.
- [x] 8.4 Add tests for per-group decorator isolation with `BaseOptionsCompiler`, default-chain compilation, preserved input mappings, repeated calls with different serials, trusted custom compiler injection, and JSON round-trips including strict `WindowMode` reconstruction and disabled-group tuning values. Retain literal expected options/arguments as independent oracles.

## 9. Grouped domain data, builders, and compilers

- [x] 9.1 Add `domain/scrcpy/profiler/_base.py` with a reusable positive signed-32-bit type, validated immutable-update `_GroupBuilder` snapshots, `reset()`/`build()`, `OptionsCompiler`, terminal `BaseOptionsCompiler`, and copy-before-delegate `OptionsDecorator`. Reuse existing low-level value constraints; introduce no outward dependency or process/storage side effect.
- [x] 9.2 Add `display.py` with physical and virtual display configs, standalone builders, and decorators. Cover explicit physical display `0`, default/size-only/DPI-only/size+DPI virtual formatting, atomic `.resolution(...)`, `.default()`, positive destroy-content/system-decorations policies, and IME policy. Verify literal argument forms and invalid dimensions.
- [x] 9.3 Add `video.py` with enabled/tuning config, typed fluent builder, and decorator for size, bitrate, FPS, codec, and buffer. Verify disabled video contributes only `no_video`, retains tuning data, and can be re-enabled through an independent builder.
- [x] 9.4 Add `audio.py` with enabled/source/codec/bitrate/buffer/output-buffer/duplicate/required config, typed builder, and decorator. Verify disabled audio contributes only `no_audio`, positive switches map once, and supported zero values survive.
- [x] 9.5 Add `window.py` using shared `WindowMode`, title validation, size/position operations, borderless, and disable-screensaver settings. Verify normal/always-on-top/fullscreen mappings, title preservation, and supported zero and bounded geometry values.
- [x] 9.6 Add `device.py` with stay-awake, turn-screen-off, power-off-on-close, show-touches, and screen-off-timeout settings, builder, and decorator. Verify each explicit mapping and the existing timeout bound.
- [x] 9.7 Add `profiler.py` with frozen strict `Profiler`, exclusivity validation, parent `ProfilerBuilder` with callable group inputs, `clear`, `build`, `to_builder`, compilation convenience methods, compact JSON serialization/validation, and deterministic stateless default-chain assembly. Export the model, builders, configs, compiler protocol/base/decorators, and compiler factory through `__init__.py`; verify clean imports and the existing architecture check.

## 10. Dedicated feature integration

- [x] 10.1 Replace Mirror's direct mapping with `to_profiler()` and callable `_QUALITY_PRESETS` configuring `VideoBuilder`. Preserve physical display id, best/balanced/low limits, audio, always-on stay-awake, phone-screen behavior, and window mode. Remove its direct `ScrcpyOptions` import and raw CLI-key dictionary.
- [x] 10.2 Replace Dex's direct mapping with `to_profiler()` using numeric resolution/DPI presets, virtual-display policy, IME fallback, audio, and window groups. Preserve HD/FHD/QHD values, MOVE/CLOSE behavior, and enabled desktop decorations; remove its direct `ScrcpyOptions` import and flag dictionary.
- [x] 10.3 Update `RunMirror` and `RunDex` to compile `settings.to_profiler().to_scrcpy_options(serial)` before the existing launcher. Keep `from_stored`, port interfaces, launch-before-save ordering, no-save-on-launch-failure, and success/logging on post-launch storage failure unchanged.
- [x] 10.4 Update `tests/test_mirror_and_dex_domain.py` and `tests/test_mirror_and_dex_use_cases.py` to use the new path and assert structured profiles. Preserve exhaustive enum combinations and existing literal flag assertions, run existing API regression tests, and search for remaining calls to the removed settings methods. Do not change schemas, tables, migrations, or Dart models.

## 11. Contributor documentation

- [x] 11.1 Update `descpy-api/ARCHITECTURE.md` to describe Profiler data/construction/compilation, the six-group subset, callable presets, runtime builder edits, JSON round-trips, and Mirror/Dex integration, referencing `docs/adr/0010-introduce-grouped-scrcpy-profiler-layer.md`. Retain the four layers, existing storage guidance, and remaining compatibility paths.
- [x] 11.2 Update `AGENTS.md` guidance that currently describes direct feature-to-`ScrcpyOptions` mapping, and any affected documented Python examples, to use `to_profiler().to_scrcpy_options(serial)`. Preserve the documented low-level options/command import shims and existing CI commands.

## 12. Profiler regression and acceptance verification

- [x] 12.1 Run `uv sync --frozen`, `uv run ruff check src tests`, `uv run ruff format --check src tests`, and `uv run pytest`. Include new Profiler tests plus architecture/composition, full options/command, Mirror/Dex domain/use-case/API, storage, process, and stream regressions; record results and any existing integration prerequisites/skips.
- [x] 12.2 Compare the temporary OpenAPI snapshot from 8.1 with the final schema; require no HTTP changes. Verify the full 112-option low-level API and documented Python command imports still work independently of Profiler, and demonstrate that new checks fail if an invariant, decorator mapping, JSON path, or snapshot isolation is deliberately broken, then restore the code.
- [ ] 12.3 Start `uv run fastapi dev src/descpy_api/main.py` on Windows and use the current Flutter app for Mirror and Dex once with a real device and once without one. Record actual launch/flag and disabled/error behavior for both flows in the PR test plan; record blocked prerequisites explicitly. Keep the original incomplete 7.4 check visible until its remaining app-click/unplug steps are actually exercised.
- [x] 12.4 Run `openspec validate api-architecture --type change --strict`, review the delta against ADR-0010, and confirm no template persistence/API, session supervision, new runtime dependency, or unrelated Flutter/process changes were introduced. Before apply, ensure the extended proposal is committed on `main` per the repository's OpenSpec git discipline.
