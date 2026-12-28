## Why

The grouped scrcpy `Profiler` introduced in ADR-0010 already separates pure configuration, construction, and compilation, but using it from internal features, scripts, or AI agents still requires repetitive single-field `lambda` callbacks, manual clearing of conflicting capture sources, subclassing `OptionsDecorator` for small compilation overrides, and importing from internal domain paths. Turning `Profiler` into a cohesive in-repo SDK within `descpy-api` delivers ergonomic profile construction, multi-group composition, and pipeline compilation without splitting out a separate Python package or breaking inward layer boundaries.

## What Changes

- **Dual-mode group builders (a)**: Allow every group method on `ProfilerBuilder` (`display`, `virtual_display`, `camera`, `video`, `audio`, `window`, `device`) to accept either a typed `*Config` instance or a functional `Callable[[SubBuilder], SubBuilder]`, eliminating single-field `lambda` boilerplate while preserving backward compatibility with functional sub-builders and without duplicating group parameters on `ProfilerBuilder`.
- **Multi-group presets and immutable composition (b)**:
  - Introduce a typed `Preset = Callable[[ProfilerBuilder], ProfilerBuilder]` alias and `ProfilerBuilder.apply(*presets)` so callers can compose reusable presets that span multiple groups.
  - Add immutable `Profiler.merge(override)` to layer an override `Profiler` onto a base `Profiler`, merging only explicitly set fields (`model_fields_set`) per group and cleanly replacing a conflicting capture source when `override` specifies a different one.
- **Mode factories and safe capture-source switching (c)**:
  - Add convenience entry-point factories on `Profiler` (`for_display(...)`, `for_virtual_display(...)`, `for_camera(...)`) returning a preconfigured `ProfilerBuilder`.
  - Add `ProfilerBuilder.clear_source()` to clear whichever capture source (`display`, `virtual_display`, or `camera`) is currently set without touching other groups, while keeping strict mutual-exclusivity validation on `build()`.
- **Composable compiler pipeline (d)**:
  - Introduce an immutable, chainable `OptionsPipeline` implementing `OptionsCompiler` with `OptionsPipeline.default()`, `OptionsPipeline.empty()`, `.use(...)` (decorator class or factory), and `.hook(fn)` (functional transform/policy guard) so callers can customize compilation without mandatory `OptionsDecorator` subclassing.
  - Keep `OptionsCompiler`, `OptionsDecorator`, `GroupOptionsDecorator`, `build_options_compiler()`, and `DEFAULT_OPTIONS_COMPILER` fully intact and backward-compatible.
- **In-repo typed SDK facade**:
  - Expose a single curated public import surface at `descpy_api.sdk` and add `src/descpy_api/py.typed` so external Python callers (scripts, automation, AI agents) can import `Profiler`, configs, builders, presets, `OptionsPipeline`, `ScrcpyOptions`, and existing command-building helpers from one place without coupling to internal layer paths.
  - Keep `descpy_api.sdk` inside `descpy-api` (no separate package split) and enforce in the architecture boundary check that runtime layers (`domain`, `application`, `infrastructure`, `api`) continue importing canonical internal modules rather than `descpy_api.sdk`.

Out of scope:
- Splitting `Profiler` into a standalone installable package (e.g., `descpy-profiler`).
- Item (e) from earlier exploration: `CompiledProfile` / `compile_profile` wrappers, `Profiler.json_schema()`, `SCRCPY_CLI_VERSION` SDK versioning contracts, and JSON `schema_version` envelopes (deferred to template persistence / DESCPY-5).
- Adding process launching, device discovery, HTTP endpoints, or SQLite storage to `Profiler` or `descpy_api.sdk`.
- Removing or breaking `descpy_api.tools.*` compatibility shims or existing built-in feature HTTP/DB contracts.

## Capabilities

### New Capabilities

None. This change extends existing scrcpy settings and sidecar architecture capabilities.

### Modified Capabilities

- `scrcpy-settings`: Extend `Profiler` and `ProfilerBuilder` with `*Config` arguments on group methods, multi-group `.apply(*presets)`, immutable `Profiler.merge(override)`, capture-source factories (`for_display`, `for_virtual_display`, `for_camera`), `.clear_source()`, `OptionsPipeline`, and the curated `descpy_api.sdk` facade.
- `api-architecture`: Recognize `descpy_api.sdk` as a curated external Python facade excluded from runtime-layer imports (alongside `descpy_api.tools`) and allow `OptionsPipeline` as an immutable composition wrapper over the `OptionsCompiler` decorator chain.

## Impact

- **Sidecar (`descpy-api`)**:
  - `src/descpy_api/domain/scrcpy/profiler/`: updates to `_base.py`, `profiler.py`, and `__init__.py` (adding `Preset`, `OptionsPipeline`, `Profiler.merge`, mode factories, `clear_source`, dual-mode group methods).
  - `src/descpy_api/sdk/__init__.py` and `src/descpy_api/py.typed`: new public facade module and PEP 561 typing marker.
  - Optional ergonomic cleanup of internal callers (`domain/mirror/entities.py`, `domain/dex/entities.py`, `domain/camera/entities.py`, `domain/apps/options.py`, `domain/templates/entities.py`) where beneficial while preserving identical compiled `ScrcpyOptions`.
  - `tests/test_scrcpy_profiler.py`, `tests/test_architecture.py`, and new SDK facade tests.
- **Flutter (`descpy-app`)**: No changes; HTTP and DB contracts remain unchanged.
- **Dependencies**: None.
- **Docs**: `descpy-api/ARCHITECTURE.md`, `descpy-api/README.md`, and `AGENTS.md`.
- **Overlap**: `add-camera-feature` (implemented in code, pending archive) adds the `camera` group and `video.orientation` to `scrcpy-settings` and `api-architecture`; this proposal builds cleanly on the 7-group Profiler and avoids modifying requirements touched by `add-camera-feature`.
