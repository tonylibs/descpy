## Why

Today the app can only mirror a device with fixed settings through a temporary endpoint, and users need both configurable Mirror and a desktop mode on a new virtual display (Dex). An earlier iteration of this change modeled Mirror and Dex behind a generic runtime feature/option/choice catalogue (ADR-0008), which stripped away typed OpenAPI schemas, forced every option into untyped strings, and prevented the Flutter app from giving Mirror and Dex dedicated models and UI. Treating Mirror and Dex as explicit, first-class built-in features keeps the sidecar API self-documenting for scripts and AI agents, gives both features strongly typed domain models and storage, and lets the app tailor Mirror and Dex screens directly.

This change implements [DESCPY-6](https://app.notion.com/p/4382f73e4fd9817f85d7c0a964777490).

## What Changes

- Model **Mirror** and **Dex** as dedicated, hard-coded built-in features across the sidecar and Flutter app—no generic feature catalogue, option metadata API, or stringly-typed option maps.
- Add dedicated typed Mirror endpoints: `GET /mirror/settings` (returns the last-used Mirror settings or defaults, without contacting a device) and `POST /mirror/run` (validates typed Mirror settings, launches scrcpy, and remembers them).
- Add dedicated typed Dex endpoints: `GET /dex/settings` (returns the last-used Dex settings or defaults, without contacting a device) and `POST /dex/run` (validates typed Dex settings, launches scrcpy, and remembers them).
- Add `GET /devices/{serial}/displays` to list a device's active displays (`id` and optional `size`, main screen first) for Mirror's screen picker and non-GUI clients.
- Store the last-used settings for Mirror and Dex in dedicated SQLite tables (`mirror_settings` and `dex_settings`, migration `0002`), falling back per field to defaults when a stored value is no longer valid.
- Build dedicated Mirror and Dex feature modules in the Flutter app (`lib/features/mirror/` and `lib/features/dex/`) with typed Dart models, feature-specific option forms, mode selection between Mirror and Dex, and a Run action targeting the selected device (or the only ready device).
- Remove the earlier generic `/features` endpoints, generic `domain/features/` catalogue, `feature_choices` table, and generic `lib/features/launcher/` UI from this unmerged branch.
- **BREAKING**: remove `POST /poc/mirror`, and the Mirror button on each device row. The app is the only known client.

Out of scope: user templates (DESCPY-5), tracking or stopping sessions (DESCPY-8), one session per device, and choosing apps to start.

## Capabilities

### New Capabilities

- `mirror`: Built-in Mirror feature—typed Mirror settings (screen, quality, audio, phone screen, window mode), `GET /mirror/settings` and `POST /mirror/run`, remembering last-used settings, and dedicated Mirror UI in the app.
- `dex`: Built-in Dex feature—typed Dex settings (resolution, when the window closes, audio, window mode), `GET /dex/settings` and `POST /dex/run`, remembering last-used settings, and dedicated Dex UI in the app.

### Modified Capabilities

- `devices`: Add `GET /devices/{serial}/displays` to list active displays of a device. Remove `POST /poc/mirror` and the Mirror button on each device row; selecting a device now decides where Mirror or Dex runs.
- `app-appearance`: The keyboard scenario for rows no longer uses the Mirror button.

## Impact

- **Sidecar**: new dedicated `mirror` and `dex` packages in `domain/`, `application/`, and `infrastructure/repositories/`, plus `application/devices/list_displays.py`, `api/routers/mirror.py`, `api/routers/dex.py`, and typed schemas in `api/schemas/`. Replace the unreleased `0002_feature_choices.py` migration with `0002_mirror_and_dex_settings.py` (`mirror_settings` and `dex_settings`). Remove generic `features` packages, `UnknownFeatureError`, `InvalidChoiceError`, and `api/routers/poc.py`.
- **App**: typed Dart models (`mirror_settings.dart`, `dex_settings.dart`, `device_display.dart`, `window_mode.dart`), five typed methods in `SidecarApi`, `deviceDisplaysProvider` in `core/devices/`, shared `LaunchBar` and `ChoiceGroup` in `core/ui/`, dedicated `features/mirror/` and `features/dex/` modules, and a Mirror/Dex switcher in `app.dart`. Remove generic `features/launcher/` and `core/api/feature*.dart`.
- **API**: five new endpoints (`GET /mirror/settings`, `POST /mirror/run`, `GET /dex/settings`, `POST /dex/run`, `GET /devices/{serial}/displays`), one removed (`POST /poc/mirror`). All new endpoints reject web pages.
- **Docs**: both READMEs, `descpy-api/ARCHITECTURE.md`, `AGENTS.md`, and proposed ADR-0009 superseding ADR-0008.
- **Depends on**: `adopt-mix-remix-styling`, `restyle-device-controls` and `auto-refresh-devices`. They are merged but not archived, and this change edits requirements that they add. Archive them first, in this order.
