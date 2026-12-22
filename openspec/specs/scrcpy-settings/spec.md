# scrcpy-settings Specification

## Purpose

Allow Python callers to describe scrcpy options with validated values and generate deterministic process arguments and readable command previews.

## Requirements

### Requirement: Typed options for the pinned CLI
The Python interface SHALL represent all 112 scrcpy 5.0 CLI options as flat typed fields, with snake_case names for long options, show_help for --help, and explicit fields for short-only HID shortcuts. Unknown fields, unintended coercions, invalid field values, and NUL characters SHALL be rejected without filesystem access or device discovery.

#### Scenario: Complete option coverage
- **WHEN** a caller provides any option from the recorded scrcpy 5.0 option inventory
- **THEN** the corresponding typed field accepts a valid value and rejects an invalid value

### Requirement: Deterministic argument generation
The builder SHALL emit an argument list ordered alphabetically by field name, using canonical long names except for short-only shortcuts. False switches and absent values SHALL be omitted; explicit zero values SHALL be preserved. Required values SHALL use a single --name=value argument. Option combinations and platform or device support SHALL be checked by scrcpy.

#### Scenario: Text is preserved as one argument
- **WHEN** options include a window title containing spaces, quotes, or shell punctuation
- **THEN** the builder preserves it in one argument without shell interpretation

### Requirement: Optional argument semantics
TCP/IP and new-display options SHALL accept absent or false values for omission, true for a bare flag, and validated strings for valued flags. Pause-on-exit SHALL accept absence for omission and true, false, or if-error for explicit values.

#### Scenario: Explicit false pause mode
- **WHEN** pause-on-exit is false
- **THEN** the builder emits --pause-on-exit=false

### Requirement: Pure command construction and formatting
The command builder SHALL prepend the supplied binary path without resolving it or launching processes. The formatter SHALL support Windows process-argument quoting and POSIX shell quoting, defaulting to the host platform. Execution SHALL use argument lists; the formatted string SHALL be for display.

#### Scenario: Missing executable can be previewed
- **WHEN** a caller builds and formats a command for an executable path that does not exist
- **THEN** the command is returned without filesystem lookup or process creation

### Requirement: Represent a device-independent grouped Profiler

The Python interface SHALL expose a frozen, strict `Profiler` and optional frozen, strict group configs with positive semantics and only the fields specified below. Absent groups SHALL add no options. Unknown fields and raw CLI passthrough SHALL be rejected. Serial SHALL be supplied only at compilation and excluded from configuration and JSON. The full low-level `ScrcpyOptions` interface SHALL remain independently available.

#### Scenario: Empty Profiler binds only the target device
- **WHEN** a caller compiles an empty Profiler for serial `1A2B3C4D`
- **THEN** the resulting options contain only that serial and the Profiler remains empty

#### Scenario: One configuration targets two devices
- **GIVEN** a single Profiler with video and window settings
- **WHEN** it is compiled separately for serials `device-a` and `device-b`
- **THEN** only the resulting serial fields differ, and neither serial is added to the Profiler or its JSON

#### Scenario: Reject options outside the safe subset
- **WHEN** a caller supplies `serial`, `record`, `push_target`, `v4l2_sink`, raw arguments, or another unknown field at the Profiler root or inside a group
- **THEN** validation fails instead of storing or passing the field to scrcpy

#### Scenario: Supported fields are explicit
- **WHEN** a caller inspects the Profiler and its six group schemas
- **THEN** the root contains only the following optional groups, and each config exposes only its listed fields

| Group | Fields |
|---|---|
| `display` | `id` |
| `virtual_display` | `width`, `height`, `dpi`, `destroy_content_on_close`, `system_decorations`, `ime_policy` |
| `video` | `enabled`, `max_size`, `bit_rate`, `max_fps`, `codec`, `buffer_ms` |
| `audio` | `enabled`, `source`, `codec`, `bit_rate`, `buffer_ms`, `output_buffer_ms`, `duplicate`, `required` |
| `window` | `mode`, `title`, `width`, `height`, `x`, `y`, `borderless`, `disable_screensaver` |
| `device` | `stay_awake`, `turn_screen_off`, `power_off_on_close`, `show_touches`, `screen_off_timeout_s` |

### Requirement: Validate grouped configuration before compilation

Direct construction, builder updates, and JSON loading SHALL reject unknown fields, unintended coercion, invalid literals, and NUL titles. Numeric, bitrate, codec, source, buffer, and position values SHALL use the corresponding low-level constraints. Virtual dimensions/DPI SHALL be positive signed-32-bit values; width and height SHALL be paired. Physical and virtual groups SHALL be mutually exclusive. Compilation SHALL additionally validate the complete low-level output.

#### Scenario: Conflicting display groups
- **WHEN** a caller builds or loads a Profiler containing both `display` and `virtual_display`
- **THEN** validation rejects it before options can be compiled

#### Scenario: Invalid virtual-display dimensions
- **WHEN** a caller supplies only width or height, a zero or negative dimension or DPI, or a value above the supported maximum
- **THEN** virtual-display validation fails

#### Scenario: Invalid grouped values
- **WHEN** a caller supplies a string in a boolean field, a boolean in an integer field, an invalid codec, an out-of-range buffer, or a window title containing NUL
- **THEN** validation fails without tool or filesystem access

### Requirement: Construct and edit profiles through functional group builders

`Profiler.builder()` SHALL own standalone group builders configured by lambdas or named callables, returning the parent for chaining without back-references or `.done()`. Sub-builders SHALL expose fluent typed setters, `reset()`, and `build()`; the parent SHALL expose `build()`, `clear(group)`, and compilation. `to_builder()` SHALL copy existing configuration for independent edits. Clearing/resetting SHALL remove only the selected group; edits SHALL NOT mutate built snapshots.

#### Scenario: Named and inline presets compose
- **WHEN** a caller configures video with a named quality-preset function and audio with a lambda, then builds
- **THEN** both groups contain the requested values and the returned Profiler is immutable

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
- **WHEN** the caller clears `display` or resets its sub-builder, configures a virtual display, and builds
- **THEN** the new Profiler contains only the virtual display plus the unchanged audio settings

### Requirement: Compile physical and virtual display settings

A physical display SHALL map to `display_id`. Present virtual displays SHALL compile to the default, size, DPI, or combined forms below. Destroy-content and system-decorations SHALL default true, omitting their negative switches; false SHALL emit the corresponding negative switch. Configured IME policy SHALL map to `display_ime_policy`; an absent policy SHALL be omitted.

#### Scenario: Virtual-display forms
- **WHEN** a caller compiles default, size-only `1280x720`, DPI-only `160`, and size-plus-DPI `1920x1080/160` virtual displays
- **THEN** their arguments contain `--new-display`, `--new-display=1280x720`, `--new-display=/160`, and `--new-display=1920x1080/160`, respectively

#### Scenario: Physical display zero is explicit
- **WHEN** a caller compiles physical display id `0`
- **THEN** the argument list contains `--display-id=0` and no virtual-display flag

#### Scenario: Positive virtual-display policies translate once
- **WHEN** a caller disables destroy-content and system-decorations and selects IME policy `fallback`
- **THEN** the arguments include both negative virtual-display switches and `--display-ime-policy=fallback`

### Requirement: Compile enabled video and audio groups without losing disabled settings

Video/audio SHALL default enabled and map configured values as specified below, omitting unset values. Audio duplicate/required SHALL default false and emit switches only when true. A disabled group SHALL contribute only `no_video=True` or `no_audio=True` for that group, retaining all tuning values in its data and JSON for later re-enabling.

#### Scenario: Disabled audio retains a preset
- **GIVEN** audio is disabled with codec `opus`, bitrate `128K`, and duplicate enabled
- **WHEN** the caller compiles and serializes the Profiler
- **THEN** audio contributes only `--no-audio` to the arguments, and JSON retains the codec, bitrate, and duplicate values

#### Scenario: Re-enable video without reconstructing its preset
- **GIVEN** video is disabled with maximum size `1600`, bitrate `8M`, and FPS `60`
- **WHEN** the caller uses `to_builder()` to enable video and compiles the new Profiler
- **THEN** the output contains those video options and no `--no-video`, and the original Profiler remains disabled

#### Scenario: Enabled audio values and switches
- **WHEN** a caller configures audio source, codec, bitrate, both buffers, duplicate, and required
- **THEN** compilation emits exactly their corresponding audio options, preserving supported explicit zero buffer values

#### Scenario: Enabled media fields map explicitly
- **WHEN** a caller compiles enabled video/audio with the following configured fields
- **THEN** each field maps to the listed low-level option, with duplicate/required emitted only when true

| Group | Configuration → low-level option |
|---|---|
| Video | `max_size` → `max_size`; `bit_rate` → `video_bit_rate`; `max_fps` → `max_fps`; `codec` → `video_codec`; `buffer_ms` → `video_buffer` |
| Audio | `source` → `audio_source`; `codec` → `audio_codec`; `bit_rate` → `audio_bit_rate`; `buffer_ms` → `audio_buffer`; `output_buffer_ms` → `audio_output_buffer`; `duplicate` → `audio_dup`; `required` → `require_audio` |

### Requirement: Compile window and device semantics consistently

Window mode SHALL use shared `WindowMode` and the mode-switch mapping below. Title/geometry SHALL map to `window_*` fields. Borderless, disable-screensaver, and device switches SHALL map to their corresponding low-level fields, omitting false values. Device `screen_off_timeout_s` SHALL map to `screen_off_timeout`. Unspecified values SHALL be omitted and supported zero values preserved.

#### Scenario: Window modes share one mapping
- **WHEN** profiles using normal, always-on-top, and fullscreen modes are compiled
- **THEN** their arguments contain neither mode switch, only `--always-on-top`, and only `--fullscreen`, respectively

#### Scenario: Window title and geometry
- **WHEN** a caller configures a title containing spaces and punctuation, size, and position including zero
- **THEN** the existing command builder emits each configured value unchanged as one argument, including explicit zero geometry values

#### Scenario: Device policies
- **WHEN** a caller configures stay-awake, screen-off, power-off-on-close, show-touches, and a screen-off timeout
- **THEN** each enabled behavior and the timeout are mapped to their existing scrcpy options, with no unrelated options added

### Requirement: Serialize and restore profiles through the same compilation path

`to_json()` SHALL emit compact JSON excluding absent values, serials, and executable paths. `from_json(raw)` SHALL restore validated configs and enums and reject invalid/unknown data. For a fixed serial/compiler, round-tripping SHALL yield equivalent data, identical `ScrcpyOptions`, and identical deterministic arguments. Serialization SHALL require no builders, tools, or storage and SHALL NOT persist a template.

#### Scenario: Full configuration round-trip
- **GIVEN** a Profiler with a virtual display, video, audio, window mode, and device policies
- **WHEN** the caller serializes it, loads it through `from_json`, and compiles both for the same serial
- **THEN** both profiles produce identical validated options and argument lists, including enum-derived mode switches

#### Scenario: Strict JSON validation
- **WHEN** JSON contains an unknown group field, invalid numeric or boolean type, unsupported enum, or conflicting display groups
- **THEN** loading fails instead of silently dropping or coercing the invalid configuration
