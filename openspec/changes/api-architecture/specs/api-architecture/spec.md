## ADDED Requirements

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
