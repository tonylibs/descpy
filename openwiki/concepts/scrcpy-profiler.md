---
type: configuration concept
title: Scrcpy options, grouped Profiler, and Python SDK
description: Explains how reusable template choices and device-independent Profiler configurations compile into validated scrcpy options, while app data is added only at launch. Covers merge and compiler-pipeline invariants and the public Python SDK boundary.
tags: [scrcpy, profiler, templates, python-sdk, configuration]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-29T15:36:42.550Z
sources:
  - id: openwiki-source-de4e6974147fc1518b727f43
    resource: repo://descpy-api/src/descpy_api/domain/apps/options.py
  - id: openwiki-source-d025d795d7ca9a10f7da9eab
    resource: repo://descpy-api/src/descpy_api/domain/scrcpy/options.py
  - id: openwiki-source-80026b83d359654840d807b5
    resource: repo://descpy-api/src/descpy_api/domain/scrcpy/profiler/_base.py
  - id: openwiki-source-fad508319ba73793bad75206
    resource: repo://descpy-api/src/descpy_api/domain/scrcpy/profiler/pipeline.py
  - id: openwiki-source-b82dc223e70b39b6dcd61506
    resource: repo://descpy-api/src/descpy_api/domain/scrcpy/profiler/profiler.py
  - id: openwiki-source-bfadccd60d0a628d902faa78
    resource: repo://descpy-api/src/descpy_api/domain/templates/entities.py
  - id: openwiki-source-294d5ebc0d6f57de6f2d2856
    resource: repo://descpy-api/src/descpy_api/infrastructure/repositories/templates/repository.py
  - id: openwiki-source-075542c6dea9f53cd74beb16
    resource: repo://descpy-api/src/descpy_api/infrastructure/scrcpy/command.py
  - id: openwiki-source-b0c4453bf4b92b8ee0c3b8a0
    resource: repo://descpy-api/src/descpy_api/sdk/__init__.py
  - id: openwiki-source-c251349a908afdf6a5376320
    resource: repo://descpy-api/tests/test_scrcpy_options.py
  - id: openwiki-source-faaf7ba1e3449be5ac427db8
    resource: repo://descpy-api/tests/test_scrcpy_profiler.py
  - id: openwiki-source-1c61b516b2965f8e5a8d3923
    resource: repo://descpy-api/tests/test_sdk_facade.py
  - id: openwiki-source-d7a198813f7204a80c4ba771
    resource: repo://descpy-api/tests/test_templates_domain.py
generated: { by: "openwiki/0.11.0", at: "2026-12-29T15:36:42.550Z" }
---

# Scrcpy options, grouped Profiler, and Python SDK

A scrcpy launch deliberately crosses narrower representations. User-facing template choices produce a reusable, device-independent `Profiler`; compilation binds the target serial and produces validated `ScrcpyOptions`; launch-only app information decorates that compilation rather than becoming profile state.

```mermaid
flowchart LR
  Choices["Template choices"] --> Settings["TemplateSettings"]
  Settings --> Profile["Profiler"]
  Profile --> Compiler["Options compiler"]
  App["Launch app"] --> AppDecoration["StartAppDecorator"]
  AppDecoration --> Compiler
  Compiler --> Options["ScrcpyOptions"]
  Options --> Args["scrcpy arguments"]
```

This flow separates reusable choices and profiles from the device serial and app identity supplied for one launch.

## The grouped Profiler

`Profiler` is a frozen, strict Pydantic model with optional `display`, `virtual_display`, `camera`, `video`, `audio`, `window`, and `device` groups. It is a safe, device-independent launch subset rather than a mirror of every scrcpy switch: unknown fields and fields such as `serial`, `record`, `push_target`, `v4l2_sink`, and `raw_args` are rejected. `to_scrcpy_options(serial)` is where the serial is bound and compiler output is validated as `ScrcpyOptions`.

Two validations reject incompatible configurations before process start:

1. At most one capture source—`display`, `virtual_display`, or `camera`—may be present.
2. A flexible virtual display cannot have a configured window width or height.

`to_json()` emits compact JSON without absent groups, and `from_json()` validates it back into a profile. This is a profile capability, not by itself a statement of template persistence.

### Build immutable profiles

`Profiler.builder()` owns one sub-builder per group. A group method accepts either that group’s configuration, which replaces the prior group configuration, or a callback. A callback must return the *same* sub-builder it received; returning a config, a different builder, or `None` raises `TypeError` so that an update cannot be silently lost. Callback updates accumulate: fields not set by a later callback remain set.

`build()` returns an immutable snapshot. `to_builder()` begins an editable copy, and later edits do not mutate an earlier snapshot. To switch capture source, clear the old group with `clear(group)`, reset that group’s sub-builder, or use `clear_source()`; otherwise the single-source invariant rejects the result.

```python
profiler = (
    Profiler.builder()
    .virtual_display(lambda d: d.resolution(1920, 1080).dpi(160))
    .video(lambda v: v.bit_rate("8M").max_fps(60))
    .build()
)
```

### Merge is field-presence aware

`Profiler.merge(override)` creates a new profile. Within a present group, only fields explicitly supplied in the override replace base fields; a field left at its model default is not considered supplied and preserves the base value. An explicitly supplied `None` field clears the corresponding base field. Since JSON serialization writes a group’s defaults when that group is present, an override reloaded from `to_json()` supplies all fields in those groups.

A supplied override capture source replaces the base capture source: the other two capture groups are cleared before construction. This makes switching, for example, from physical display to camera possible through `merge()` without violating the one-source invariant.

## Compilation is an immutable ordered pipeline

The default compiler begins with a copy of the supplied options and wraps it with one decorator for each profile group. Each group decorator contributes options only when its group is present. An outer decorator runs after its delegate, so a decorator that wraps the default compiler observes the group output and has final say; `Profiler.to_scrcpy_options()` still validates the resulting dictionary as `ScrcpyOptions`.

`OptionsPipeline.default()` starts with that grouped compiler, while `OptionsPipeline.empty()` starts only with the base copying compiler. `use()` returns a new pipeline rather than changing a shared one; the last added step runs last. `hook()` similarly adds an in-place options hook as an ordered decorator. Pipeline construction rejects a compiler class or object without a callable `compile`, and `use()` and `hook()` reject non-callables.

## Per-launch app decoration

`app_options(settings, serial, app)` derives a profile from settings, copies it through `to_builder()`, and adds a window title for that launch. The title drops NUL characters, is at most 200 characters, and falls back to the package name when the cleaned app name is empty. `StartAppDecorator` then adds `start_app` after the grouped decorators: it uses the package unchanged for resume and prefixes it with `+` for restart.

This keeps app package and open behavior launch-specific instead of making them reusable `Profiler` settings.

## Reusable template choices

An `AppTemplate` is a named immutable set of `TemplateSettings` intended to open any app on any device. The built-in `DEFAULT_TEMPLATE` is `Default` with id `0`; it is never stored, and persisted user-template ids start at `1`. The template repository stores the name and individual setting values, then rebuilds settings with `TemplateSettings.from_stored()`—it does not persist a `Profiler` or raw `ScrcpyOptions`. Reconstruction falls back independently to a field’s default for an invalid enum value or a non-boolean audio value.

`TemplateSettings` defaults to a phone-sized display, close-on-window-close behavior, resume-on-open, phone keyboard placement, audio enabled, and best quality. Its mapping is deliberately constrained:

- `starting_size` selects `412x915`, `1280x800`, `1920x1080`, or `2560x1440`, always at 160 DPI.
- Every setting creates a flexible virtual display with system decorations disabled. `on_close=close` destroys its content on close; `move` retains it. `keyboard=phone` maps to the fallback IME policy and `window` to the local policy.
- `quality` maps `best` to `16M` with no maximum FPS, `balanced` to `8M` and 60 FPS, and `low` to `2M` and 30 FPS. No quality choice sets video maximum size, avoiding a change to app layout.
- `audio` directly enables or disables the audio group, and every template sets device `keep_active`.

`on_open` is intentionally not in the generated profile: resume or restart must be combined with a particular app package by the launch-only `StartAppDecorator`.

## Public Python SDK facade

External Python callers should import only from `descpy_api.sdk`. This facade explicitly exports the profile and group builders/configurations, compiler and pipeline extension types, `ScrcpyOptions`, `WindowMode`, and the `build_scrcpy_args`, `build_scrcpy_command`, and `format_scrcpy_command` helpers. The facade is a re-export boundary rather than a session service: importing and using it starts no process, touches no storage, and does not load the app API, configuration, or infrastructure core.

The sidecar must not import `descpy_api.sdk`; it imports the defining domain and infrastructure modules directly. That direction prevents the external convenience facade from becoming an internal dependency layer.

```python
from descpy_api.sdk import AudioConfig, Profiler, VideoConfig, build_scrcpy_args

profile = (
    Profiler.for_display()
    .video(VideoConfig(max_size=1024))
    .audio(AudioConfig(enabled=False))
    .build()
)
options = profile.to_scrcpy_options("R5CT1234")
args = build_scrcpy_args(options)
```

Related: [Launching sessions](../workflows/launching-sessions.md), [scrcpy processes](../integrations/scrcpy-processes.md), and [Storage](storage.md).
