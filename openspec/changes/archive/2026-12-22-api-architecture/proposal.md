## Why

The original layer migration separates HTTP handling from tool calls and gives future templates and sessions a consistent home. With those layers and dedicated Mirror/Dex features now implemented, a grouped, device-independent `Profiler` is needed to remove duplicated CLI flag translation and provide a validated, serializable configuration for future templates.

## What Changes

### Original layer migration (implemented)

- Organize `descpy-api/src/descpy_api/` into `domain/`, `application/`, `infrastructure/`, and `api/`, keeping `main.py` as the composition root.
- Move existing implementations into the new layout. Route `GET /scrcpy/version` through one application use case and a domain Protocol, implemented by a scrcpy adapter.
- Put binary resolution and safe process execution/error translation behind `infrastructure/core/ProcessRunner`. Reuse the current worker-thread, launch, and streaming mechanisms rather than replacing their behavior.
- Reserve a side-effect-free `SqliteBase` extension point and templates, sessions, devices, and events packages. Register empty future routers without introducing endpoints, persistence, or other features. Preserve the existing devices and device-events implementations.
- Keep health, device listing, device events, and the temporary mirror action as migrated compatibility paths. They do not gain application use cases or service ports in this change; newly implemented actions use the new boundaries.
- Add a fake-backed version use-case test, meaningful dependency-boundary checks, and short `descpy-api/ARCHITECTURE.md` guidance. Preserve existing process, HTTP, SSE, settings-override, and Docker checks.
- Allow Pydantic domain validation, ordinary constructor injection, and thin use cases. Add no DI container, database dependency, or scrcpy SDK.

### Profiler extension

- Extend the implemented architecture with ADR-0010's `domain/scrcpy/profiler/`: frozen, strict group configs; a parent builder with standalone functional sub-builders; and a per-group decorator chain compiling to the existing `ScrcpyOptions`.
- Cover physical display, virtual display, video, audio, window, and device settings through an explicit safe subset. Keep device serials outside stored configuration and bind them at compilation. Support JSON round-trips and independent runtime edits without adding template storage or endpoints.
- Replace `MirrorSettings.to_scrcpy_options(serial)` and `DexSettings.to_scrcpy_options(serial)` with `to_profiler()`. Existing `RunMirror` and `RunDex` compile for the target serial before invoking `ScrcpyLauncher`, preserving flags and launch/save behavior. **BREAKING (internal Python methods)**: callers of those settings methods must use `settings.to_profiler().to_scrcpy_options(serial)`; the documented low-level options/command helpers remain compatible.
- Preserve the original migration's completed task history. New work targets the current dedicated Mirror/Dex implementation from ADR-0009 and the existing lazy SQLite implementation from ADR-0007; it does not restore the temporary POC route or the inert storage marker.

## Capabilities

### New Capabilities

- `api-architecture`: Layer boundaries, independently testable actions, shared infrastructure foundations, compatibility obligations for the structural migration, and the separation of Profiler data, construction, compilation, and feature integration.

### Modified Capabilities

- `scrcpy-settings`: Add the grouped Python Profiler interface, validation, builder/editing semantics, deterministic compilation, and JSON serialization requirements alongside the existing 112-option low-level contract.

The HTTP behavior described by `bundled-tools`, `app-health`, and `devices` remains unchanged. Preserve the implemented behavior and deltas in `auto-refresh-devices`, `sqlite-storage`, and `mirror-and-dex-features`; this change does not duplicate or archive those changes or alter the Mirror/Dex HTTP, database, or Flutter contracts.

## Impact

- Python module paths, dependency wiring, test imports/patch targets, and architecture documentation change. Existing documented Python command-building imports should remain available through thin compatibility re-exports so the restructure does not break callers.
- The FastAPI request/response shapes, status codes, error sanitization, origin/host protections, operation metadata, manifest authority, configuration prefix, and app entry point remain compatible. No Flutter changes are needed because the wire contract does not change.
- `Dockerfile`, the Python package build, and the existing development command continue using `src/descpy_api/main.py`. The pinned scrcpy release and dependency lock remain unchanged unless packaging requires a separately justified adjustment.
- The original migration is recorded in accepted ADR-0006. The extension follows the accepted [ADR-0010](../../../docs/adr/0010-introduce-grouped-scrcpy-profiler-layer.md) and the supplied implementation plan at `C:\Users\Admin\.gemini\antigravity-cli\brain\72517e04-fe97-477b-9fc5-6f5adbe3a234\implementation_plan.md`. This proposal captures the plan's requirements and approach in repository artifacts so implementation does not depend on that external file.
- No new runtime dependency, database migration, template CRUD, session supervision, raw-flag HTTP input, or Flutter change is introduced by the Profiler extension. ADR-0001 through ADR-0007 and ADR-0009 remain applicable; ADR-0008 was superseded by ADR-0009. ADR-0010 refines ADR-0009's direct internal mapping while retaining its dedicated features and external contracts.
