## ADDED Requirements

### Requirement: Compile camera capture settings

A present `camera` group SHALL compile to `--video-source=camera`, and its `facing` (`back`, `front`, or `external`) to `--camera-facing`. Its `aspect_ratio` SHALL accept the values of the low-level `camera_ar` option and map to `--camera-ar`. Unset fields SHALL be omitted, and without the group none of these options SHALL be set.

#### Scenario: Camera with a facing and an aspect ratio
- **WHEN** a caller compiles a camera group with facing `front` and aspect ratio `16:9` and a video group with maximum size `1280` and orientation `90`
- **THEN** the arguments contain `--video-source=camera`, `--camera-facing=front`, `--camera-ar=16:9`, `--max-size=1280`, and `--orientation=90`

#### Scenario: Empty camera group
- **WHEN** a caller compiles an empty camera group
- **THEN** the arguments contain `--video-source=camera`, and neither `--camera-facing` nor `--camera-ar`

### Requirement: Compile the video orientation

`video.orientation` SHALL accept the values of the low-level `orientation` option and map to it, for camera and display capture alike. An explicit `0` SHALL be preserved, and an unset value or a disabled video group SHALL omit it.

#### Scenario: Orientation of a display
- **WHEN** a caller compiles display id `0` with orientation `0`
- **THEN** the arguments contain `--display-id=0` and `--orientation=0`, and no `--video-source`

## MODIFIED Requirements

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
- **WHEN** a caller inspects the Profiler and its seven group schemas
- **THEN** the root contains only the following optional groups, and each config exposes only its listed fields

| Group | Fields |
|---|---|
| `display` | `id` |
| `virtual_display` | `width`, `height`, `dpi`, `destroy_content_on_close`, `system_decorations`, `ime_policy` |
| `camera` | `facing`, `aspect_ratio` |
| `video` | `enabled`, `max_size`, `bit_rate`, `max_fps`, `codec`, `buffer_ms`, `orientation` |
| `audio` | `enabled`, `source`, `codec`, `bit_rate`, `buffer_ms`, `output_buffer_ms`, `duplicate`, `required` |
| `window` | `mode`, `title`, `width`, `height`, `x`, `y`, `borderless`, `disable_screensaver` |
| `device` | `stay_awake`, `turn_screen_off`, `power_off_on_close`, `show_touches`, `screen_off_timeout_s` |

### Requirement: Validate grouped configuration before compilation

Construction, builder updates, and JSON loading SHALL reject unknown fields, coercion, invalid literals, and NUL titles. Numeric, bitrate, codec, source, buffer, position, orientation, and aspect ratio values SHALL use the low-level constraints. Virtual dimensions/DPI SHALL be positive signed-32-bit values, with width and height paired. At most one of `display`, `virtual_display`, and `camera` SHALL be present. Compilation SHALL additionally validate the complete low-level output.

#### Scenario: Conflicting display groups
- **WHEN** a caller builds or loads a Profiler containing any two of `display`, `virtual_display`, and `camera`
- **THEN** validation rejects it before options can be compiled

#### Scenario: Invalid virtual-display dimensions
- **WHEN** a caller supplies only width or height, a zero or negative dimension or DPI, or a value above the supported maximum
- **THEN** virtual-display validation fails

#### Scenario: Invalid grouped values
- **WHEN** a caller supplies a string in a boolean field, a boolean in an integer field, an invalid codec, an out-of-range buffer, or a window title containing NUL
- **THEN** validation fails without tool or filesystem access
