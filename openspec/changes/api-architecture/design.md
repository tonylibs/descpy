## Context

The current package has `routers/`, `tools/`, `config.py`, `shutdown.py`, and `main.py`. The version router resolves a binary and calls a concrete async function. `tools/process.py` already provides a blocking short-command runner with sanitized errors. Other tool modules own scrcpy launches and the adb tracker; its daemon reader decodes frames and delivers updates to the event loop. Existing tests use real fake executables and a real uvicorn server for disconnect/shutdown behavior.

The proposal adds one architectural capability without changing `bundled-tools`, `app-health`, `devices`, or `scrcpy-settings` behavior. The implemented device stream belongs to the still-open `auto-refresh-devices` change; its tests, ADR, and delta are part of the regression baseline even though that delta has not reached the main spec.

The owner selected migration option 1: move all current implementations, but add a use case and service port only for the version action. Domain/application boundaries are enforced immediately; the existing non-version HTTP actions retain their orchestration while they move.

All five accepted ADRs were reviewed. ADR-0001 retains CLI integration and sidecar ownership; ADR-0002 retains worker-thread process execution; ADR-0003 retains the SDL environment workaround and future session constraints; ADR-0004 constrains unchanged Flutter code; ADR-0005 retains SSE behavior and shutdown handling. None has a superseding accepted record. A proposed ADR-0006 records the new package boundary; it does not supersede these decisions.

## Goals / Non-Goals

**Goals:**

- Give each kind of code a clear home and keep business interfaces independent of HTTP and process APIs.
- Make the version action directly executable with a small in-memory fake.
- Centralize existing process mechanics without changing launch or stream semantics.
- Reserve templates, sessions, devices, events, and repository extension points without exposing new behavior.
- Preserve the wire contract, documented Python helpers, settings overrides, CLI entry point, and Docker build.

**Non-Goals:**

- New endpoints, templates CRUD, session supervision, database schemas/migrations, an event bus, or a database file.
- Application use cases or new service ports for existing health, device, event, and mirror actions.
- Implementing the remaining security/session work described in earlier ADRs, changing the temporary mirror contract, or changing Flutter.
- A DI framework, ORM, import-checking dependency, generic repository API, or alternate scrcpy integration.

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

## Risks / Trade-offs

- [Moving tracker ownership can leak a child or deadlock shutdown] -> Extract mechanics incrementally and retain executable-backed tracker tests plus the real-server disconnect/shutdown tests.
- [A cached provider ignores `use_settings` overrides] -> Resolve settings through the same dependency identity and test two configurations without recreating the module.
- [Compatibility handlers become a permanent shortcut] -> Name the bounded handlers in documentation and apply the port/use-case rule to all new actions. Migrate each existing action when its feature is deliberately changed.
- [Marker packages and SqliteBase add little immediate behavior] -> Keep them minimal and inert; avoid unused invented APIs or database dependencies.
- [Internal Python imports move] -> Update tests and docs together and retain only the explicitly documented command/model shims.
- [Active device-stream work overlaps the same files] -> Preserve the checked-out behavior and its delta; coordinate any concurrent changes before applying or merging.
- [Structural checks miss dynamic imports] -> Check normal and relative import edges using the standard-library AST, forbid outward imports in package initializers, and avoid dynamic loading/service lookup in the new code. Verify the checker with deliberately invalid import fixtures.

## Migration Plan

1. Record the current non-integration test result and capture a temporary normalized OpenAPI baseline before moving code. Add meaningful failing checks for the inner-layer boundary and the fake-backed version use case; show they fail without the new structure or when a forbidden edge is introduced.
2. Establish package initializers, domain errors/result/Protocol, domain option/device values, and the single version use case. Test the use case directly with an in-memory provider. Keep the old execution path working during the move.
3. Extract resolver and runner mechanics from `tools/process.py`, `tools/resolver.py`, the scrcpy launch, and adb tracker. Move tool-specific policy/parsers/commands to their adapters; port existing resolver, process, scrcpy, adb, and tracker tests with their behavioral assertions intact. Test timeout cleanup, stream shutdown, Windows flags, inherited environment, and the sidecar adb override.
4. Move routers, Pydantic HTTP schemas, HTTP error mapping, and shutdown integration into `api/`; assemble providers in `deps.py` and the concrete graph in `main.py`. Switch the version endpoint to its use case. Keep the other action bodies as compatibility paths, adjusting only imports/wiring and extracted schema references. Update test imports and the health timeout patch target.
5. Add inert feature packages, empty future router registrations, SqliteBase, and its unused provider. Verify composition performs no external work, the paths/operations match the baseline, and the temporary mirror behavior remains unchanged. Add the documented Python compatibility shims and check their command/validation behavior.
6. Write `ARCHITECTURE.md`, update API README examples and `AGENTS.md` architecture guidance, and keep the CI command list aligned. Review for remaining runtime imports of removed modules and for accidental API/Flutter changes.
7. From `descpy-api/`, run `uv sync --frozen`, `uv run ruff check src tests`, `uv run ruff format --check src tests`, and `uv run pytest`; use the existing Ubuntu/Windows CI coverage. Build and smoke-test the Docker service with `/scrcpy/version`, then stop the container. Run available integration checks with the real tools. Try the affected API/app flow once with an attached device and once without, recording unavailable prerequisites rather than claiming a pass. No automated real mirror is introduced.

The version endpoint must work without a phone, and the core tests must work without real tools. Docker verifies packaging/version lookup; a container mirror is not an acceptance check. No data migration is needed because the repository foundation creates no data. Rollback is a code revert restoring the previous package layout; it does not require storage rollback.

## Open Questions

- ADR-0006 requires explicit acceptance after review before the schema's ADR manifest can be completed. The owner has already selected the scope; this checkpoint concerns the written durable record.
- ADR-0002 says stderr was merged for the original version spike, while today's process implementation and `test_returns_stdout_without_stderr` require separation. Preserve today's tested behavior in this structural change; correcting or superseding that historical wording is separate from the layer decision. No accepted ADR file is rewritten here.
- Real-device, Docker, and cross-platform execution results remain implementation-time validation work; none is claimed by this planning change.
