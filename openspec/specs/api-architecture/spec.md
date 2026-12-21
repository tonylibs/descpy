# api-architecture Specification

## Purpose

Keeps the sidecar's code in layers whose dependencies point inward, so that contributors can add and test an action without FastAPI, real tools, a database or a phone, and can change how settings become scrcpy options in one place.

## Requirements

### Requirement: Keep domain and application dependencies inward

The sidecar SHALL organize runtime code into `domain/`, `application/`, `infrastructure/`, and `api/`, with `main.py` as the composition root. Domain entities, errors, and ports SHALL NOT import FastAPI, database APIs, subprocess APIs, settings adapters, or another runtime layer. Application use cases SHALL depend only on domain and the Python standard library. Pydantic validation SHALL be permitted in domain. Infrastructure SHALL implement domain ports without importing API or application code.

#### Scenario: Domain can be imported independently
- **GIVEN** no external binaries or database are configured
- **WHEN** a Python caller imports domain entities and ports
- **THEN** those imports succeed without constructing the HTTP app, discovering binaries, starting processes, or opening storage

#### Scenario: An outward dependency is introduced
- **WHEN** a developer adds a domain import of infrastructure or an application import of FastAPI
- **THEN** the automated dependency-boundary check fails and identifies the offending dependency

### Requirement: Expose the version action through a replaceable port

`GET /scrcpy/version` SHALL invoke one application use case that obtains a version result through a domain Protocol. The use case SHALL accept its collaborator directly and SHALL NOT perform HTTP handling, binary discovery, subprocess execution, or dependency-container lookup. The production adapter SHALL implement the Protocol and use `ProcessRunner`. The API SHALL continue returning the existing version/path response and documented errors.

#### Scenario: Version action runs with a fake
- **GIVEN** a fake version provider returns version `5.0` and a predetermined absolute path
- **WHEN** a Python caller executes the version use case with that fake
- **THEN** the use case returns that version and path without FastAPI, scrcpy, adb, a database, or a phone

#### Scenario: Fake reports an unavailable tool
- **GIVEN** a fake version provider raises the domain unavailable error
- **WHEN** the version use case is executed
- **THEN** the caller receives that domain error without an HTTP-specific exception

### Requirement: Centralize external process mechanics

`infrastructure/core/ProcessRunner` SHALL own binary resolution, spawning, short-command execution, byte-stream mechanics, and translation of OS/process failures into sanitized domain tool errors. Adapters SHALL retain tool-specific parsing and argument policy. A configured manifest SHALL be authoritative: relative paths SHALL resolve against its directory and no PATH fallback SHALL occur.

#### Scenario: Manifest names a missing binary
- **GIVEN** a configured manifest names a missing scrcpy binary and another scrcpy exists on PATH
- **WHEN** the version action is requested
- **THEN** the API returns the existing sanitized `503` response without running the PATH binary

### Requirement: Preserve safe short-command execution

Short commands SHALL preserve existing timeouts, replacement UTF-8 decoding, separate stdout/stderr, closed stdin, and Windows console-hiding flags. When called asynchronously, blocking process work SHALL run in worker threads. Process creation SHALL NOT use asyncio subprocess APIs. A timed-out command SHALL be killed and waited for.

#### Scenario: Short command times out
- **GIVEN** a fake version executable does not exit within the configured timeout
- **WHEN** the version action is requested
- **THEN** the API returns the existing sanitized `502` response and the timed-out process has been killed and waited for

#### Scenario: Standard error contains notices
- **GIVEN** a command prints a valid result to stdout and unrelated notices to stderr
- **WHEN** its adapter parses the command result
- **THEN** notices are excluded from the parsed stdout, matching the existing process contract

### Requirement: Retain existing API and lifecycle behavior during migration

The restructuring SHALL preserve existing routes, input validation, response bodies, status codes, public OpenAPI contracts, error sanitization, settings injection, origin/host checks, and process/stream ownership. The mirror action SHALL retain its launch-only behavior and SHALL NOT become a sessions API.

#### Scenario: Health and device listing remain compatible
- **WHEN** a client checks health and lists devices using the same fake tool setup as before the refactor
- **THEN** it receives the same status codes and JSON bodies, including health's user-facing messages and stable device ordering

#### Scenario: A web page requests device details
- **WHEN** a device or mirror request has a forbidden origin or non-local host
- **THEN** the API returns `403` before starting tool work, as it does before the refactor

#### Scenario: Device stream closes
- **GIVEN** a device-events stream owns a running tracker
- **WHEN** its client disconnects or the sidecar is asked to shut down
- **THEN** the tracker is stopped and waited for, and the open stream does not prevent shutdown

#### Scenario: Mirror is launched
- **WHEN** the existing mirror request is accepted
- **THEN** scrcpy receives the same validated arguments, inherited environment with the SDL workaround and sidecar adb override, and a daemon reaper owns its eventual exit

### Requirement: Limit the use-case migration to the version action

The health, device listing, device-events, and temporary mirror implementations SHALL move into the new layout without gaining application use cases or service ports in this change. These named compatibility paths MAY continue calling infrastructure directly. Domain and application SHALL retain their inward dependency rule, and new actions SHALL follow the use-case/port boundary.

#### Scenario: Existing non-version actions are relocated
- **WHEN** the existing health, device, device-event, and mirror implementations are moved
- **THEN** their orchestration remains available without expanding this change into a use-case migration for those actions

### Requirement: Reserve future feature and repository foundations without activating features

Templates, sessions, devices, and events SHALL have explicit extension locations in the layer layout. Empty future routers SHALL be included in application composition without adding operations to OpenAPI or executing placeholder business actions. Existing device and event functionality SHALL remain implemented.

#### Scenario: App starts with skeletons registered
- **WHEN** the sidecar app is composed with its future feature skeletons
- **THEN** it starts without storage access or tool discovery and exposes the same API operations as before

#### Scenario: Future endpoint is requested
- **WHEN** a client requests an unimplemented templates or sessions endpoint
- **THEN** it receives the same missing-route behavior as before, rather than a placeholder endpoint response

### Requirement: Reserve persistence without storage side effects

`infrastructure/core/SqliteBase` SHALL be an inert repository foundation with a dependency-wiring location. Importing or composing the app SHALL NOT open or create a database, run migrations, or create tables. This change SHALL NOT add a database driver dependency or storage-backed feature.

#### Scenario: Persistence foundation is imported
- **GIVEN** no database has been configured
- **WHEN** the sidecar imports the repository foundation and registers its provider
- **THEN** composition succeeds without accessing storage or requiring a database driver

### Requirement: Preserve package and development entry points

The sidecar SHALL continue to be importable as `descpy_api.main:app` and runnable using `src/descpy_api/main.py`. The Docker image SHALL retain the pinned scrcpy binary and successfully serve the version endpoint after a build. Existing documented Python settings and command-building imports SHALL continue through thin compatibility re-exports where their implementation moves. Runtime layers SHALL use the canonical new modules rather than importing compatibility shims.

#### Scenario: Existing Python command caller remains valid
- **WHEN** a caller imports the documented `ScrcpyOptions` and command helpers through their existing paths
- **THEN** validation and command formatting behave as before without launching a process or resolving a binary

#### Scenario: Container serves the version action
- **GIVEN** the sidecar image was built from the restructured package
- **WHEN** a client requests `/scrcpy/version` in the running container
- **THEN** it receives `200`, version `5.0`, and the absolute path of the bundled binary

### Requirement: Document extension and verification boundaries

`descpy-api/ARCHITECTURE.md` SHALL briefly describe each layer, allowed dependencies, the composition root, where future code belongs, the bounded compatibility paths, and how to test a use case with a fake. Existing executable-backed adapter tests SHALL remain meaningful; at least one new application test SHALL use an in-memory fake without subprocess mocking. New architecture/use-case checks SHALL be demonstrated to fail when the boundary or behavior they protect is removed or violated.

#### Scenario: Contributor adds an action
- **WHEN** a contributor follows the architecture document to add an action
- **THEN** they can identify its domain port, application use case, infrastructure adapter, API schema/router, composition wiring, and isolated test location

### Requirement: Separate grouped configuration from construction and compilation

`domain/scrcpy/profiler/` SHALL separate immutable data (`Profiler` and group configs), construction (standalone builders owned by `ProfilerBuilder`), and compilation (group `OptionsDecorator` classes). Configs and builders SHALL NOT translate CLI flag names. All components SHALL obey the domain dependency boundary and perform no tool discovery, process, filesystem, or storage work.

#### Scenario: Configuration is inspected without infrastructure
- **GIVEN** no device, tools, database, or HTTP app is available
- **WHEN** a Python caller imports the profiler package, constructs a configuration, serializes it, and compiles it for a serial
- **THEN** those operations succeed without external work or outward runtime dependencies

#### Scenario: Deserialized configuration bypasses builders
- **GIVEN** a valid Profiler was reconstructed from JSON without invoking a builder
- **WHEN** it is compiled for a target serial
- **THEN** each configured group is translated through the same decorator chain used for builder-created data

### Requirement: Compile with a replaceable chain of group decorators

`OptionsCompiler` SHALL compile a Profiler and a mapping of options to a new mapping. `BaseOptionsCompiler` SHALL copy the given mapping. Decorators SHALL compile with their delegate first and then apply their own translations, so that the outermost decorator runs last. The default chain SHALL include all six groups.

#### Scenario: One group is compiled in isolation
- **GIVEN** a group decorator wrapping `BaseOptionsCompiler` and a mapping containing a target serial
- **WHEN** the decorator compiles a Profiler containing that group
- **THEN** its output contains the group's translated options and the supplied serial, and the caller's input mapping remains unchanged

### Requirement: Accept a custom compiler and validate its result

Profiler and builder `to_scrcpy_options(serial, compiler=...)` SHALL allow an explicit compiler without altering the default or configuration data, and SHALL validate the final mapping with `ScrcpyOptions.model_validate`.

#### Scenario: A caller supplies a custom compiler
- **GIVEN** a custom decorator wrapping the default compiler
- **WHEN** the caller compiles using that compiler
- **THEN** the custom behavior is applied to that invocation and a subsequent default compilation retains its original behavior

#### Scenario: A custom compiler limits a group's setting
- **GIVEN** a Profiler with a maximum video size of 1600 and a custom decorator wrapping the default compiler that limits it to 800
- **WHEN** the caller compiles using that decorator
- **THEN** the decorator sees the options set by every group and the resulting maximum size is 800

#### Scenario: A custom compiler sets an invalid value
- **WHEN** a custom decorator sets a value that `ScrcpyOptions` rejects
- **THEN** compilation fails validation

### Requirement: Build feature profiles before binding the launch device

`MirrorSettings` and `DexSettings` SHALL expose `to_profiler()` using the parent builder and positive group semantics, without importing `ScrcpyOptions` or assembling CLI-key dictionaries. Their existing `RunMirror` and `RunDex` use cases SHALL compile the returned Profiler for the supplied serial before invoking the existing `ScrcpyLauncher` port. The existing `from_stored` per-field fallback behavior SHALL remain unchanged.

#### Scenario: Mirror feature produces structured data
- **WHEN** Mirror settings select display `2`, low quality, disabled audio, phone screen off, and fullscreen
- **THEN** `to_profiler()` returns a physical-display config with id `2`, video limits `1024`/`2M`/`30`, disabled audio, stay-awake and turn-screen-off enabled, and fullscreen window mode, without a device serial

#### Scenario: Dex feature produces structured data
- **WHEN** Dex settings select QHD, move content on close, disabled audio, and always-on-top
- **THEN** `to_profiler()` returns a virtual-display config with dimensions `2560x1440`, DPI `213`, destroy-content disabled, IME policy `fallback`, disabled audio, and always-on-top window mode

#### Scenario: Feature launch preserves save ordering
- **WHEN** either run use case successfully starts scrcpy through its launcher
- **THEN** it saves that feature's settings afterward, does not save on launch failure, and logs a post-launch save failure without reporting the launch as failed

### Requirement: Preserve dedicated feature contracts through the Profiler migration

The Profiler extension SHALL preserve Mirror/Dex flags, HTTP contracts, validation/errors, web-page checks, dedicated tables, and Flutter behavior. Compilation SHALL feed the existing launcher and command builder with unchanged process environment, timeout/reaping, and stream behavior. It SHALL add no Profiler HTTP endpoint, template persistence, session supervision, or raw-argument input.

#### Scenario: Existing Mirror and Dex callers launch
- **GIVEN** a request accepted by the current dedicated Mirror or Dex API
- **WHEN** the request runs through settings, Profiler, and the existing launcher
- **THEN** scrcpy receives the same argument list and the caller receives the same response as before the Profiler extension

#### Scenario: Low-level Python caller remains compatible
- **WHEN** an existing caller imports the documented `ScrcpyOptions` and command helpers
- **THEN** its full 112-option validation and deterministic command formatting remain unchanged, including options outside the Profiler subset

### Requirement: Preserve later architecture work when extending the migration

The original migration requirements SHALL apply to the ADR-0006 baseline. The Profiler extension SHALL retain subsequent lazy storage and dedicated-feature contracts from `sqlite-storage` (ADR-0007) and `mirror-and-dex-features` (ADR-0009). It SHALL NOT restore the POC route or inert storage marker, remove persistence, or widen the remaining health/device-list/device-events exceptions.

#### Scenario: Profiler is added after dedicated features and storage
- **GIVEN** dedicated Mirror/Dex use cases and lazy SQLite repositories are already implemented
- **WHEN** the Profiler extension is applied
- **THEN** those implementations retain their contracts and only the settings-to-options path changes
