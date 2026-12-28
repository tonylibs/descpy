---
type: concept
title: Scrcpy options and the grouped Profiler
description: Trace how template choices and per-launch app data become a safe, device-independent Profiler, validated ScrcpyOptions, and scrcpy argument lists. Explains the grouped model invariants and extension boundaries.
tags: [scrcpy, profiler, templates, validation, domain]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T18:08:56.856Z
sources:
  - id: openwiki-source-de4e6974147fc1518b727f43
    resource: repo://descpy-api/src/descpy_api/domain/apps/options.py
  - id: openwiki-source-d025d795d7ca9a10f7da9eab
    resource: repo://descpy-api/src/descpy_api/domain/scrcpy/options.py
  - id: openwiki-source-80026b83d359654840d807b5
    resource: repo://descpy-api/src/descpy_api/domain/scrcpy/profiler/_base.py
  - id: openwiki-source-b82dc223e70b39b6dcd61506
    resource: repo://descpy-api/src/descpy_api/domain/scrcpy/profiler/profiler.py
  - id: openwiki-source-bfadccd60d0a628d902faa78
    resource: repo://descpy-api/src/descpy_api/domain/templates/entities.py
  - id: openwiki-source-294d5ebc0d6f57de6f2d2856
    resource: repo://descpy-api/src/descpy_api/infrastructure/repositories/templates/repository.py
  - id: openwiki-source-075542c6dea9f53cd74beb16
    resource: repo://descpy-api/src/descpy_api/infrastructure/scrcpy/command.py
  - id: openwiki-source-c251349a908afdf6a5376320
    resource: repo://descpy-api/tests/test_scrcpy_options.py
  - id: openwiki-source-faaf7ba1e3449be5ac427db8
    resource: repo://descpy-api/tests/test_scrcpy_profiler.py
  - id: openwiki-source-d7a198813f7204a80c4ba771
    resource: repo://descpy-api/tests/test_templates_domain.py
generated: { by: "openwiki/0.11.0", at: "2026-12-28T18:08:56.856Z" }
---

# Scrcpy options and the grouped Profiler

A launch crosses deliberately narrower representations: a stored template supplies user-facing choices, those choices build a device-independent `Profiler`, compilation binds a serial and produces validated `ScrcpyOptions`, and command construction serializes the present options to an argument list. App identity is deliberately added only for the individual launch.

```mermaid
flowchart LR
  Template["AppTemplate choices"] --> Settings["TemplateSettings"]
  Settings -->|to_profiler| Profile["Profiler"]
  App["DeviceApp and on_open"] --> Decorator["StartAppDecorator"]
  Profile -->|serial and compiler| Options["ScrcpyOptions"]
  Decorator --> Options
  Options -->|build_scrcpy_args| Args["Argument list"]
```

This flow shows the separation between reusable template choices, a reusable profile, and launch-specific device and app data.

## Templates express choices, not raw options

An `AppTemplate` is a named, immutable set of `TemplateSettings`; its `id`, `name`, and settings make it suitable for opening any app on any device. The built-in `DEFAULT_TEMPLATE` has id `0`; user-template ids begin at `1`. The SQLite repository stores user templates as their individual named-choice columns and rebuilds them through `from_stored`; it does not store a `Profiler`, serialized profile JSON, or raw scrcpy options. The built-in template is not stored. `TemplateSettings.from_stored` independently falls back to defaults for an invalid enum value or non-boolean audio value.

`TemplateSettings.to_profiler()` translates the choices to grouped configuration:

- starting size selects a virtual-display width and height at 160 DPI;
- quality selects video bit rate and, except for `best`, a maximum frame rate;
- keyboard selects the display IME policy; audio enables or disables audio; and close behavior determines whether virtual-display content is destroyed;
- every template uses a flexible virtual display without system decorations, keeps the device active, and leaves the app out of the profile.

`on_open` is intentionally absent from the `Profiler`: it has meaning only with the package of the app to start.

## The grouped Profiler

`Profiler` is an immutable, strict Pydantic model with optional `display`, `virtual_display`, `camera`, `video`, `audio`, `window`, and `device` groups. It is a safe launch subset rather than a mirror of every scrcpy switch: fields such as `record`, `push_target`, raw arguments, and a serial are rejected. Thus, a profile can be reused for multiple devices; `to_scrcpy_options(serial)` binds the serial only while compiling.

Two cross-group invariants fail early rather than at process start:

1. Only one capture source—physical display, virtual display, or camera—may be present.
2. A flexible virtual display cannot be combined with a window width or height, because scrcpy would receive competing size control.

Profiles can serialize compact JSON with absent groups omitted and reconstruct strictly, but that is a profile capability, not the storage format of app templates.

### Build and edit a profile

`Profiler.builder()` owns a sub-builder for each group. A group callback must return the same builder it received; otherwise a `TypeError` prevents a silently discarded change. Calls compose, so an omitted setting from a later callback retains its earlier value. `build()` creates a fresh immutable snapshot, while `to_builder()` starts an editable copy; use `clear(group)` or a group builder's `reset()` before switching mutually exclusive capture sources.

```python
profiler = (
    Profiler.builder()
    .virtual_display(lambda d: d.resolution(1920, 1080).dpi(160))
    .video(lambda v: v.bit_rate("8M").max_fps(60))
    .build()
)
```

Compilation starts with the serial and runs a base compiler wrapped by one decorator per group. Each decorator adds its group's options only when that group is present. A wrapper around the default chain runs last, can inspect or override group output, and its result is still validated as `ScrcpyOptions`.

## Per-launch app decoration

`app_options(settings, serial, app)` turns the template settings into a profile, copies it through `to_builder()`, and adds a window title derived from the app. The title removes NUL characters, is limited to 200 characters, and falls back to the package when the resulting name is empty. It then wraps the default compiler in `StartAppDecorator`.

`StartAppDecorator` writes `start_app` after the grouped decorators. It uses the app package unchanged for `OnOpen.RESUME` and prefixes it with `+` for `OnOpen.RESTART`, which directs scrcpy to stop the app first. This keeps package and open behavior launch-specific while templates and profiles remain app-independent.

## ScrcpyOptions and argument construction

`ScrcpyOptions` is a frozen, strict model of the pinned scrcpy 5.0 CLI. Its option fields have exactly one `CliOption`, which specifies a switch, value, optional value, or optional boolean rendering. Unset values are omitted so scrcpy supplies its defaults; NUL is rejected from string values. Type- and syntax-specific validators constrain values such as dimensions, bit rates, ports, addresses, and server parameters, while incompatible combinations and platform/device support remain scrcpy's responsibility.

The model is not an authorization boundary: it includes side-effecting switches such as recording and device settings. The restricted `Profiler` and template path are what prevent those options from being reached through this flow.

`build_scrcpy_args()` emits present options in field-name order. `build_scrcpy_command()` prepends an explicitly supplied binary path but does not discover or start it. `format_scrcpy_command()` is a display preview only: callers must execute the original argument sequence with `shell=False`, not the formatted string.

## Safe extension points

- **Add a template choice:** add the immutable setting, its stored-value fallback, and its `to_profiler()` translation. Keep app-dependent behavior out of it; add launch decoration where the app is available.
- **Add a supported profile setting:** extend the appropriate group configuration and builder, then its group decorator. Preserve the capture-source and flexible-display/window-size invariants, or add a new explicit invariant when a new combination is invalid.
- **Add a launch-specific policy:** implement an `OptionsDecorator` around `build_options_compiler()`. It runs after the enclosed group decorators; rely on final `ScrcpyOptions` validation rather than bypassing it.
- **Update scrcpy:** update `SCRCPY_CLI_VERSION` and the CLI inventory together. Tests assert that all 112 inventory options, the Docker pin, and the Windows package pin agree.

The focused tests in [test_scrcpy_profiler.py](../../descpy-api/tests/test_scrcpy_profiler.py), [test_scrcpy_options.py](../../descpy-api/tests/test_scrcpy_options.py), and [test_templates_domain.py](../../descpy-api/tests/test_templates_domain.py) exercise the invariants, validation, and choice-to-argument behavior.

Related: [Launching sessions](../workflows/launching-sessions.md), [scrcpy processes](../integrations/scrcpy-processes.md), and [Storage](storage.md).
