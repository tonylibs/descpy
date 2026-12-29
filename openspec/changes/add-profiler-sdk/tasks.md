## 1. Dual-Mode Group Builders and Field-Set Tracking

- [x] 1.1 Update `_GroupBuilder` in `descpy-api/src/descpy_api/domain/scrcpy/profiler/_base.py` to expose `model_cls`, support direct config replacement via `_set(config)`, and preserve accurate `model_fields_set` across `_update`, `_set`, `reset`, and initial config construction (honoring `docs/adr/0010-introduce-grouped-scrcpy-profiler-layer.md`).
- [x] 1.2 Update `ProfilerBuilder` group methods (`display`, `virtual_display`, `camera`, `video`, `audio`, `window`, `device`) in `descpy-api/src/descpy_api/domain/scrcpy/profiler/profiler.py` to accept either the matching `*Config` instance or a `Callable[[SubBuilder], SubBuilder]`, raising `TypeError` naming the group for mismatched configs, unsupported types, or callables returning anything other than the given builder.
- [x] 1.3 Add unit tests in `descpy-api/tests/test_scrcpy_profiler.py` verifying direct `*Config` arguments, mixed `*Config` + functional preset chaining, and `TypeError` rejection for wrong config types and invalid return values.

## 2. Multi-Group Presets and Immutable Profile Merge

- [x] 2.1 Add `Preset = Callable[[ProfilerBuilder], ProfilerBuilder]` and `ProfilerBuilder.apply(*presets)` in `descpy-api/src/descpy_api/domain/scrcpy/profiler/profiler.py`, validating that each preset returns the builder instance it received and raising `TypeError` otherwise.
- [x] 2.2 Implement immutable `Profiler.merge(override: Profiler) -> Profiler` in `descpy-api/src/descpy_api/domain/scrcpy/profiler/profiler.py`, merging explicitly set fields (`model_fields_set`) per group, replacing conflicting capture sources cleanly when `override` sets a different source, and re-validating merged configs (including paired virtual-display dimensions).
- [x] 2.3 Add unit tests in `descpy-api/tests/test_scrcpy_profiler.py` covering multi-group `.apply(*presets)`, bad preset return values, partial group merge preserving unset defaults, explicit `None` field clearing, builder-built and JSON-loaded overrides, cross-source replacement, invalid paired virtual-display merges, and immutability of inputs.

## 3. Capture-Source Mode Factories and Source Clearing

- [x] 3.1 Add `Profiler.for_display(...)`, `Profiler.for_virtual_display(...)`, and `Profiler.for_camera(...)` classmethods returning preconfigured `ProfilerBuilder` instances, and add `ProfilerBuilder.clear_source()` in `descpy-api/src/descpy_api/domain/scrcpy/profiler/profiler.py`.
- [x] 3.2 Add unit tests in `descpy-api/tests/test_scrcpy_profiler.py` covering all three mode factories (including default/empty arguments and chaining), `clear_source()` switching between capture sources while preserving other groups, and no-op behavior when no capture source is set.

## 4. Immutable Compiler Pipeline

- [x] 4.1 Add `OptionsPipeline` (implementing `OptionsCompiler`) with `OptionsPipeline.empty()`, `OptionsPipeline.default()`, `.use(step)` (accepting `OptionsDecorator` subclasses or compiler factories), and `.hook(fn)` in `descpy-api/src/descpy_api/domain/scrcpy/profiler/` and export `OptionsPipeline` and `Preset` from `descpy_api/domain/scrcpy/profiler/__init__.py` while keeping `OptionsCompiler`, `OptionsDecorator`, `GroupOptionsDecorator`, `build_options_compiler()`, and `DEFAULT_OPTIONS_COMPILER` unchanged.
- [x] 4.2 Add unit tests in `descpy-api/tests/test_scrcpy_profiler.py` covering `OptionsPipeline.default()`, `OptionsPipeline.empty()`, `.use(...)` with decorator classes and factories (such as `StartAppDecorator`), `.hook(...)` overrides, outermost-last execution order, pipeline immutability, invalid step rejection (`TypeError`), and `ScrcpyOptions` validation failure on invalid hook output.

## 5. Curated In-Repo SDK Facade and Architecture Boundary

- [x] 5.1 Add `descpy-api/src/descpy_api/py.typed` and create `descpy-api/src/descpy_api/sdk/__init__.py` re-exporting the curated Profiler SDK surface (`Profiler`, `ProfilerBuilder`, `Preset`, all seven `*Config` and `*Builder` classes, `GroupName`, `WindowMode`, `OptionsCompiler`, `BaseOptionsCompiler`, `OptionsDecorator`, `GroupOptionsDecorator`, `OptionsPipeline`, `DEFAULT_OPTIONS_COMPILER`, `build_options_compiler`, `ScrcpyOptions`, `build_scrcpy_args`, `build_scrcpy_command`, `format_scrcpy_command`).
- [x] 5.2 Update `descpy-api/tests/test_architecture.py` to treat `descpy_api.sdk` as an external facade alongside `descpy_api.tools` (per `docs/adr/0006-organize-sidecar-with-inward-layer-boundaries.md`), rejecting imports of `descpy_api.sdk` from any runtime layer (`domain`, `application`, `infrastructure`, `api`, `main.py`) while allowing `sdk/` to re-export from `domain/` and `infrastructure/`.
- [x] 5.3 Add tests in `descpy-api/tests/test_sdk_facade.py` verifying zero side effects on import/use (no process launch, binary lookup, storage, or HTTP app), symbol identity between `descpy_api.sdk.__all__` and canonical modules, `py.typed` presence, and backward compatibility of `descpy_api.tools.*` shims.

## 6. Optional Internal Cleanup, Documentation, and Verification

- [x] 6.1 Optionally simplify internal `Profiler` call sites (`domain/mirror/entities.py`, `domain/dex/entities.py`, `domain/camera/entities.py`, `domain/apps/options.py`, `domain/templates/entities.py`) using the new ergonomic APIs while preserving identical compiled `ScrcpyOptions` verified by existing domain tests.
- [x] 6.2 Update `descpy-api/ARCHITECTURE.md`, `descpy-api/README.md`, and `AGENTS.md` to document the new `Profiler` SDK capabilities and the `descpy_api.sdk` import surface.
- [x] 6.3 Run `descpy-api` quality gates (`uv run ruff check src tests`, `uv run ruff format --check src tests`, `uv run pytest`) and verify all tests pass.
- [x] 6.4 Run `openspec validate add-profiler-sdk --type change --strict` before archiving the change.
