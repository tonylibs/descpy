Follow `docs/adr/0001` through `0007` and `docs/adr/0009` (once accepted, superseding `0008`). Reuse the existing `ProcessRunner.run(..., env=...)`, `ScrcpyAdapter.list_displays` / `launch`, `targetDeviceProvider`, and `ChoiceGroup` work already on this branch; replace all generic feature/choice code with dedicated Mirror and Dex implementations. Write or update each test first and see it fail.

## 1. Sidecar Domain (Mirror and Dex)

- [x] 1.1 Add shared `WindowMode` (`normal`, `always_on_top`, `fullscreen`) to `domain/scrcpy/entities.py` alongside `Display`
- [x] 1.2 Create `domain/mirror/` (`entities.py`, `ports.py`) with `MirrorQuality`, `PhoneScreen`, `MirrorSettings` (`to_scrcpy_options`, `from_stored`, `display_id` bounds `0..2^31-1`), and `MirrorSettingsStore` protocol
- [x] 1.3 Create `domain/dex/` (`entities.py`, `ports.py`) with `DexResolution`, `DexOnClose`, `DexSettings` (`to_scrcpy_options`, `from_stored`), and `DexSettingsStore` protocol
- [x] 1.4 Remove `domain/features/`, remove `UnknownFeatureError` and `InvalidChoiceError` from `domain/errors.py`, and remove their mappings from `api/errors.py`
- [x] 1.5 Add exhaustive unit tests covering every enum combination for `MirrorSettings.to_scrcpy_options` and `DexSettings.to_scrcpy_options` (verifying exact flags, fixed Dex `--display-ime-policy=fallback`, absence of `--no-control` / `--start-app` / `--no-vd-system-decorations`, and per-field fallback in `from_stored`)

## 2. Sidecar Storage (SQLite)

- [x] 2.1 Replace unreleased migration `0002_feature_choices.py` with hand-written `0002_mirror_and_dex_settings.py` creating `mirror_settings` and `dex_settings` single-row tables
- [x] 2.2 Implement `MirrorSettingsRepository` in `infrastructure/repositories/mirror/` and `DexSettingsRepository` in `infrastructure/repositories/dex/` using `SqliteBase.run`, and remove `infrastructure/repositories/features/`
- [x] 2.3 Test both repositories against a real SQLite database: defaults when empty, upsert persistence across a new `SqliteBase`, independence between Mirror and Dex rows, per-field fallback on outdated stored values, upgrading from `0001`, and `test_shipped_migrations_match_the_models`

## 3. Sidecar Use Cases and HTTP API

- [x] 3.1 Add `application/mirror/` (`get_settings.py`, `run_mirror.py`), `application/dex/` (`get_settings.py`, `run_dex.py`), and `application/devices/list_displays.py`, and remove `application/features/`
- [x] 3.2 Add unit tests for all five use cases with in-memory fakes (defaults, saved settings, launch before save, failed launch saves nothing, failed save logs error without failing launch, display sorting)
- [x] 3.3 Add typed Pydantic schemas in `api/schemas/mirror.py`, `api/schemas/dex.py`, and `api/schemas/devices.py` (with `extra="forbid"`, `DeviceSerial`, explicit enums/bools/int bounds, and defaults) and remove `api/schemas/features.py`
- [x] 3.4 Add `api/routers/mirror.py` (`GET /mirror/settings`, `POST /mirror/run`), `api/routers/dex.py` (`GET /dex/settings`, `POST /dex/run`), and `GET /devices/{serial}/displays` on `api/routers/devices.py`, all behind `reject_web_pages`; wire providers in `api/deps.py` and routers in `main.py`, and remove `api/routers/features.py`
- [x] 3.5 Replace `tests/test_features_api.py` and `tests/test_features_catalogue.py` with API tests for `/mirror/*`, `/dex/*`, and `/devices/{serial}/displays` using fake executables (flags, `202` without waiting, sidecar's `ADB`, odd serials like `--record=x.mp4`, `422` for invalid values/unknown fields/bad serials, `403` for web pages, `502`/`503` without echoing tool output, persistence across requests, and OpenAPI schema checks)

## 4. App: Typed API Models and Device Displays

- [x] 4.1 Replace `lib/core/api/feature.dart` and `feature_parser.dart` with typed models: `window_mode.dart`, `mirror_settings.dart`, `dex_settings.dart`, and `device_display.dart` (with `fromJson`, `toJson`, `copyWith`, defaults, and display label formatting)
- [x] 4.2 Update `SidecarApi`, `HttpSidecarApi`, and `FakeSidecarApi` with `fetchMirrorSettings`, `runMirror`, `fetchDexSettings`, `runDex`, and `fetchDeviceDisplays` (mapping malformed responses to `SidecarException`), removing generic feature/choice methods
- [x] 4.3 Add `deviceDisplaysProvider` to `lib/core/devices/device_providers.dart` (invalidating `healthProvider` on `SidecarException`)
- [x] 4.4 Replace `test/core/api/features_api_test.dart` with unit tests for all five API methods and malformed response handling

## 5. App: Dedicated Mirror and Dex UI

- [x] 5.1 Add shared `LaunchBar` widget in `lib/core/ui/` (Run button, target device name or disabled reason, live-region launch status) using design tokens and `AppButton`
- [x] 5.2 Create `lib/features/mirror/` (`mirror_providers.dart`, `mirror_options_section.dart`, `mirror_run_section.dart`) with explicit Screen (backed by `deviceDisplaysProvider` with refresh, error state, and fallback to Main screen), Quality, Audio, Phone screen, and Window controls, keeping unsaved edits across mode switches
- [x] 5.3 Create `lib/features/dex/` (`dex_providers.dart`, `dex_options_section.dart`, `dex_run_section.dart`) with explicit Resolution, When the window closes, Audio, and Window controls, keeping unsaved edits across mode switches
- [x] 5.4 Update `lib/app.dart` with built-in Mirror/Dex mode selection cards (`SelectableRow`, Mirror selected by default) composing `[ModeCards, activeOptionsSection, DevicesSection, activeRunSection]`, and remove `lib/features/launcher/`
- [x] 5.5 Replace `test/features/launcher/` with dedicated widget tests under `test/features/mirror/` and `test/features/dex/` covering all `mirror` and `dex` spec scenarios (including device display fallback, late display responses, health invalidation on error, disabled states, result clearing, and narrow window at 2x text scale)

## 6. Documentation

- [x] 6.1 Update `README.md`, `descpy-api/README.md`, `descpy-app/README.md`, `descpy-api/ARCHITECTURE.md`, and `AGENTS.md` to document dedicated Mirror and Dex architecture and endpoints (referencing ADR-0009)

## 7. Verification

- [x] 7.1 Run all CI checks listed in `AGENTS.md` for both `descpy-api/` (`uv run ruff check`, `ruff format --check`, `pytest` with coverage >= 80% on new code, `test_architecture.py`) and `descpy-app/` (`dart format`, `flutter analyze`, `flutter test`, `flutter build windows --debug`)
- [x] 7.2 Break the implementation behind each new test category once and confirm the test fails
- [x] 7.3 Manually verify with the sidecar, Flutter app, and an Android emulator (`emulator-5554`, never a physical phone): run Mirror with defaults, custom options, and a simulated second display; run Dex at two resolutions and both close modes; restart both and confirm settings pre-fill; remove the second display and confirm Main screen is selected
- [x] 7.4 Manually verify with no ready device attached and with the sidecar stopped
- [x] 7.5 Run `openspec validate mirror-and-dex-features --type change --strict` before archiving
