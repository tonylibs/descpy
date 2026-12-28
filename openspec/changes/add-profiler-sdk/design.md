## Context

Per [ADR-0010](../../../docs/adr/0010-introduce-grouped-scrcpy-profiler-layer.md), `descpy_api/domain/scrcpy/profiler/` separates three responsibilities across seven option groups (`display`, `virtual_display`, `camera`, `video`, `audio`, `window`, `device`): immutable Pydantic `*Config` models, standalone fluent `*Builder` classes owned by `ProfilerBuilder`, and an `OptionsCompiler` / `OptionsDecorator` chain compiling into validated `ScrcpyOptions`.

Existing in-force ADRs reviewed from `docs/adr/` (highest number `0016`; `0008` superseded by `0009`; `0014` proposed and not in force):
- **ADR-0001**: `descpy-api` serves both the Flutter GUI and non-GUI Python/agent callers; scrcpy is invoked strictly via the bundled CLI, never raw protocol or unvalidated CLI passthrough.
- **ADR-0006**: `domain/`, `application/`, `infrastructure/`, and `api/` enforce strict inward imports (`tests/test_architecture.py`), with `descpy_api.tools` exempted as an external-caller shim that runtime layers may not import.
- **ADR-0009**: Mirror, Dex, and Camera remain dedicated built-in features with explicit settings, tables, and endpoints.
- **ADR-0010**: `Profiler` is pure, device-independent, JSON-serializable, and separates data (`*Config`), construction (`*Builder`), and compilation (`*OptionsDecorator`).

In practice, building and customizing profiles today has four ergonomic friction points:
1. Even single-field group updates require a `lambda` (e.g. `.audio(lambda a: a.enabled(self.audio))`), because group methods only accept callables.
2. Presets only target one sub-builder (`Callable[[VideoBuilder], VideoBuilder]`), and layering an override `Profiler` on top of a base `Profiler` (needed for templates and scripting) has no built-in immutable merge operation.
3. Creating a profile for a specific capture source requires boilerplate (`Profiler.builder().display(lambda d: d.id(0))`), and switching capture sources on `to_builder()` requires knowing which previous source was set to call `.clear(...)`.
4. Customizing compilation (such as adding `start_app` or a policy cap) requires subclassing `OptionsDecorator` and manually wrapping `build_options_compiler()`.

Additionally, external Python callers have no single curated import path for `Profiler` alongside `ScrcpyOptions` and command builders, and the package lacks a `py.typed` marker.

## Goals / Non-Goals

**Goals:**
- Deliver SDK-grade ergonomics for `Profiler` directly inside `descpy-api` across four areas: (a) dual-mode group methods, (b) multi-group presets and immutable merge, (c) capture-source mode factories and `clear_source()`, and (d) an immutable `OptionsPipeline`.
- Expose a single curated, PEP 561 typed facade at `descpy_api.sdk` while keeping runtime layers strictly inward-pointing.
- Preserve 100% backward compatibility with existing `Profiler`, `ProfilerBuilder`, `OptionsCompiler`, `OptionsDecorator`, `descpy_api.tools.*`, and all feature HTTP/DB contracts.

**Non-Goals:**
- Splitting `Profiler` into a separate installable package (e.g., `descpy-profiler`).
- Item (e) from initial exploration: `CompiledProfile` / `compile_profile` wrappers, `Profiler.json_schema()`, SDK-level `SCRCPY_CLI_VERSION` contract helpers, or JSON `schema_version` envelopes (deferred to DESCPY-5 template persistence).
- Process launching, device discovery, HTTP API endpoints, or SQLite persistence inside `Profiler` or `descpy_api.sdk`.
- Changing the safe-subset fields of `Profiler` or weakening strict Pydantic validation.

## Decisions

### 1. Dual-mode group methods on `ProfilerBuilder` (a)

Each group method on `ProfilerBuilder` accepts `GroupConfig | Callable[[GroupBuilder], GroupBuilder]`:
- When passed a `Callable`, it behaves identically to today (invokes `configure(builder)` and raises `TypeError` naming the group if the return value is not `builder`).
- When passed a matching `*Config` instance (checked via `isinstance(value, builder.model_cls)`), it replaces that sub-builder's staged `_config` with `value` directly (via a small internal `_set(config)` method on `_GroupBuilder`).
- When passed anything else (including a `*Config` belonging to another group, or `None`), it raises `TypeError` naming the group.

**Why**: Eliminates `lambda a: a.enabled(False)` boilerplate (`AudioConfig(enabled=False)` is direct, statically typed, and self-documenting) while honoring ADR-0010 Alternative 3—`ProfilerBuilder` still duplicates zero group field signatures.

**Alternatives considered:**
- *Flat keyword arguments (`@overload` kwargs on every group method)*: Duplicates every `*Config` field signature onto `ProfilerBuilder` and drifts whenever a field is added (explicitly rejected in ADR-0010).
- *Passing `None` to clear a group*: Ambiguous with accidental `None` values from callers; explicit `.clear(group)` and `.clear_source()` are safer and clearer.

### 2. Multi-group `Preset` and `model_fields_set`-based `Profiler.merge(override)` (b)

- **`Preset = Callable[[ProfilerBuilder], ProfilerBuilder]`** and **`ProfilerBuilder.apply(*presets)`**: Applies each preset sequentially to `self`. Like `_configure`, if any preset does not return `self`, `apply` raises `TypeError` so dropped return values never fail silently.
- **`Profiler.merge(override: Profiler) -> Profiler`**:
  - Validates `isinstance(override, Profiler)` (raising `TypeError` otherwise).
  - For each non-capture group (`video`, `audio`, `window`, `device`):
    - If `override.<group>` is `None`: keep `self.<group>`.
    - If `self.<group>` is `None`: take `override.<group>`.
    - If both are present: compute `changes = {field: getattr(override_cfg, field) for field in override_cfg.model_fields_set}`, merge `changes` onto `self_cfg.model_dump()`, and validate with `type(self_cfg).model_validate(merged)`.
  - For capture sources (`display`, `virtual_display`, `camera`):
    - Identify `override`'s active capture source (at most one, guaranteed by `Profiler` validation).
    - If `override` has none: preserve `self`'s capture source.
    - If `override` has the same capture source as `self`: field-merge using `model_fields_set` as above (re-validating invariants such as paired `width`/`height` on `VirtualDisplayConfig`).
    - If `override` has a different capture source than `self`: clear `self`'s capture source and take `override`'s capture source wholesale.

**Why `model_fields_set`**: Pydantic models populate default values (e.g. `VideoConfig.enabled = True`, `AudioConfig.duplicate = False`). A naive `model_dump(exclude_none=True)` merge would silently clobber `enabled=False` on `base` whenever `override` only passed `VideoConfig(max_fps=30)`. Using `model_fields_set` works identically for Python-constructed configs and JSON-deserialized configs (`Profiler.from_json`), preserves unset defaults on `base`, and allows explicit `None` in `override` (e.g., `VideoConfig(max_size=None)`) to clear an inherited field.

**Note on builder-built `override` profiles**: `_GroupBuilder._update` currently calls `self._model_cls.model_validate(data)` with a full `model_dump()` when updating an existing staged config, which marks all fields in `model_fields_set` on subsequent edits. To ensure `model_fields_set` stays accurate when an `override` profile is constructed via `Profiler.builder()`, `_GroupBuilder` will track `_fields_set: set[str]` across `_update` calls (and initialize it from `initial.model_fields_set` when initialized with an existing config, reset on `reset()`, and copy from `config.model_fields_set` on `_set(config)`), validating only the tracked fields on construction so `model_fields_set` reflects fields actually configured by the caller rather than untouched defaults.

**Alternatives considered:**
- *Group-level replacement only (no field-level merge)*: Forces callers overriding one field (e.g. `window.title` or `video.max_fps`) to restate every other field in that group.
- *Raising `ValidationError` when `self` and `override` have different capture sources*: Makes overriding a base display profile into a virtual-display profile cumbersome; replacement matches standard override semantics.

### 3. Capture-source mode factories and `clear_source()` (c)

- Add classmethods on `Profiler` returning `ProfilerBuilder`, focused on source identity and sizing arguments (leaving optional policy tuning to chained group methods so untouched defaults do not pollute `model_fields_set`):
  - `Profiler.for_display(id: int = 0) -> ProfilerBuilder`
  - `Profiler.for_virtual_display(width: int | None = None, height: int | None = None, dpi: int | None = None) -> ProfilerBuilder` (constructs `VirtualDisplayConfig` with only the supplied non-`None` arguments, or an empty `VirtualDisplayConfig()` for default size)
  - `Profiler.for_camera(facing: CameraFacing | None = None, aspect_ratio: CameraAR | None = None) -> ProfilerBuilder` (constructs `CameraConfig` with only the supplied non-`None` arguments, or an empty `CameraConfig()`)
- Add `ProfilerBuilder.clear_source() -> Self`: iterates `_CAPTURE_SOURCES` (`display`, `virtual_display`, `camera`) and calls `.reset()` on each.

**Why keep `.display()` / `.virtual_display()` / `.camera()` strict on `ProfilerBuilder`**: Existing specs and tests verify that setting two capture sources on a builder without clearing fails at `build()`, catching accidental misconfiguration. `clear_source()` makes intentional source switching a single self-documenting call without weakening mutual-exclusivity checks.

### 4. Immutable `OptionsPipeline` (d)

Add `OptionsPipeline` in `domain/scrcpy/profiler/_base.py` (with `OptionsPipeline.default()` wired in `profiler.py` or a factory referencing `build_options_compiler()`):
- Implements `OptionsCompiler` (`compile(self, profiler: Profiler, options: dict[str, Any]) -> dict[str, Any]`).
- Holds a single immutable `_compiler: OptionsCompiler` delegate.
- Constructors:
  - `OptionsPipeline(compiler: OptionsCompiler)` (wraps any existing `OptionsCompiler`)
  - `OptionsPipeline.default() -> OptionsPipeline` (wraps `DEFAULT_OPTIONS_COMPILER`)
  - `OptionsPipeline.empty() -> OptionsPipeline` (wraps `BaseOptionsCompiler()`)
- Immutable chaining methods:
  - `.use(step: type[OptionsDecorator] | Callable[[OptionsCompiler], OptionsCompiler]) -> OptionsPipeline`:
    - Wraps `self._compiler` by calling `step(self._compiler)` (which works uniformly for both `OptionsDecorator` subclasses whose `__init__(self, delegate)` takes one `OptionsCompiler`, and factory lambdas like `lambda c: StartAppDecorator(c, package)`).
    - Validates that the returned object has a callable `compile` attribute (raising `TypeError` otherwise) and returns a new `OptionsPipeline`.
  - `.hook(fn: Callable[[Profiler, dict[str, Any]], None]) -> OptionsPipeline`:
    - Wraps `self._compiler` in a small internal `_HookDecorator(self._compiler, fn)` subclass of `OptionsDecorator` and returns a new `OptionsPipeline`.

**Why**: Zero breaking changes to `OptionsCompiler`, `OptionsDecorator`, or `GroupOptionsDecorator`; eliminates boilerplate subclasses for simple overrides/policies; immutability guarantees `OptionsPipeline.default()` or shared base pipelines cannot be corrupted by one call site.

### 5. Curated in-repo facade `descpy_api.sdk` + `py.typed`

- Create `src/descpy_api/sdk/__init__.py` re-exporting:
  - Profiler domain symbols (`Profiler`, `ProfilerBuilder`, `Preset`, `GroupName`, all 7 `*Config` and `*Builder` classes, `OptionsCompiler`, `BaseOptionsCompiler`, `OptionsDecorator`, `GroupOptionsDecorator`, `OptionsPipeline`, `DEFAULT_OPTIONS_COMPILER`, `build_options_compiler`, `WindowMode`).
  - Low-level option model and pure command helpers (`ScrcpyOptions`, `build_scrcpy_args`, `build_scrcpy_command`, `format_scrcpy_command`).
- Add empty `src/descpy_api/py.typed` so downstream static type checkers recognize inline annotations.
- Update `tests/test_architecture.py`:
  - Add `f"{PACKAGE}.sdk"` to `SHIMS` (or `PUBLIC_FACADES`) and skip `sdk` in `find_violations` exactly like `tools`, while asserting that runtime layers (`domain/`, `application/`, `infrastructure/`, `api/`, `main.py`) fail the boundary check if they import `descpy_api.sdk`.
- Keep `descpy_api.tools.scrcpy_options` and `descpy_api.tools.scrcpy_command` untouched for existing README callers.

**Why not move `format_scrcpy_command` into `domain/`**: `format_scrcpy_command` uses `subprocess.list2cmdline`, and `tests/test_architecture.py` explicitly forbids `domain/` from importing `subprocess`. Putting the unified facade in `descpy_api.sdk` keeps `domain/` strictly pure while still offering external Python callers one import path.

## Risks / Trade-offs

- **Tracking `model_fields_set` inside `_GroupBuilder` could diverge from Pydantic validation** -> Keep `_GroupBuilder` passing only the tracked fields dict `{k: v for k, v in data.items() if k in self._fields_set}` to `model_validate`, so Pydantic itself computes `model_fields_set` naturally without touching private Pydantic internals. Add unit tests verifying `Profiler.builder()` + `merge()` behavior on both defaults and explicit overrides.
- **Internal features (`MirrorSettings`, `DexSettings`, `CameraSettings`, `app_options`) could accidentally import `descpy_api.sdk`** -> `tests/test_architecture.py` enforces that no runtime layer imports `descpy_api.sdk`.
- **Two external import paths (`descpy_api.sdk` and `descpy_api.tools`)** -> Document `descpy_api.sdk` in `descpy-api/README.md` as the primary Python SDK entry point for `Profiler` and command building, while keeping `descpy_api.tools.*` documented as stable low-level compatibility shims.
- **Overlap with unarchived `add-camera-feature` change** -> This design builds on the 7-group `Profiler` already present in `src/descpy_api/domain/scrcpy/profiler/` and avoids modifying any spec requirement touched by `add-camera-feature`.

## Migration Plan

No database migration, HTTP schema change, or Flutter update is required. All changes are additive and backward-compatible within `descpy-api`. Rollback is a straightforward revert of the commit(s). Existing internal callers (`MirrorSettings.to_profiler`, `DexSettings.to_profiler`, `CameraSettings.to_profiler`, `DEFAULT_TEMPLATE`, `app_options`) may optionally adopt the cleaner builder/pipeline helpers while keeping identical compiled `ScrcpyOptions` verified by existing domain tests.

## Open Questions

None.

No in-force ADR needs to be revisited or superseded: this design strictly extends [ADR-0010](../../../docs/adr/0010-introduce-grouped-scrcpy-profiler-layer.md) while keeping its data/builder/decorator separation and zero-duplication builder rule intact, and follows the external-facade boundary established under [ADR-0006](../../../docs/adr/0006-organize-sidecar-with-inward-layer-boundaries.md).
