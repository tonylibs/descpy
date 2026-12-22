## Context

This document retains the original ADR-0006 migration design and adds the 2026-12-21 Profiler extension below. Decisions 1–5 and migration steps 1–7 describe the original migration; they are historical implementation context, not instructions to undo later ADR-0007/ADR-0009 work. The current code has four layers, lazy SQLite storage, dedicated Mirror/Dex use cases and tables, and no temporary POC mirror route. Remaining direct-infrastructure compatibility paths are health, device listing, and device events.

At the start of the original migration, the package had `routers/`, `tools/`, `config.py`, `shutdown.py`, and `main.py`. The version router resolved a binary and called a concrete async function. `tools/process.py` already provided a blocking short-command runner with sanitized errors. Other tool modules owned scrcpy launches and the adb tracker; its daemon reader decoded frames and delivered updates to the event loop. Existing tests use real fake executables and a real uvicorn server for disconnect/shutdown behavior.

The proposal adds one architectural capability without changing `bundled-tools`, `app-health`, `devices`, or `scrcpy-settings` behavior. The implemented device stream belongs to the still-open `auto-refresh-devices` change; its tests, ADR, and delta are part of the regression baseline even though that delta has not reached the main spec.

The owner selected migration option 1: move all current implementations, but add a use case and service port only for the version action. Domain/application boundaries are enforced immediately; the existing non-version HTTP actions retain their orchestration while they move.

All five accepted ADRs were reviewed. ADR-0001 retains CLI integration and sidecar ownership; ADR-0002 retains worker-thread process execution; ADR-0003 retains the SDL environment workaround and future session constraints; ADR-0004 constrains unchanged Flutter code; ADR-0005 retains SSE behavior and shutdown handling. None has a superseding accepted record. A proposed ADR-0006 records the new package boundary; it does not supersede these decisions.

For the extension, ADR-0001 through ADR-0010 were reviewed. ADR-0006 is now accepted, ADR-0007 owns lazy storage, and accepted ADR-0009 supersedes ADR-0008's generic feature catalogue. The owner explicitly accepted the supplied grouped-Profiler decision, ADR-0010, on 2026-12-21. It refines ADR-0009's direct internal settings-to-options mapping while retaining dedicated features, typed HTTP schemas, tables, and Flutter modules. The extended ADR review is complete; prior accepted ADRs are unchanged.

Observed extension baseline: `domain/mirror/entities.py` constructs `_QUALITY_OPTIONS` dictionaries and `domain/dex/entities.py` constructs `_NEW_DISPLAY` strings, each with duplicate audio/window flag mapping in `to_scrcpy_options(serial)`. `RunMirror` and `RunDex` call those methods, launch through `ScrcpyLauncher`, and then save settings, swallowing only a post-launch `StorageError`. `tests/test_mirror_and_dex_domain.py` already checks every feature enum combination and literal flag expectations; use-case and API tests cover launch/save ordering and HTTP behavior. `tests/test_architecture.py` permits Pydantic in domain and forbids it in application. The extension follows the external implementation plan named in `proposal.md`; the decisions below make it self-contained.

## Goals / Non-Goals

**Goals:**

- Give each kind of code a clear home and keep business interfaces independent of HTTP and process APIs.
- Make the version action directly executable with a small in-memory fake.
- Centralize existing process mechanics without changing launch or stream semantics.
- Reserve templates, sessions, devices, events, and repository extension points without exposing new behavior.
- Preserve the wire contract, documented Python helpers, settings overrides, CLI entry point, and Docker build.
- Add one device-independent, serializable Profiler model for the explicit safe option subset, shared across dedicated features and future template use cases.
- Separate immutable group data, functional construction/editing, and CLI compilation, with identical compilation for newly built and JSON-loaded profiles.
- Preserve all current Mirror/Dex flags and launch/save semantics while removing their direct dependency on `ScrcpyOptions`.

**Non-Goals:**

- New endpoints, templates CRUD, session supervision, database schemas/migrations, an event bus, or a database file.
- Application use cases or new service ports for existing health, device, event, and mirror actions.
- Implementing the remaining security/session work described in earlier ADRs, changing the temporary mirror contract, or changing Flutter.
- A DI framework, ORM, import-checking dependency, generic repository API, or alternate scrcpy integration.

The preceding non-goals describe the original migration. For the extension, existing storage, dedicated endpoints/use cases, and dependencies remain; no new database migration, template entity/repository/API, session supervision, generic feature catalogue, raw-argument endpoint, Flutter change, or new library is introduced. JSON support prepares configuration data for future templates without implementing DESCPY-5 or committing a template schema version.

## Decisions

### 1. Use four layers with explicit composition

Proposed canonical layout (directories contain ordinary Python packages):

```text
descpy_api/
  main.py                          # creates app, configures dependencies, includes routers
  config.py                        # existing Settings/get_settings composition boundary
  domain/
    errors.py                      # ToolError and existing sanitized subclasses
    scrcpy/{entities,ports,options}.py
    devices/entities.py            # Device and DeviceState
    templates/                     # reserved, no invented model/port contracts
    sessions/
    events/
  application/
    scrcpy/get_version.py           # GetScrcpyVersion
    templates/
    sessions/
    devices/
    events/
  infrastructure/
    core/{process_runner,resolver,sqlite_base}.py
    scrcpy/{adapter,command}.py
    adb/{adapter,tracker}.py
    repositories/                  # reserved for SqliteBase subclasses
    events/                        # reserved; no broker or event bus
  api/
    deps.py                        # providers and compatibility wiring
    errors.py                      # HTTP mappings and ToolErrorResponse
    shutdown.py                    # current stream shutdown/lifespan integration
    schemas/{scrcpy,health,devices,poc}.py
    routers/{scrcpy,health,devices,poc,templates,sessions,events}.py
```

`domain` imports standard-library value types and optionally Pydantic, never FastAPI, `pydantic-settings`, filesystem/process adapters, subprocess, or database APIs. `application` imports only domain and standard-library helpers. `infrastructure` imports domain and its own shared core, never application or API. Package initializers do not re-export outward dependencies. Domain values may contain a `Path` without resolving it or accessing the filesystem.

`main.py` selects concrete collaborators and configures the providers in `api/deps.py`; ordinary constructors connect them. Provider functions retain the existing overridable `get_settings` dependency, so a test override still reaches each request's resolver. Do not freeze manifest configuration in a module-level singleton. Importing/composing the app does not discover tools, start trackers, or open storage. The version router imports the use case, domain result/error types if needed, response schema, and its provider; it never imports a concrete adapter.

The existing health, devices, events, and POC handlers remain explicit compatibility paths allowed to call infrastructure while being moved. Keep their orchestration intact, including health's parallel checks. Record those paths in `ARCHITECTURE.md`; new actions must use application/domain boundaries. This bounded exception is the selected scope, not a dependency permitted inside domain/application.

**Alternatives:** retaining the flat folders leaves no enforceable inner boundary; migrating every action to use cases broadens the agreed scope; enforcing a strict API/application/adapter split everywhere now would require that broader migration.

### 2. Make the version port small and independent

Move the immutable `ScrcpyVersion(version, path)` result into `domain/scrcpy/entities.py`. Define `ScrcpyVersionProvider` as a domain Protocol with an async `get_version()` operation. `GetScrcpyVersion` accepts this provider through its constructor and delegates its `execute()` action. It neither resolves binaries nor catches domain errors merely to rethrow them.

The production scrcpy adapter implements the Protocol structurally. It asks `ProcessRunner` to resolve and execute scrcpy with `--version`, keeps version parsing in the scrcpy adapter, and returns the domain value. The API maps the value into the existing `ScrcpyVersionResponse`; keep its class name, fields, route function/operation identity, and documented error responses stable. `api/errors.py` maps the unchanged domain errors to `503` and `502`; infrastructure never knows HTTP statuses.

The fake-based test constructs the use case directly with an async fake returning a predetermined result and counts calls. A companion failure example can return the same unavailable domain error to verify propagation. Neither test needs a TestClient, settings, executable, or monkeypatched subprocess.

**Alternatives:** injecting a subprocess runner into the use case exposes process details to application; a service locator or DI container hides a dependency that a constructor expresses directly.

### 3. Extract shared process mechanics without tool policy

`ProcessRunner` is the infrastructure facade for binary resolution and short runs, detached launches, and streamed output. It can delegate to `core/resolver.py` for manifest/PATH logic; adapters pass only settings-derived configuration, trusted internal tool names, arguments, timeouts, and environment overrides. No raw-argument HTTP endpoint is added.

- Short runs reuse `subprocess.run(check=False, stdin=DEVNULL, capture_output=True, timeout=...)`, platform creation flags, replacement UTF-8 decoding, and sanitized startup/exit/timeout errors. Async operations offload blocking work with `asyncio.to_thread`. Preserve the five-second version limit and kill-and-wait cleanup.
- Launches reuse `Popen` with discarded output and a daemon reaper. The scrcpy adapter supplies the inherited environment overlay, SDL workaround, and resolved sidecar `ADB`; the generic runner does not import scrcpy-specific constants. A successful launch still reports only that a process started.
- Streams reuse the tracker process setup, daemon byte reader, thread-safe handoff, bounded termination/wait cleanup, and cancellation ownership. The runner owns byte transport and OS failures, while the adb adapter retains framing, state mapping, device naming, settling, duplicate suppression, and first-result validation. Keep tool-specific post-start exit interpretation in the adapter rather than making the generic runner reject every nonzero stream exit.

Move `ToolError`, `ToolUnavailableError`, and `ToolExecutionError` to domain without renaming them or changing messages. Separate exception classes from OS exception translation in the runner and HTTP status mapping in API. Never append captured output to public messages.

The current process tests explicitly require stderr to stay separate from parsed stdout because adb prints notices. Preserve that behavior, including for shared runner reuse. ADR-0002's older merged-stderr sentence is a documentation discrepancy discussed under Open Questions, not a request to change the implementation.

Keep `ScrcpyOptions` and its validation in domain, using the permitted Pydantic dependency. Put CLI argument serialization and command preview formatting in `infrastructure/scrcpy/command.py`; its existing Windows formatter imports `subprocess`, so it does not belong in domain even though it does not spawn anything. Keep adb frame DTOs/parsers private to infrastructure and move reusable device values into domain.

**Alternatives:** merely renaming `run_tool` would leave duplicate spawn/error/lifecycle code; rewriting process execution with asyncio subprocesses violates ADR-0002; a new generic async process framework would add risk without changing product behavior.

### 4. Make skeleton wiring inert

Create the reserved feature packages with short module docstrings rather than guessed CRUD methods, abstract repositories, or `NotImplementedError` endpoints. Include empty templates, sessions, and events routers from the composition root. The existing devices router and `/devices/events` continue to serve their existing operations; the reserved events router does not take over their route or prefix.

Create `SqliteBase` as a side-effect-free repository foundation/marker in `infrastructure/core/sqlite_base.py`, with a documented dependency-provider location in `api/deps.py` for future repositories. Its provider can construct the inert foundation if requested, but startup does not call it. Do not import a database driver, choose a storage path, connect, create tables, add lifespan migrations, or invent domain persistence ports. Those become concrete when a repository feature is proposed.

**Alternatives:** placeholder routes change OpenAPI and error behavior; eager database initialization contradicts the no-feature scope; empty business methods lock future work to unreviewed contracts.

### 5. Preserve external contracts while changing internal imports

Move runtime imports and test patch targets to canonical modules. Keep `main.py` and `config.py` available at their existing paths. Preserve documented `descpy_api.tools.scrcpy_options` and `descpy_api.tools.scrcpy_command` import paths as thin re-export shims; they contain no duplicate behavior, and canonical code never imports them. Other internal `routers/` and `tools/` modules may disappear after callers/tests move. Retain tests for the documented shims.

Do not commit an OpenAPI snapshot as part of this refactor: the repository requires that when the sessions API is added, and this change adds no sessions operations. Capture the current schema temporarily during implementation and compare the normalized schema after migration, including paths, component names, validation constraints, errors, and operation IDs. Keep existing OpenAPI assertions.

Update `AGENTS.md`'s API architecture paths and the Python README so future work follows the actual layout. Add the short `descpy-api/ARCHITECTURE.md` requested by the owner. Preserve the Docker entry point, pinned binary/checksum, source package discovery, and `uv` lock.

**Alternatives:** deleting documented imports would break Python callers; preserving all old modules would create competing apparent architectures; changing API schemas would require coordinated Dart changes outside this scope.

### 6. Add immutable grouped domain data with an explicit option subset

Add `domain/scrcpy/profiler/`:

```text
profiler/
  __init__.py       # public domain exports
  _base.py          # _GroupBuilder, OptionsCompiler, BaseOptionsCompiler, OptionsDecorator
  display.py       # physical and virtual display configs, builders, decorators
  video.py         # VideoConfig, VideoBuilder, VideoOptionsDecorator
  audio.py         # AudioConfig, AudioBuilder, AudioOptionsDecorator
  window.py        # WindowConfig, WindowBuilder, WindowOptionsDecorator
  device.py        # DeviceConfig, DeviceBuilder, DeviceOptionsDecorator
  profiler.py      # Profiler, ProfilerBuilder, default compiler assembly
```

`Profiler` and all six configs use frozen, strict Pydantic models with extra fields forbidden. A group is optional: `None` means absent and adds no options. A present default virtual-display config means create a default display, so it must remain distinct from an absent group through builders and JSON. `Profiler` has no serial or executable path. Its only fields are the six groups enumerated in the `scrcpy-settings` delta. No arbitrary dictionary or low-level option object can be embedded as an escape hatch. File-output flags such as recording, push targets, and v4l2 sinks are excluded; the explicitly listed device policies remain permitted domain behavior.

Reuse aliases from `domain/scrcpy/options.py` for display ids, sizes, bitrates, codecs, FPS, buffers, positions, and screen-off timeout. Add a positive signed-32-bit domain type for virtual-display dimensions and DPI. Validate paired virtual-display dimensions together, reject simultaneous physical/virtual groups on the parent, and reuse NUL rejection for titles. Do not impose new cross-option restrictions on the underlying full `ScrcpyOptions` model.

Video/audio default to enabled, with optional tuning values absent. Audio duplicate/required default false. Virtual-display destroy-content/system-decorations default true, with optional dimensions, DPI, and IME policy absent. Window mode defaults to shared `WindowMode.NORMAL`; other geometry/title fields are absent and switches false. Device switches default false and timeout is absent. False switches do not emit flags. This preserves scrcpy defaults and avoids introducing extra options into existing feature launches.

`to_json()` emits compact configuration JSON excluding `None`; `from_json(raw)` uses JSON validation and reconstructs enums under strict validation. Both disabled-group settings and present default groups survive round-trip. There is no database dependency or storage side effect. Versioning and per-field recovery for persisted user templates belong to DESCPY-5 once persistence is actually introduced.

**Alternatives:** continuing with direct dictionaries duplicates mappings and lacks reusable data; storing `ScrcpyOptions` exposes a larger, file-writing option surface and device targeting. The grouped model keeps the template-ready subset explicit without reducing the existing full low-level interface.

### 7. Use a parent builder with standalone functional sub-builders

`Profiler.builder()` creates `ProfilerBuilder`; `to_builder()` initializes one from an immutable Profiler. Each parent group method accepts `Callable[[GroupBuilder], GroupBuilder]`, calls it with the owned sub-builder, raises `TypeError` unless it returns that sub-builder, and returns the parent. Calls add up, so a reusable preset sets every option it is responsible for. Named functions and inline lambdas are equally valid presets. No sub-builder stores a reference to its parent or exposes `.done()`.

`_GroupBuilder` holds its latest validated optional config. Typed setters create a new validated config rather than using unvalidated model updates. Multi-field operations such as virtual-display `.resolution(width, height)`, window `.size(...)`, and `.position(...)` update atomically. An explicit virtual-display `.default_size()` activates the group with the size and DPI that scrcpy picks, and keeps its other settings; untouched and reset groups remain absent. `build()` returns the current immutable snapshot. Later builder changes cannot mutate an already-built Profiler.

Sub-builder `reset()` makes that group absent, and parent `clear(group)` delegates to it. Switching physical to virtual display requires clearing/resetting the physical group before parent `build()` validates exclusivity; neither group silently overwrites the other. `ProfilerBuilder.to_scrcpy_options(serial, compiler=...)` delegates through `build()` to the Profiler compiler. A `to_builder()` window override preserves other fields and groups.

**Alternatives:** keyword parameters duplicated on the parent create a second maintenance surface; `.done()` adds back-references and boilerplate. Applying CLI setters inside builders would fail to cover configurations loaded from JSON.

### 8. Translate through a deterministic decorator chain

`OptionsCompiler` is a domain Protocol with `compile(profiler, options) -> dict[str, Any]`. `BaseOptionsCompiler` returns a copy of the given mapping. `OptionsDecorator` compiles with its delegate first and then changes the result, so the outermost decorator runs last and sees what every group has set. `GroupOptionsDecorator` hands a present group's config to its subclass. `Profiler.to_scrcpy_options(serial, compiler=DEFAULT_OPTIONS_COMPILER)` starts from a fresh mapping containing only the supplied serial and validates the result with `ScrcpyOptions.model_validate`.

`build_options_compiler()` wraps the base in one decorator per group. The groups set different options, so their order does not matter. Stateless decorators and a fresh per-call mapping keep the shared default compiler reusable across requests. Each group can also be tested alone by wrapping `BaseOptionsCompiler`. An injected custom compiler/decorator is a trusted Python extension point; HTTP clients cannot select it or submit options mappings. Avoid runtime import cycles using forward annotations, type-checking imports, and local imports at construction boundaries as needed; package exports must remain independently importable.

| Group | Translation |
|---|---|
| Display | `id` → `display_id` |
| Virtual display | no dimensions/DPI → `new_display=True`; dimensions → `WIDTHxHEIGHT`; DPI only → `/DPI`; both → `WIDTHxHEIGHT/DPI`; false destroy/decorations → negative switches; configured IME policy → `display_ime_policy` |
| Video | disabled → only `no_video=True`; enabled → configured `max_size`, `video_bit_rate`, `max_fps`, `video_codec`, `video_buffer` |
| Audio | disabled → only `no_audio=True`; enabled → configured source/codec/bitrate/buffers, true duplicate/required → `audio_dup`/`require_audio` |
| Window | shared mode → zero or one of `always_on_top`/`fullscreen`; configured title/geometry → `window_*`; true borderless/screensaver policies → existing switches |
| Device | true switches → corresponding existing device flags; configured timeout seconds → `screen_off_timeout` |

Disabling video/audio suppresses their tuning options only during compilation; config values remain available for JSON and later re-enabling. Explicit zeroes must be preserved by checking presence, not truthiness. Default-enabled/false-switch values must not add flags. Compilation produces validated low-level data only; the existing infrastructure command builder retains responsibility for deterministic argument serialization and process quoting.

**Alternatives:** putting translation on data configs mixes serializable data with CLI policy; placing it in builders bypasses JSON-loaded profiles. A decorator chain keeps one translation per group and supports trusted compiler injection without state on configs.

### 9. Integrate existing features without changing their external contracts

`MirrorSettings.to_profiler()` builds physical display, quality video, audio, device, and window groups. Replace `_QUALITY_OPTIONS` with callable presets: best sets `16M` only; balanced sets `1600`, `8M`, `60`; low sets `1024`, `2M`, `30`. Mirror always enables stay-awake, and phone-screen off additionally enables turn-screen-off. It does not create a virtual display.

`DexSettings.to_profiler()` builds a virtual display with dimensions/DPI of HD `1280x720/160`, FHD `1920x1080/160`, or QHD `2560x1440/213`. IME policy remains `fallback`, system decorations remain enabled, and destroy-content is false for MOVE and true for CLOSE. It adds audio and window settings without new video/device flags.

Remove direct feature imports of `ScrcpyOptions` and the two direct mapping methods. Run use cases call `settings.to_profiler().to_scrcpy_options(serial)` before the unchanged launcher call. Existing `from_stored`, launch-before-save ordering, no-save-on-launch-failure, and logging/success on post-launch storage failure remain intact. API schemas, providers, tables, migrations, Dart models, and widgets require no change. Existing documented low-level Python imports remain available; internal settings-method callers move to the new two-step method, as flagged in the proposal.

**Alternatives:** keeping direct feature mapping alongside Profiler creates two flag-translation paths; exposing Profiler over HTTP expands the approved client contract. Use one internal mapping path and retain the dedicated typed endpoints.

## Risks / Trade-offs

- [Moving tracker ownership can leak a child or deadlock shutdown] -> Extract mechanics incrementally and retain executable-backed tracker tests plus the real-server disconnect/shutdown tests.
- [A cached provider ignores `use_settings` overrides] -> Resolve settings through the same dependency identity and test two configurations without recreating the module.
- [Compatibility handlers become a permanent shortcut] -> Name the bounded handlers in documentation and apply the port/use-case rule to all new actions. Migrate each existing action when its feature is deliberately changed.
- [Marker packages and SqliteBase add little immediate behavior] -> Keep them minimal and inert; avoid unused invented APIs or database dependencies.
- [Internal Python imports move] -> Update tests and docs together and retain only the explicitly documented command/model shims.
- [Active device-stream work overlaps the same files] -> Preserve the checked-out behavior and its delta; coordinate any concurrent changes before applying or merging.
- [Structural checks miss dynamic imports] -> Check normal and relative import edges using the standard-library AST, forbid outward imports in package initializers, and avoid dynamic loading/service lookup in the new code. Verify the checker with deliberately invalid import fixtures.
- [Profiler validation drifts from the low-level model] -> Reuse existing aliases, test invalid boundary values, and validate every compiled mapping with the unchanged low-level model.
- [Strict JSON loading rejects enum strings or loses a present default group] -> Round-trip all groups, `WindowMode`, disabled audio/video tuning, and the empty virtual-display config; compare both data and literal CLI expectations.
- [Copied flag mapping introduces silent default changes] -> Retain exhaustive feature-combination tests and existing literal expected flag lists; do not replace every assertion with another invocation of the new implementation.
- [Shared default decorators leak per-launch state] -> Keep decorators stateless, copy accumulated mappings, and test repeated compilation for different serials and custom compiler injection.
- [Additional classes introduce cyclic imports] -> Keep shared protocols/base code small and validate clean imports plus the existing architecture test.
- [Future persisted JSON evolves] -> Keep persistence/version migrations outside this extension and require an explicit evolution policy in DESCPY-5 before saving user templates.

## Migration Plan

1. Record the current non-integration test result and capture a temporary normalized OpenAPI baseline before moving code. Add meaningful failing checks for the inner-layer boundary and the fake-backed version use case; show they fail without the new structure or when a forbidden edge is introduced.
2. Establish package initializers, domain errors/result/Protocol, domain option/device values, and the single version use case. Test the use case directly with an in-memory provider. Keep the old execution path working during the move.
3. Extract resolver and runner mechanics from `tools/process.py`, `tools/resolver.py`, the scrcpy launch, and adb tracker. Move tool-specific policy/parsers/commands to their adapters; port existing resolver, process, scrcpy, adb, and tracker tests with their behavioral assertions intact. Test timeout cleanup, stream shutdown, Windows flags, inherited environment, and the sidecar adb override.
4. Move routers, Pydantic HTTP schemas, HTTP error mapping, and shutdown integration into `api/`; assemble providers in `deps.py` and the concrete graph in `main.py`. Switch the version endpoint to its use case. Keep the other action bodies as compatibility paths, adjusting only imports/wiring and extracted schema references. Update test imports and the health timeout patch target.
5. Add inert feature packages, empty future router registrations, SqliteBase, and its unused provider. Verify composition performs no external work, the paths/operations match the baseline, and the temporary mirror behavior remains unchanged. Add the documented Python compatibility shims and check their command/validation behavior.
6. Write `ARCHITECTURE.md`, update API README examples and `AGENTS.md` architecture guidance, and keep the CI command list aligned. Review for remaining runtime imports of removed modules and for accidental API/Flutter changes.
7. From `descpy-api/`, run `uv sync --frozen`, `uv run ruff check src tests`, `uv run ruff format --check src tests`, and `uv run pytest`; use the existing Ubuntu/Windows CI coverage. Build and smoke-test the Docker service with `/scrcpy/version`, then stop the container. Run available integration checks with the real tools. Try the affected API/app flow once with an attached device and once without, recording unavailable prerequisites rather than claiming a pass. No automated real mirror is introduced.

The version endpoint must work without a phone, and the core tests must work without real tools. Docker verifies packaging/version lookup; a container mirror is not an acceptance check. No data migration is needed because the repository foundation creates no data. Rollback is a code revert restoring the previous package layout; it does not require storage rollback.

### Profiler extension migration and verification

1. Preserve completed tasks 1–7 and their remaining manual check. Record the current Python test baseline and a temporary normalized OpenAPI snapshot for the existing dedicated endpoints. Add focused failing tests for the new Profiler contracts before implementing them.
2. Add shared builder/compiler primitives, configs, standalone builders, decorators, parent model/builder, compiler assembly, and public exports. Validate each group independently and through the default chain; show new checks fail without the corresponding implementation or with a deliberately broken invariant/mapping.
3. Replace feature direct mapping with `to_profiler()`, switch the two run use cases, and update test call sites. Preserve exhaustive enum combinations and literal flag expectations, plus add assertions on the structured feature profiles. Keep launch/save failure tests and API regression coverage meaningful.
4. Update `descpy-api/ARCHITECTURE.md` and affected `AGENTS.md` guidance to describe the new mapping path, option subset, builders, decorators, and JSON support. Retain current dedicated-feature/storage guidance and only the existing compatibility exceptions.
5. Run from `descpy-api/`: `uv sync --frozen`, `uv run ruff check src tests`, `uv run ruff format --check src tests`, and `uv run pytest`, including architecture, composition, options/command, feature, API, process, and stream regressions. Compare the temporary OpenAPI snapshot. Run `openspec validate api-architecture --type change --strict`.
6. On Windows, use the development-server path and the existing Flutter app to launch Mirror and Dex once with a real device and check their argument/behavior compatibility. Repeat the flows without a device and record the actual disabled/error behavior. List both in the PR test plan and record unavailable prerequisites rather than claiming a pass. Existing integration tests may run with the configured test serial; automated tests do not start real mirrors.

The extension has no storage or wire migration. Rollback reverts the Profiler package and feature/use-case changes together, restoring the previous direct mappings without changing saved settings or Flutter. Historical Docker validation remains recorded in tasks 1–7; this extension does not change packaging or require repeating that completed check without a new packaging concern.

## Open Questions

- The ADR checkpoints are resolved: ADR-0006 was accepted on 2026-12-19 and ADR-0010 was explicitly accepted by the owner on 2026-12-21. ADR-0010 refines only ADR-0009's internal direct-mapping detail; dedicated features, HTTP/DB/Flutter contracts, and ADR-0009's supersession of ADR-0008 remain intact. ADR-0009 is not superseded.
- ADR-0002 says stderr was merged for the original version spike, while today's process implementation and `test_returns_stdout_without_stderr` require separation. Preserve today's tested behavior in this structural change; correcting or superseding that historical wording is separate from the layer decision. No accepted ADR file is rewritten here.
- Real-device, Docker, and cross-platform execution results remain implementation-time validation work; none is claimed by this planning change.
