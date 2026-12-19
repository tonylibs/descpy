# ADR-0006: Organize the sidecar around inward domain and application boundaries

**Date**: 2026-12-19
**Status**: accepted
**Deciders**: Project owner; Codex (draft)

## Context

The sidecar currently combines HTTP handling and tool orchestration in routers, while tool modules contain binary resolution, subprocess mechanics, parsing, and some reusable values. Upcoming templates and sessions need consistent extension points, and application actions must be testable without FastAPI, tools, or a phone. The owner requested a pragmatic Clean-Architecture-inspired layout and selected an incremental migration: move current implementations, but introduce an application use case and domain service port only for `GET /scrcpy/version` in this change. Existing HTTP, Python command-helper, process, and stream behavior must remain compatible.

## Decision

Organize the sidecar into `domain/` for entities, errors, and Protocol ports; `application/` for actions depending only on domain and the standard library; `infrastructure/` for adapters using shared `ProcessRunner` and a reserved `SqliteBase` foundation; and `api/` for HTTP schemas, handlers, and dependency providers, with `main.py` as the composition root. Domain may use Pydantic for validation but imports no FastAPI, settings adapter, database, subprocess, or outward runtime layer; infrastructure implements domain contracts without depending on application or API, and wiring uses ordinary constructors without a DI container. Implement the version action through these boundaries now, retain the moved health/device/device-event/POC actions as named compatibility paths that may call infrastructure directly, and require all new actions to follow the use-case/port boundary; reserve future feature wiring without adding endpoints, database operations, or other behavior.

This decision supplements ADR-0001 through ADR-0005 and supersedes none of them. Tool integration remains CLI-based, blocking process work stays in worker threads, scrcpy retains its environment and adb policies, and streams retain their existing first-result/error/cancellation/shutdown semantics. The shared runner owns OS/process mechanics and sanitized error translation; adapters own tool-specific parsing and policy, and API alone maps errors to HTTP.

## Alternatives Considered

### Alternative 1: Keep the current routers/tools layout
- **Pros**: Minimal immediate movement and no added interfaces.
- **Cons**: HTTP, process mechanics, and action orchestration remain coupled; future actions have no shared inner boundary.
- **Why not**: Does not provide the independent application testing and extension structure requested by the owner.

### Alternative 2: Convert every current action to a use case and port immediately
- **Pros**: A uniform architecture at the end of one migration.
- **Cons**: Expands the refactor into health orchestration, device discovery, stream lifecycles, and the temporary POC action, increasing regression exposure.
- **Why not**: The owner selected the smaller migration with only the version action converted now.

### Alternative 3: Adopt strict framework-free entities and a DI/repository framework
- **Pros**: More formal separation and standardized infrastructure abstractions.
- **Cons**: Adds translation, dependencies, and speculative persistence contracts before there is a repository feature.
- **Why not**: Conflicts with the requested pragmatic allowances for Pydantic, thin actions, and manual composition.

## Consequences

### Positive
- Application behavior can be exercised directly with a small fake implementing a domain Protocol.
- New actions have explicit locations and dependency rules, while process safety and failure translation have a shared infrastructure home.
- Existing callers retain the same API contract, and documented Python command/model imports remain available through thin compatibility re-exports.
- Future features have inert extension points without creating premature HTTP or persistence contracts.

### Negative
- A simple version lookup gains a result type, Protocol, use case, adapter, and explicit wiring.
- The migrated non-version actions remain less isolated until their own feature work deliberately moves them through use cases and ports.
- Internal import paths, test patch targets, and architecture documentation must move together; the documented compatibility shims need maintenance.

### Risks
- **Temporary compatibility paths spread**: name the exact existing handlers in `descpy-api/ARCHITECTURE.md`, enforce inner-layer imports, and require new actions to use the new boundary.
- **Extracting process mechanics changes behavior**: retain executable-backed timeout, environment, flags, tracker, and real-server shutdown tests, and compare the HTTP/OpenAPI contract before and after the move.
- **Wiring creates work at import/startup**: keep providers lazy, preserve settings dependency overrides, and do not discover tools, create processes, or open a database merely to compose the app.
