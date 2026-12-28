---
type: testing
title: Testing and CI
description: Commands, fixtures and fakes for testing the sidecar and the Flutter app, what integration tests need, and what CI does and does not cover.
tags: [testing, pytest, flutter, ci, fixtures]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T07:31:24.357Z
sources:
  - id: openwiki-source-164e2da859b5277df81c7d94
    resource: repo://.github/workflows/ci.yml
  - id: openwiki-source-96253360e05379030986abe7
    resource: repo://descpy-api/tests/conftest.py
  - id: openwiki-source-f690ef630eefdd618766cd6c
    resource: repo://descpy-api/tests/fake_adb_server.py
  - id: openwiki-source-f30805bb4474ea2efe74b997
    resource: repo://descpy-api/tests/test_integration.py
  - id: openwiki-source-ca64efee81a0a7c6a59b5676
    resource: repo://descpy-app/test/support/fake_sidecar_exe.dart
generated: { by: "claude-code", at: "2026-12-28T07:31:24.357Z" }
---

# Testing and CI

Tests of both projects need no Android device. They prefer real processes, sockets and databases with fake counterparts over mocks, because most bugs here come from process and connection behavior.

## Commands

```sh
# descpy-api/
uv run ruff check src tests
uv run ruff format --check src tests
uv run pytest
uv run pytest tests/test_router.py            # one file

# descpy-app/
dart format --output=none --set-exit-if-changed lib test
flutter analyze
flutter test

# repository root
python -m unittest discover -s .github/scripts
```

## Sidecar

Some fixtures in `tests/conftest.py` apply to every test by themselves:

| Fixture | Protects |
|---|---|
| `data_dir` | The user's database: each test gets its own folder |
| `adb_server` | The user's adb server: each test gets a fake one on its own port |
| `start_at_once` | Test speed: starts do not wait for each other |
| `phone_sound`, `forget_known_apps` | Tests from each other's shared state |

Others are building blocks:

- `fake_executable` writes a real script with a chosen output, exit code and delay, also per list of arguments. Use it instead of mocking `subprocess`.
- `fake_adb` prepares the devices, names and Android versions that the fake server reports.
- `use_manifest` points the app at a `tools.json` with fake tools. `use_settings` overrides settings through dependency overrides, not environment variables.
- `spawned` records started processes, and `steps` lists what happened in order.

FastAPI's `TestClient` cannot read an endless stream, so `tests/test_shutdown.py` runs a real uvicorn server.

The fake adb server listens on `::1`. On `127.0.0.1`, AdGuard's "Filter localhost" setting resets such connections. If local requests fail with WinError 10054, look there first.

### Integration tests

Tests marked `integration` use the real `scrcpy` and `adb` from `PATH`, and are skipped if these are missing. A test that needs a phone only uses the one named in `DESCPY_TEST_SERIAL`. `tests/test_real_adb_server.py` attaches a fake phone to a real adb server.

## Flutter app

| Part | How to test it |
|---|---|
| Repositories | `MockClient`; device streams with `fake_event_server.dart` |
| Own sidecar | `fake_sidecar.dart`, compiled to a real program by `fake_sidecar_exe.dart` |
| Blocs | `FakeSidecarApi` for every repository, `FakeSidecar` for the process state |
| Settings features | The shared cases in `settings_bloc_cases.dart` |
| Widgets | `pumpApp`, which shows the whole page with the same fakes |

Give each screen a test in a narrow window with 2x text. Controls built on a naked_ui button need a test that holds a click for two seconds.

## Structure tests

Both projects check their layer rules in a test: `tests/test_architecture.py` and `test/architecture_test.dart`. Other tests keep facts in step:

- scrcpy options against the inventory, and its version against both pins
- database migrations against the table models
- importing the sidecar starts no process and opens no file for writing

Nothing compares the Dart JSON code with the Pydantic models, so a mismatch shows up only when the app runs against the real sidecar.

## CI

`.github/workflows/ci.yml` runs on pull requests, on pushes to `main` and as the first check of a release.

| Job | System | Covers |
|---|---|---|
| Release scripts | Ubuntu | Unit tests of `.github/scripts` |
| Sidecar | Ubuntu and Windows | Lint, format, pytest |
| App | Windows | Format, analyze, tests, debug build |

Only the Ubuntu sidecar job installs scrcpy, so only there do the integration tests that need it run.

**Not covered:** a real mirror. Try a user-facing change once with a device and once without, and list both in the pull request.

When commands change, update `ci.yml` and the list in `AGENTS.md` together.

Related: [Windows release pipeline](release.md), [Sidecar](../architecture/sidecar.md), [Flutter app](../architecture/flutter-app.md).
