---
type: concept
title: Scrcpy options and the grouped Profiler
description: How typed feature settings become a device-independent Profiler, then validated ScrcpyOptions and finally command-line arguments, and how to extend each step.
tags: [scrcpy, profiler, pydantic, domain, extension]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T07:31:24.357Z
sources:
  - id: openwiki-source-68d1ba73c661f37c8cbcf4de
    resource: repo://descpy-api/src/descpy_api/domain/mirror/entities.py
  - id: openwiki-source-80026b83d359654840d807b5
    resource: repo://descpy-api/src/descpy_api/domain/scrcpy/profiler/_base.py
  - id: openwiki-source-b82dc223e70b39b6dcd61506
    resource: repo://descpy-api/src/descpy_api/domain/scrcpy/profiler/profiler.py
  - id: openwiki-source-31d8f0f3745e7404cba5e08b
    resource: repo://descpy-api/src/descpy_api/domain/stored_values.py
  - id: openwiki-source-075542c6dea9f53cd74beb16
    resource: repo://descpy-api/src/descpy_api/infrastructure/scrcpy/command.py
  - id: openwiki-source-c251349a908afdf6a5376320
    resource: repo://descpy-api/tests/test_scrcpy_options.py
generated: { by: "claude-code", at: "2026-12-28T07:31:24.357Z" }
---

# Scrcpy options and the grouped Profiler

Settings pass through three representations before scrcpy starts. Each step narrows what can go wrong.

<!-- openwiki: mermaid parse failed and this diagram was converted to a text fence so it does not break rendering. Fix the diagram source and restore the mermaid fence. Parser error: Heuristic: an unescaped angle bracket inside a label breaks rendering; rephrase the label. -->
```text
flowchart LR
  S[MirrorSettings, DexSettings,<br/>CameraSettings] -->|to_profiler| P[Profiler]
  T[DEFAULT_TEMPLATE] --> P
  P -->|to_scrcpy_options serial| O[ScrcpyOptions]
  O -->|build_scrcpy_args| A[Argument list]
```

## Feature settings

Each feature has a frozen dataclass with enums for its choices. It knows what a choice means in scrcpy terms: for example, Mirror's `balanced` quality is 8 Mbit/s, at most 1600 pixels and 60 frames per second.

`from_stored` rebuilds settings from the database and falls back **per field** if a stored value is no longer valid, so removing an enum value does not break an old database.

## Profiler

`Profiler` (`domain/scrcpy/profiler/`) is a frozen, strict Pydantic model with seven optional groups: `display`, `virtual_display`, `camera`, `video`, `audio`, `window` and `device`.

- It names no device and no app. The serial is given at compilation, so one profiler works for any device.
- At most one of `display`, `virtual_display` and `camera` may be set, because scrcpy shows one source.
- It offers no option with side effects on files, such as recording.
- `to_json` and `from_json` prepare it for stored templates, which do not exist yet.

### Building

`Profiler.builder()` has one method per group, which takes a function that changes the group's builder and returns it:

```python
Profiler.builder().virtual_display(lambda d: d.resolution(1920, 1080).dpi(160)).build()
```

Two rules are easy to miss:

- Returning anything but the given builder raises `TypeError`, because the change would be lost silently.
- Calls add up. A preset must set every option it is responsible for, or values of an earlier preset remain.

`to_builder()` copies a profiler for changes at runtime without touching the original.

### Compiling

Each group has a decorator that adds its options to those of the compiler it wraps. `build_options_compiler()` assembles the chain. The groups set different options, so their order does not matter.

To add or limit something for one launch, wrap the chain in your own `OptionsDecorator` and pass it as `compiler=`. The outermost decorator runs last and has the final say. `StartAppDecorator` does this to add the package of an app.

## ScrcpyOptions

`ScrcpyOptions` models all 112 options of the pinned scrcpy 5.0. A default means "do not pass this option". Every field carries one `CliOption` that says how it becomes an argument, and any string containing NUL is rejected.

It checks single values, not combinations or device support; those are left to scrcpy. The model is internal and **not** an authorization layer: it includes options that write files. HTTP clients only reach the typed settings.

`build_scrcpy_args` turns the options into a list ordered by field name. Processes are started from that list, never from a shell string. `format_scrcpy_command` is only for showing a command to a person.

## Extending

**A new setting for a feature**

1. Add the field to the settings dataclass, `to_profiler` and `from_stored`.
2. Add it to the request and response schemas.
3. Add it to the table model, the repository and a new migration. See [Storage](storage.md).
4. Add it to the Dart settings, draft, JSON and form.

**A new option in a group**: extend the config, the builder method and the decorator of the group's module.

**A new scrcpy version**: update the option inventory in `tests/fixtures/`, the `Dockerfile` and `packaging/scrcpy-win64.json` together with `SCRCPY_CLI_VERSION`. Tests fail while they differ. Also check the server path in `WAIT_FOR_SERVER`.

Do not bring back a generic catalogue of features and choices: ADR-0009 replaced it with the dedicated models.

Tests: `test_scrcpy_profiler.py`, `test_scrcpy_options.py`, `test_scrcpy_command.py`, `test_mirror_and_dex_domain.py` and `test_camera_domain.py`.

Related: [Launching sessions](../workflows/launching-sessions.md).
