---
type: testing
title: Testing and CI
description: How to run and scope the sidecar, Flutter, integration, and CI checks, including the boundary between fake-backed coverage and manual device validation.
tags: [testing, pytest, flutter, ci, integration]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T19:00:37.209Z
sources:
  - id: openwiki-source-164e2da859b5277df81c7d94
    resource: repo://.github/workflows/ci.yml
  - id: openwiki-source-4d1d392666be6dfdd7a91a2e
    resource: repo://.github/workflows/release.yml
  - id: openwiki-source-8037e2358a2c4f9b2c722a11
    resource: repo://AGENTS.md
  - id: openwiki-source-96253360e05379030986abe7
    resource: repo://descpy-api/tests/conftest.py
  - id: openwiki-source-f690ef630eefdd618766cd6c
    resource: repo://descpy-api/tests/fake_adb_server.py
  - id: openwiki-source-f30805bb4474ea2efe74b997
    resource: repo://descpy-api/tests/test_integration.py
  - id: openwiki-source-1a559bec6454ba65f789f489
    resource: repo://descpy-app/test/architecture_test.dart
  - id: openwiki-source-ca64efee81a0a7c6a59b5676
    resource: repo://descpy-app/test/support/fake_sidecar_exe.dart
generated: { by: "openwiki/0.11.0", at: "2026-12-28T19:00:37.209Z" }
---

# Testing and CI

The automated suite does not require an Android device. Most tests exercise real process, socket, and database behavior through controlled fakes rather than mocked subprocesses. Integration tests are a separate opt-in layer for installed `scrcpy` and `adb`; a real mirror remains a manual validation responsibility.

## Run the relevant checks

Run commands from the indicated project directory. The CI equivalents use frozen dependency resolution and check formatting without rewriting files.

```sh
# descpy-api/
uv sync
uv run pytest                                      # all tests
uv run pytest tests/test_router.py::test_missing_binary_returns_503
uv run pytest -m integration                       # real scrcpy and adb on PATH; otherwise skipped
uv run ruff check src tests
uv run ruff format src tests

# descpy-app/
flutter pub get
flutter test
flutter analyze
dart format lib test

# repository root
python -m unittest discover -s .github/scripts
```

For the exact CI sequence, use the commands in [AGENTS.md](../../AGENTS.md#L23-L53). In particular, before a sidecar CI-style run use `uv sync --frozen`, and use `uv run ruff format --check src tests`; the Flutter CI run also builds a Windows debug application.

## Sidecar tests: isolated by default

[`descpy-api/tests/conftest.py`](../../descpy-api/tests/conftest.py) provides automatic isolation for ordinary tests:

- `data_dir` redirects `DESCPY_DATA_DIR` to a fresh temporary folder, protecting user data.
- Unless a test is marked `integration`, `adb_server` starts a fake adb server on a unique port and redirects the app to it. It listens on IPv6 loopback (`::1`), avoiding known localhost-filter connection resets on `127.0.0.1`.
- `start_at_once`, `forget_known_apps`, and `phone_sound` reset shared start, cache, and sound state; the sound fixture also stops remaining playback at teardown.

Use `fake_executable` when a test invokes a program. It writes an actual platform script and can select output, exit status, delay, or an executed command by the exact argument list. `fake_adb` builds on that executable and configures the fake server's devices and replies. This keeps subprocess and HTTP behavior under test instead of replacing it with a mock.

`use_manifest` writes a test `tools.json`, while `use_settings` overrides the FastAPI settings dependency for a test. `spawned` records real `Popen` calls, and `steps` combines process launches with fake-adb shell requests in execution order. For cases that need an endless stream, [`tests/test_shutdown.py`](../../descpy-api/tests/test_shutdown.py) runs a real uvicorn server because FastAPI's `TestClient` cannot consume one.

### Integration tests

[`tests/test_integration.py`](../../descpy-api/tests/test_integration.py) marks real-tool checks with `integration`. They use `scrcpy` and/or `adb` found on `PATH` and skip when their required tool is absent. They verify version and health behavior, device listing, device tracking, and a Windows-only failed-connection exit case.

Tests that inspect a phone require `DESCPY_TEST_SERIAL`; without it they skip. They use only that named device and do not open a window when checking displays or installed apps. Keep ordinary fake-backed tests separate from these environment-dependent checks.

## Flutter tests and focused infrastructure

Run the Flutter suite with `flutter test`. [`test/architecture_test.dart`](../../descpy-app/test/architecture_test.dart) scans `lib/` and fails on prohibited layer, feature, bloc/widget, or Riverpod-state imports; it also tests that those rules recognize deliberately invalid examples.

The support helpers make focused tests realistic without a real sidecar or device:

- `FakeSidecarApi` implements the app's repositories and lets a test set replies, failures, state, and waiting gates. `pumpApp` injects it through Riverpod overrides for whole-app widget tests.
- `FakeEventServer` is a raw IPv6-loopback HTTP server. Tests can observe request and connection closure and send, end, or break chunked event streams byte-by-byte.
- `FakeSidecarExe.compile()` compiles `fake_sidecar.dart` with Flutter's bundled Dart SDK to a real executable. Use it when testing the app-owned sidecar lifecycle rather than only bloc or widget state.

For screens, use the shared helpers to test a narrow 240-pixel window at 2× text scale. New controls built on a naked_ui button need a test that holds a click for two seconds. The app's architecture and UI guidance is in [Flutter app](../architecture/flutter-app.md).

## CI coverage and trigger boundary

[`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) runs three jobs:

| Job | Runner | Coverage |
|---|---|---|
| Release version tests | Ubuntu | `python3 -m unittest discover -s .github/scripts` |
| Sidecar | Ubuntu and Windows | frozen `uv` sync, Ruff lint and format check, then pytest |
| App | Windows | dependency fetch, Dart format check, analysis, tests, and a Windows debug build |

The Ubuntu sidecar runner downloads the `scrcpy` version pinned by the Dockerfile and adds it to `PATH`; therefore its complete pytest run can execute `scrcpy` integration checks. The Windows sidecar job does not install that binary.

Pull-request and `main`-push CI is skipped **only when every changed path** is among `openwiki/**`, `AGENTS.md`, `CLAUDE.md`, and `.github/workflows/openwiki-update.yml`. A change outside that set runs CI. `workflow_call` has no path filter: the manual release workflow calls CI's full job set before its build, even if a release verification concerns only an otherwise ignored path. Keep the command list in [AGENTS.md](../../AGENTS.md#L23-L53) and the workflow synchronized when changing checks.

## What automation does not prove

No automated test runs a real mirror. For every user-facing change, validate it once with a real device and once without one, then record both outcomes in the pull request. The hand-written Dart client and Pydantic models also have no contract test, so changes crossing that boundary should be exercised against the real sidecar.

Related: [Sidecar](../architecture/sidecar.md), [Flutter app](../architecture/flutter-app.md), [Windows release pipeline](release.md), and [Quickstart](../quickstart.md).
