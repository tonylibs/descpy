## Context

The app previously had a Mirror button on each device row posting to `POST /poc/mirror`, which started scrcpy with fixed options. Layers (ADR-0006) and SQLite storage (ADR-0007) are in place, `ScrcpyOptions` validates scrcpy 5.0 flags, and the app tracks a selected device.

An earlier implementation on this unmerged branch followed ADR-0008 and modeled Mirror and Dex through a generic runtime catalogue (`Feature`, `Option`, `Choice`, `ScreenOption`), generic `/features` endpoints with `dict[str, str]` options, an EAV `feature_choices` table, and a generic `lib/features/launcher/` UI that knew nothing about Mirror or Dex. While that minimized diffs when adding a new radio-button option, it obscured the API contract in OpenAPI, forced booleans and integers into untyped strings, coupled device display listing to a generic `depends_on_device` abstraction, and prevented Mirror and Dex from having dedicated domain models, storage schemas, or tailored Flutter UIs.

In-force ADRs reviewed:
- ADR-0001 (sidecar owns scrcpy, no raw flags): honored.
- ADR-0002 and ADR-0003 (worker threads, `SCRCPY_ENV`, exit codes): honored.
- ADR-0004 (Flutter UI with Mix and Remix): honored.
- ADR-0005 (SSE for live events): honored.
- ADR-0006 (inward layer boundaries): honored—new `mirror/`, `dex/`, and `devices/` use cases follow port -> use case -> adapter -> router.
- ADR-0007 (one SQLite file upgrading on first use): honored.
- ADR-0008 (define features in code as options with named choices): **revisited**—this design replaces the generic feature catalogue with dedicated built-in Mirror and Dex models, endpoints, storage tables, and Flutter modules (see Open Questions / ADR-0009).

Verified scrcpy 5.0 behavior on Windows with Android 16 emulator (2026-12-20):
- `scrcpy --list-displays` takes 0.5–0.8s (2.6s first time) and exits with `1` for an unattached serial.
- Output lines look like `    --display-id=0    (1080x2400)` or `(size unknown)` mixed with log lines.
- Concurrent display listings and listing while a mirror runs both succeed; timeout cancels cleanly.
- A running Mirror or Dex adds its own virtual display to the list while active.
- All three Dex resolutions (`1280x720/160`, `1920x1080/160`, `2560x1440/213`) open with the launcher on the new display.

## Goals / Non-Goals

**Goals:**

- Model Mirror and Dex as explicit, first-class built-in features with strongly typed domain entities, Pydantic request/response schemas, SQLite tables, and dedicated Flutter modules.
- Give scripts and AI agents a self-documenting OpenAPI schema with exact field names, enums, integer bounds, booleans, and defaults—still rejecting raw scrcpy flags.
- Keep Mirror and Dex UI decoupled from each other (`features/mirror/` and `features/dex/`) so each can evolve independently with feature-specific controls and layout.

**Non-Goals:**

- Sessions tracking, stopping, live status, user templates (DESCPY-5), or limiting one session per device.
- Remembering Mirror or Dex settings per device.
- A plugin or runtime-extensible feature catalogue.

## Decisions

### Dedicated domain models for Mirror and Dex

Replace `domain/features/` with explicit packages:
- `domain/scrcpy/entities.py` (or a small shared module in `domain/scrcpy/`): holds `Display` and shared `WindowMode(StrEnum)` (`normal`, `always_on_top`, `fullscreen`), since both Mirror and Dex share the exact same window flag behavior.
- `domain/mirror/entities.py`: `MirrorQuality(StrEnum)` (`best`, `balanced`, `low`), `PhoneScreen(StrEnum)` (`on`, `off`), and frozen dataclass `MirrorSettings(display_id: int = 0, quality: MirrorQuality = BALANCED, audio: bool = True, phone_screen: PhoneScreen = ON, window_mode: WindowMode = NORMAL)` with:
  - `to_scrcpy_options(serial: str) -> ScrcpyOptions`: directly builds and validates `ScrcpyOptions` (display id, quality preset flags, `--no-audio`, `--stay-awake` / `--turn-screen-off`, window flag). Never sets `no_control`, `start_app`, or `no_vd_system_decorations`.
  - `from_stored(...) -> MirrorSettings`: tolerates invalid/outdated individual values from SQLite by falling back per field to defaults.
- `domain/dex/entities.py`: `DexResolution(StrEnum)` (`1280x720`, `1920x1080`, `2560x1440`), `DexOnClose(StrEnum)` (`move`, `close`), and frozen dataclass `DexSettings(resolution: DexResolution = FHD, on_close: DexOnClose = MOVE, audio: bool = True, window_mode: WindowMode = NORMAL)` with:
  - `to_scrcpy_options(serial: str) -> ScrcpyOptions`: directly builds `ScrcpyOptions` (`new_display`, `display_ime_policy="fallback"`, `no_vd_destroy_content`, audio, window flag). Never sets `no_control`, `start_app`, or `no_vd_system_decorations`.
  - `from_stored(...) -> DexSettings`: per-field fallback to defaults on invalid stored values.

Exhaustive unit tests cover every enum combination for `MirrorSettings.to_scrcpy_options` and `DexSettings.to_scrcpy_options`.

*Alternative*: Keep ADR-0008's generic `Feature`/`Option`/`Choice` catalogue. Rejected: forces all values into untyped strings, hides allowed values from OpenAPI, and constrains future Mirror/Dex features to flat radio groups.

### Dedicated typed HTTP endpoints and device display listing

Expose five explicit endpoints, all protected by `reject_web_pages`:
- `GET /mirror/settings` -> `MirrorSettingsResponse` (`200`), `503` on storage error. Contacts no device.
- `POST /mirror/run` -> accepts `MirrorRunRequest` (`serial: DeviceSerial`, plus optional `display_id`, `quality`, `audio`, `phone_screen`, `window_mode` with defaults, `extra="forbid"`), returns `202` without waiting.
- `GET /dex/settings` -> `DexSettingsResponse` (`200`), `503` on storage error. Contacts no device.
- `POST /dex/run` -> accepts `DexRunRequest` (`serial: DeviceSerial`, plus optional `resolution`, `on_close`, `audio`, `window_mode` with defaults, `extra="forbid"`), returns `202` without waiting.
- `GET /devices/{serial}/displays` -> `DeviceDisplaysResponse` (`{"displays": [{"id": 0, "size": "1080x2400"}, ...]}` sorted by ascending `id`), `502` on scrcpy failure/timeout/empty output, `503` if scrcpy or adb is missing. Implemented behind `application/devices/list_displays.py` using `DisplayLister` port (not calling infrastructure directly from the router).

Remove `api/routers/features.py`, `api/schemas/features.py`, `UnknownFeatureError`, `InvalidChoiceError`, and `api/routers/poc.py`. FastAPI + Pydantic validate every request field and return `422` for unknown fields, invalid enum values, negative/overflow `display_id`, or bad `serial`.

*Alternative*: Typed endpoints nested under `/features/mirror/*` and `/features/dex/*`. Rejected: `/features` is leftover generic vocabulary; top-level `/mirror/*`, `/dex/*`, and `/devices/{serial}/displays` match `/devices` and `/scrcpy/version` directly.

### Launch first, then save; omitted fields use defaults

`RunMirror` and `RunDex` build `ScrcpyOptions`, call `ScrcpyLauncher.launch`, and then persist the resolved settings via `MirrorSettingsStore.save` / `DexSettingsStore.save`.
- A failed launch saves nothing.
- A failed save (`StorageError`) is logged and the endpoint still responds `202`, because scrcpy has already started.
- Omitted request fields use the feature's defaults (not saved values), keeping script invocations deterministic.
- `RunMirror` does not pre-check that `display_id` exists on the device, avoiding an extra 0.5–2.6s scrcpy round-trip on every launch.

### Dedicated SQLite tables (`mirror_settings` and `dex_settings`)

Replace the unreleased `0002_feature_choices.py` migration with `0002_mirror_and_dex_settings.py` creating two single-row tables (`id = 1`):
- `mirror_settings(id INTEGER PK, display_id INTEGER NOT NULL, quality TEXT NOT NULL, audio BOOLEAN NOT NULL, phone_screen TEXT NOT NULL, window_mode TEXT NOT NULL)`
- `dex_settings(id INTEGER PK, resolution TEXT NOT NULL, on_close TEXT NOT NULL, audio BOOLEAN NOT NULL, window_mode TEXT NOT NULL)`

`MirrorSettingsRepository` (`infrastructure/repositories/mirror/`) and `DexSettingsRepository` (`infrastructure/repositories/dex/`) use `SqliteBase.run` to read row `id = 1` (returning defaults if absent, with per-field fallback via `from_stored`) and upsert row `id = 1` on save.

*Alternative*: Keep the EAV `feature_choices` table or store JSON blobs. Rejected: EAV mirrors the removed generic model, and dedicated typed columns keep ORM models, Alembic schema checks (`test_shipped_migrations_match_the_models`), and future column migrations explicit and straightforward.

### Scrcpy flag choices

Retain the validated scrcpy 5.0 mappings:
- **Quality**: Best = `16M` native; Balanced (default) = `1600px`, `8M`, `60fps`; Low = `1024px`, `2M`, `30fps`.
- **Dex density**: `1280x720/160`, `1920x1080/160`, `2560x1440/213` (sharp with 1080p-equivalent workspace).
- **Phone screen**: both `"on"` and `"off"` pass `--stay-awake` so turning the screen off does not let the phone sleep while charging.
- **When the window closes**: `"move"` (default) passes `--no-vd-destroy-content` so apps move back to the phone.
- **Display listing**: `ScrcpyAdapter.list_displays` uses `ProcessRunner.run` with `SCRCPY_ENV`, `ADB`, and an 8-second timeout (below the app's 10-second HTTP timeout).

### Flutter app: dedicated Mirror and Dex feature modules

Remove `lib/features/launcher/` and `lib/core/api/feature*.dart`. Structure the app cleanly along feature boundaries:
- **`lib/core/api/`**: typed models (`MirrorSettings`, `MirrorQuality`, `PhoneScreen`, `DexSettings`, `DexResolution`, `DexOnClose`, `WindowMode`, `DeviceDisplay`) and five typed methods on `SidecarApi` (`fetchMirrorSettings`, `runMirror`, `fetchDexSettings`, `runDex`, `fetchDeviceDisplays`).
- **`lib/core/devices/`**: keep `targetDeviceProvider` and add `deviceDisplaysProvider` (auto-disposed family by serial, invalidates `healthProvider` on `SidecarException`).
- **`lib/core/ui/`**: keep `ChoiceGroup` (on `RemixRadioGroup`, tested for keyboard, semantics, contrast, and 2-second clicks) and add shared `LaunchBar` (Run button, target device or disabled reason, and live-region launch status) so Mirror and Dex share consistent action UX without cross-feature imports.
- **`lib/features/mirror/`**:
  - `mirror_providers.dart`: `mirrorSettingsProvider`, `mirrorDraftProvider` (keeps unsaved edits while the app runs), `mirrorEffectiveDisplayIdProvider` (resolves picked/saved display against `deviceDisplaysProvider`, falling back to `0`), and `mirrorLaunchProvider`.
  - `mirror_options_section.dart`: explicit controls for Screen (with display loading/error state and Refresh button), Quality, Audio, Phone screen, and Window.
  - `mirror_run_section.dart`: uses `LaunchBar` wired to `mirrorLaunchProvider` and `targetDeviceProvider`.
- **`lib/features/dex/`**:
  - `dex_providers.dart`: `dexSettingsProvider`, `dexDraftProvider`, and `dexLaunchProvider`.
  - `dex_options_section.dart`: explicit controls for Resolution, When the window closes, Audio, and Window.
  - `dex_run_section.dart`: uses `LaunchBar` wired to `dexLaunchProvider` and `targetDeviceProvider`.
- **`lib/app.dart`**: owns the built-in `AppMode` (`mirror`, `dex`, defaulting to `mirror`) mode cards (`SelectableRow` for Mirror and Dex) and composes `[ModeCards, activeOptionsSection, DevicesSection, activeRunSection]`. Features never import each other.

*Alternative*: Keep a single `launcher/` widget that switches on an enum internally. Rejected: puts Mirror and Dex state and UI into one folder instead of giving each built-in feature its own module under `lib/features/`.

## Risks / Trade-offs

- [Adding a future third mode (e.g., Camera or Audio-only) requires adding its own domain model, endpoints, migration, and Flutter feature module] -> Accepted; built-in modes are few, differ significantly in controls and behavior, and benefit from explicit typing and tailored UI.
- [A running Mirror or Dex virtual display appears in `GET /devices/{serial}/displays` as `Screen N`] -> scrcpy does not tag display ownership; choosing it is harmless and falls back to `0` once closed.
- [Replacing migration `0002` breaks any local developer DB created on this unmerged branch] -> Delete the local dev `descpy.db` once; migration `0002` has never been released on `main`.
- [`202` means started, not mirrored] -> Unchanged until session tracking (DESCPY-8).
- [Removing `POST /poc/mirror` breaks unknown scripts] -> Document `POST /mirror/run` in the README.
- [Dart models and Python schemas are maintained by hand] -> Update both in the same PR and cover JSON serialization/deserialization in unit tests on both sides.

## Migration Plan

Archive `adopt-mix-remix-styling`, `restyle-device-controls`, and `auto-refresh-devices` before archiving this change. On `main`, migration `0001_baseline.py` is the only released migration; first use upgrades a `0001` database to `0002_mirror_and_dex_settings.py`. Any developer testing this branch who previously created a DB with `0002_feature_choices.py` should remove their local `descpy.db` so it recreates cleanly. Rollback to `0001` requires deleting `descpy.db` (only saved settings would be lost).

## Open Questions

- **ADR-0008 supersession**: In-force [ADR-0008](../../../../docs/adr/0008-define-features-in-code-as-named-choices.md) committed to a generic feature/option/choice catalogue and generic `/features` API. This design intentionally reverses that decision in favor of dedicated built-in Mirror and Dex models, endpoints, tables, and Flutter modules. **ADR-0009** is drafted as `proposed` for explicit user confirmation before superseding ADR-0008.
