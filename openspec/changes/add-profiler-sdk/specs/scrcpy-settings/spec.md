## ADDED Requirements

### Requirement: Apply multi-group presets through ProfilerBuilder

The Profiler layer SHALL expose `Preset = Callable[[ProfilerBuilder], ProfilerBuilder]` and `ProfilerBuilder.apply(*presets)` to apply reusable multi-group presets in order. Each preset SHALL receive and return the same `ProfilerBuilder` instance; returning anything else SHALL raise `TypeError`.

#### Scenario: Multi-group presets apply in order
- **GIVEN** a `low_bandwidth` preset configuring `video` and `audio` and a `floating_window` preset configuring `window` and `device`
- **WHEN** a caller runs `Profiler.builder().apply(low_bandwidth, floating_window).build()`
- **THEN** the built Profiler contains the configured groups from both presets in application order

#### Scenario: A preset returns something other than the given builder
- **WHEN** a caller passes a preset to `apply(...)` that returns `None` or a different builder instance
- **THEN** `apply(...)` raises `TypeError` instead of silently discarding the change

### Requirement: Merge profiles immutably

`Profiler.merge(override)` SHALL return a new immutable `Profiler` without mutating either input. Absent groups in `override` SHALL keep `self`'s group, and groups present in both SHALL update only explicitly set fields (`model_fields_set`) and re-validate. When `override` sets a different capture source than `self`, it SHALL replace `self`'s capture source cleanly.

#### Scenario: Partial group merge preserves unset fields and defaults
- **GIVEN** a base Profiler with `VideoConfig(max_size=1600, bit_rate="8M", max_fps=60)` and `AudioConfig(enabled=True, codec="opus")`
- **WHEN** the caller merges `Profiler(video=VideoConfig(max_fps=30), audio=AudioConfig(enabled=False))`
- **THEN** the merged Profiler has `VideoConfig(enabled=True, max_size=1600, bit_rate="8M", max_fps=30)` and `AudioConfig(enabled=False, codec="opus")`, and neither original Profiler is mutated

#### Scenario: Explicit None clears a field during merge
- **GIVEN** a base Profiler with `VideoConfig(max_size=1600, bit_rate="8M")`
- **WHEN** the caller merges `Profiler(video=VideoConfig(max_size=None))`
- **THEN** the merged Profiler has `max_size=None` and retains `bit_rate="8M"`

#### Scenario: Merging a different capture source replaces the previous source
- **GIVEN** a base Profiler with `DisplayConfig(id=2)` and `AudioConfig(enabled=False)`
- **WHEN** the caller merges `Profiler(virtual_display=VirtualDisplayConfig(width=1920, height=1080, dpi=160))`
- **THEN** the merged Profiler has `display=None`, the requested `virtual_display`, and retains `AudioConfig(enabled=False)`

#### Scenario: Merging invalid paired virtual-display dimensions fails validation
- **GIVEN** a base Profiler with `VirtualDisplayConfig(width=1920, height=1080, dpi=160)`
- **WHEN** the caller merges a `VirtualDisplayConfig` update that breaks paired dimension invariants (for example clearing only `width` to `None` while `height` remains set)
- **THEN** validation fails before returning a merged Profiler

### Requirement: Start from capture-source mode factories and clear capture sources safely

`Profiler` SHALL provide `for_display(...)`, `for_virtual_display(...)`, and `for_camera(...)` classmethods returning a preconfigured `ProfilerBuilder`. `ProfilerBuilder.clear_source()` SHALL remove whichever of `display`, `virtual_display`, or `camera` is set without altering other groups, returning the builder, and SHALL be a no-op when no source is set.

#### Scenario: Mode factories produce preconfigured builders
- **WHEN** a caller uses `Profiler.for_display(id=2)`, `Profiler.for_virtual_display(width=1920, height=1080, dpi=160)`, `Profiler.for_virtual_display()`, and `Profiler.for_camera(facing="front", aspect_ratio="16:9")` and calls `.build()`
- **THEN** each returns a validated `Profiler` with the corresponding capture source populated and allows chaining other groups before building

#### Scenario: Switch capture source with clear_source
- **GIVEN** a Profiler configured with `display` and `audio`
- **WHEN** the caller runs `profiler.to_builder().clear_source().camera(CameraConfig(facing="back")).build()`
- **THEN** the resulting Profiler contains only the `camera` capture source and retains the original `audio` config, while the original Profiler remains unchanged

### Requirement: Compose compilation steps through an immutable pipeline

The Profiler layer SHALL expose an immutable `OptionsPipeline` implementing `OptionsCompiler`, with `default()` (wrapping the default seven-group chain) and `empty()` (wrapping `BaseOptionsCompiler`). `.use(step)` (decorator class or compiler factory) and `.hook(fn)` SHALL return a new pipeline executing outermost after its delegate, without mutating the original.

#### Scenario: Hook overrides a compiled option without subclassing OptionsDecorator
- **GIVEN** a Profiler with `VideoConfig(max_size=1600)`
- **WHEN** a caller compiles it with `OptionsPipeline.default().hook(lambda p, opts: opts.__setitem__("max_size", 800))`
- **THEN** the compiled `ScrcpyOptions` has `max_size=800` and `OptionsPipeline.default()` continues producing `max_size=1600`

#### Scenario: Pipeline composes decorator classes and factories in outermost-last order
- **GIVEN** a Profiler with `DisplayConfig(id=0)` and `WindowConfig(title="App")`
- **WHEN** a caller builds `OptionsPipeline.default().use(lambda c: StartAppDecorator(c, "com.example.app")).hook(lambda p, opts: opts.__setitem__("stay_awake", True))` and compiles it
- **THEN** the compiled options include `--display-id=0`, `--window-title=App`, `--start-app=com.example.app`, and `--stay-awake`

#### Scenario: Empty pipeline runs only explicitly added steps
- **GIVEN** a Profiler with `DisplayConfig(id=0)` and `AudioConfig(enabled=False)`
- **WHEN** a caller compiles it with `OptionsPipeline.empty().use(DisplayOptionsDecorator)`
- **THEN** the compiled options include `display_id=0` and the serial, and omit `no_audio`

#### Scenario: Invalid option written by a pipeline hook fails validation
- **WHEN** a caller compiles with a hook that sets an unsupported or out-of-range scrcpy option value
- **THEN** `to_scrcpy_options` fails with a Pydantic `ValidationError`

### Requirement: Expose a curated in-repo Python SDK facade

`descpy_api.sdk` SHALL expose a curated public import surface inside `descpy-api` for Profiler models, builders, presets, compiler primitives, `ScrcpyOptions`, and command helpers, paired with a PEP 561 `py.typed` marker. Importing or using it SHALL perform no binary lookup, subprocess launch, HTTP app creation, or storage access, and `descpy_api.tools` shims SHALL remain compatible.

#### Scenario: External Python caller builds and previews a command from descpy_api.sdk
- **GIVEN** no scrcpy binary, adb server, database, or HTTP app is running
- **WHEN** a caller imports `Profiler`, `VideoConfig`, `AudioConfig`, `build_scrcpy_args`, and `format_scrcpy_command` from `descpy_api.sdk`, constructs a profile, and formats a command
- **THEN** the command arguments and preview are produced deterministically with no side effects

#### Scenario: SDK exports reference canonical symbols
- **WHEN** a caller inspects `descpy_api.sdk.__all__`
- **THEN** it exposes `Profiler`, `ProfilerBuilder`, `Preset`, all seven group `*Config` and `*Builder` classes, `GroupName`, `WindowMode`, `OptionsCompiler`, `BaseOptionsCompiler`, `OptionsDecorator`, `GroupOptionsDecorator`, `OptionsPipeline`, `DEFAULT_OPTIONS_COMPILER`, `build_options_compiler`, `ScrcpyOptions`, `build_scrcpy_args`, `build_scrcpy_command`, and `format_scrcpy_command` as identical references to their canonical definitions, and `descpy_api.tools` shims remain unchanged

## MODIFIED Requirements

### Requirement: Construct and edit profiles through functional group builders

`Profiler.builder()` SHALL own standalone group builders configured by a matching `*Config` or a callable receiving and returning that sub-builder, without `.done()`. Invalid arguments or returns SHALL raise `TypeError` naming the group. Sub-builders SHALL expose setters, `reset()`, and `build()`; the parent SHALL expose `build()`, `clear(group)`, `clear_source()`, `apply(*presets)`, and compilation. `to_builder()` SHALL copy state without mutating snapshots.

#### Scenario: Named and inline presets compose
- **WHEN** a caller configures video with a named quality-preset function and audio with a lambda, then builds
- **THEN** both groups contain the requested values and the returned Profiler is immutable

#### Scenario: Direct config instances compose alongside functional presets
- **WHEN** a caller configures display with `DisplayConfig(id=1)`, video with a named quality-preset function, and audio with `AudioConfig(enabled=False)`, then builds
- **THEN** all three groups contain the requested values and the returned Profiler is immutable

#### Scenario: Wrong config type is rejected with a clear error
- **WHEN** a caller passes `AudioConfig(enabled=False)` to `.video(...)` or passes an unsupported argument type
- **THEN** a `TypeError` naming the `video` group is raised immediately

#### Scenario: A callable returns something else
- **WHEN** a group callable returns anything but the builder it was given, such as a new config
- **THEN** an error names the group, and nothing is ignored silently

#### Scenario: One quality preset replaces another
- **GIVEN** a Profiler built with the balanced quality preset
- **WHEN** a caller applies the best quality preset through `to_builder()` and builds
- **THEN** no size or frame rate limit of the balanced preset remains

#### Scenario: Runtime window override
- **GIVEN** a Profiler with video settings and a window title
- **WHEN** a caller uses `to_builder()` to change its title and mode and builds a new Profiler
- **THEN** the new Profiler retains the video settings and the original Profiler retains its original window values

#### Scenario: Switch from physical to virtual display
- **GIVEN** a builder initialized from a Profiler with a physical display and audio settings
- **WHEN** the caller clears `display`, calls `clear_source()`, or resets its sub-builder, configures a virtual display, and builds
- **THEN** the new Profiler contains only the virtual display plus the unchanged audio settings
