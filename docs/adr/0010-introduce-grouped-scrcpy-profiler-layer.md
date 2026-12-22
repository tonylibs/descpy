# ADR-0010: Introduce a grouped scrcpy Profiler layer between feature settings and ScrcpyOptions

**Date**: 2026-12-21
**Status**: accepted
**Deciders**: TonyVu

## Context

Per [ADR-0009](0009-model-mirror-and-dex-as-dedicated-features.md), built-in features (`MirrorSettings` and `DexSettings`) map directly to the flat 112-flag `ScrcpyOptions` model by assembling untyped `dict[str, object]` payloads of raw scrcpy CLI flag names (`"no_audio"`, `"always_on_top"`, `"fullscreen"`, `"no_vd_destroy_content"`, `"video_bit_rate"`, etc.) and calling `ScrcpyOptions.model_validate(kwargs)`.

As more application use cases and user-saved templates (DESCPY-5) are planned, this direct mapping creates three problems:
- Shared flag translation rules (such as `WindowMode` → `always_on_top`/`fullscreen` and `audio: bool` → `no_audio`) are duplicated across every feature.
- Feature entities and use cases are coupled directly to raw scrcpy CLI flag names and stringly-typed dictionaries rather than domain concepts (display, virtual display, video, audio, window, device).
- There is no device-independent, safe, serializable intermediate configuration that any application use case can compose, override at runtime, or persist to SQLite as a reusable template without exposing dangerous CLI flags (`--record`, `--push-target`, `--v4l2-sink`, etc. per [ADR-0001](0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md)).

## Decision

Introduce a grouped domain layer under `descpy_api/domain/scrcpy/profiler/` sitting between feature settings / future templates and `ScrcpyOptions`, split into three explicit responsibilities per option group (`display`, `virtual_display`, `video`, `audio`, `window`, `device`):

1. **Pure domain data (`Profiler` and `*Config`)**: `Profiler` is a frozen, strict, JSON-serializable Pydantic model holding optional group configs (`DisplayConfig`, `VirtualDisplayConfig`, `VideoConfig`, `AudioConfig`, `WindowConfig`, `DeviceConfig`). It carries no `serial` (device targeting is supplied at launch time), enforces group invariants (such as mutual exclusivity between physical `display` and `virtual_display`), uses positive domain semantics instead of inverted `--no-*` flags, and excludes side-effecting CLI flags so it is safe to store and expose as a template.
2. **Parent builder with functional sub-builders (`ProfilerBuilder` and `*Builder`)**: `ProfilerBuilder` owns one standalone sub-builder per group and configures each via functional inputs (`Callable[[SubBuilder], SubBuilder]`), allowing both inline lambdas and reusable preset functions without `.done()` boilerplate, circular parent references, or duplicated parameter lists on the parent builder.
3. **Decorator chain for `ScrcpyOptions` compilation (`OptionsDecorator`)**: Each group provides an `OptionsDecorator` implementing `OptionsCompiler` that adds its group's scrcpy options to the mapping produced by the compiler it wraps, starting from `BaseOptionsCompiler`. The outermost decorator runs last, so a policy guard that wraps the default chain sees and can change what every group has set. `Profiler.to_scrcpy_options` validates the final mapping with `ScrcpyOptions.model_validate`. Operating on `(profiler, options)` ensures that a `Profiler` deserialized from future SQLite template JSON compiles through the exact same path as a freshly built `Profiler`.
4. **Feature integration**: `MirrorSettings` and `DexSettings` translate into `Profiler` (`to_profiler()`) using `Profiler.builder()` instead of constructing `ScrcpyOptions` dicts directly. Application use cases (`RunMirror`, `RunDex`, and future template/session use cases) compile `profiler.to_scrcpy_options(serial)` before invoking `ScrcpyLauncher`.

## Alternatives Considered

### Alternative 1: Keep direct `FeatureSettings` → `ScrcpyOptions` dict mapping
- **Pros**: No extra package or intermediate types while only Mirror and Dex exist.
- **Cons**: Continues duplicating scrcpy flag translation across features, keeps untyped flag dictionaries in feature entities, and leaves no unified domain model for user templates or ad-hoc launch use cases.
- **Why not**: Templates and additional launch modes need a single safe, composable, serializable launch profile decoupled from raw scrcpy flags.

### Alternative 2: Apply scrcpy option setters inside sub-builders or directly on `*Config` models
- **Pros**: Fewer classes per group (no separate `*OptionsDecorator` class).
- **Cons**: Applying setters inside sub-builders breaks compilation for `Profiler` instances loaded from stored template JSON (which bypass builders). Putting scrcpy flag mapping directly on `*Config` mixes pure serializable domain data with CLI compilation logic and makes it harder to layer cross-cutting compilation concerns (such as policy guards or device-specific adjustments).
- **Why not**: Separating `*Config` (data), `*Builder` (construction), and `*OptionsDecorator` (CLI option compilation) keeps each class single-purpose while co-locating them per group module.

### Alternative 3: Flat keyword-argument parent builder or `.done()` nested sub-builders
- **Pros**: Keyword-only methods avoid `lambda` syntax for single-field groups; `.done()` sub-builders avoid lambdas altogether.
- **Cons**: Flat keyword arguments on `ProfilerBuilder` duplicate every sub-builder's parameters on the parent class and grow unwieldy as options expand. Nested `.done()` sub-builders add chaining boilerplate and require back-references from every sub-builder to the parent.
- **Why not**: Functional inputs (`Callable[[SubBuilder], SubBuilder]`) keep `ProfilerBuilder` thin, sub-builders standalone, and reusable group presets (such as Mirror quality presets) directly composable.

## Consequences

### Positive
- Every scrcpy flag translation lives in one place per group (`*OptionsDecorator`), eliminating duplication across Mirror, Dex, and future features.
- Feature entities (`MirrorSettings`, `DexSettings`) no longer depend on `ScrcpyOptions` or raw CLI flag names.
- `Profiler` provides a device-independent, JSON-serializable, safe foundation for future user templates (DESCPY-5) and runtime overrides (`profiler.to_builder()...`).
- Layer boundaries from [ADR-0006](0006-organize-sidecar-with-inward-layer-boundaries.md) and the external HTTP/DB/Flutter contracts from [ADR-0009](0009-model-mirror-and-dex-as-dedicated-features.md) remain completely unchanged.

### Negative
- Introduces a new `domain/scrcpy/profiler/` subpackage with three classes per group (`*Config`, `*Builder`, `*OptionsDecorator`), increasing structural ceremony for simple groups.
- Single-field builder calls (e.g. `.audio(lambda a: a.enabled(self.audio))`) are slightly more verbose than plain keyword arguments.

### Risks
- **Presets that mix**: Builder calls add up, so applying one preset after another keeps values that the second does not set. Mitigate by having each preset set every option it is responsible for, as `_QUALITY_PRESETS` does.
- **Stored template JSON evolution**: Future changes to `*Config` fields could break deserialization of saved templates once SQLite template storage is added. Mitigate by adding schema versioning and per-field fallback when implementing template persistence (DESCPY-5).
- **Validation drift from `ScrcpyOptions`**: Group configs could accept values that `ScrcpyOptions` rejects. Mitigate by reusing annotated value types directly from `domain/scrcpy/options.py` (`U16`, `NonNegI32`, `BitRate`, `NonNegFloat32`, etc.) and always validating compiled output through `ScrcpyOptions.model_validate`.
