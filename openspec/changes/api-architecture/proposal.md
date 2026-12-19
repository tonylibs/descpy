## Why

The sidecar's routers currently combine HTTP handling with binary discovery and tool calls. Establishing a small set of inward-facing boundaries now gives future templates and sessions a consistent home and makes application behavior testable without FastAPI, external binaries, or a phone.

## What Changes

- Organize `descpy-api/src/descpy_api/` into `domain/`, `application/`, `infrastructure/`, and `api/`, keeping `main.py` as the composition root.
- Move existing implementations into the new layout. Route `GET /scrcpy/version` through one application use case and a domain Protocol, implemented by a scrcpy adapter.
- Put binary resolution and safe process execution/error translation behind `infrastructure/core/ProcessRunner`. Reuse the current worker-thread, launch, and streaming mechanisms rather than replacing their behavior.
- Reserve a side-effect-free `SqliteBase` extension point and templates, sessions, devices, and events packages. Register empty future routers without introducing endpoints, persistence, or other features. Preserve the existing devices and device-events implementations.
- Keep health, device listing, device events, and the temporary mirror action as migrated compatibility paths. They do not gain application use cases or service ports in this change; newly implemented actions use the new boundaries.
- Add a fake-backed version use-case test, meaningful dependency-boundary checks, and short `descpy-api/ARCHITECTURE.md` guidance. Preserve existing process, HTTP, SSE, settings-override, and Docker checks.
- Allow Pydantic domain validation, ordinary constructor injection, and thin use cases. Add no DI container, database dependency, or scrcpy SDK.

## Capabilities

### New Capabilities

- `api-architecture`: Layer boundaries, independently testable version action, shared infrastructure foundations, inert feature wiring, and compatibility obligations for the structural migration.

### Modified Capabilities

None. The HTTP behavior described by `bundled-tools`, `app-health`, and `devices`, and the Python behavior described by `scrcpy-settings`, remain unchanged. The implemented SSE behavior in the in-flight `auto-refresh-devices` change and ADR-0005 must also be preserved; this change does not duplicate or archive that delta.

## Impact

- Python module paths, dependency wiring, test imports/patch targets, and architecture documentation change. Existing documented Python command-building imports should remain available through thin compatibility re-exports so the restructure does not break callers.
- The FastAPI request/response shapes, status codes, error sanitization, origin/host protections, operation metadata, manifest authority, configuration prefix, and app entry point remain compatible. No Flutter changes are needed because the wire contract does not change.
- `Dockerfile`, the Python package build, and the existing development command continue using `src/descpy_api/main.py`. The pinned scrcpy release and dependency lock remain unchanged unless packaging requires a separately justified adjustment.
- One new proposed ADR will record the durable layer rule and the bounded migration exception, using `docs/adr/template.md`. ADR-0001 through ADR-0005 remain in force.
