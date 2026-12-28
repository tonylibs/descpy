# Architecture Decision Records

| ADR | Title | Status | Date |
|-----|-------|--------|------|
| [0001](0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md) | Integrate scrcpy as a CLI launcher behind a Python sidecar, with a Flutter desktop UI | accepted | 2026-12-15 |
| [0002](0002-scrcpy-version-subprocess-worker-thread.md) | Run scrcpy version checks in a worker thread | accepted | 2026-12-15 |
| [0003](0003-scrcpy-exit-hang-on-windows.md) | Do not rely on scrcpy exiting after a failed connection | accepted | 2026-12-18 |
| [0004](0004-flutter-ui-mix-remix.md) | Style the Flutter app with Mix, and build controls on Remix | accepted | 2026-12-18 |
| [0005](0005-push-sidecar-events-over-server-sent-events.md) | Push sidecar events to clients with server-sent events | accepted | 2026-12-19 |
| [0006](0006-organize-sidecar-with-inward-layer-boundaries.md) | Organize the sidecar around inward domain and application boundaries | accepted | 2026-12-19 |
| [0007](0007-store-app-data-in-one-sqlite-file.md) | Store app data in one SQLite file that upgrades itself on first use | accepted | 2026-12-19 |
| [0008](0008-define-features-in-code-as-named-choices.md) | Define features in code, as options with named choices | superseded by ADR-0009 | 2026-12-20 |
| [0009](0009-model-mirror-and-dex-as-dedicated-features.md) | Model Mirror and Dex as dedicated built-in features | accepted, supersedes ADR-0008 | 2026-12-20 |
| [0010](0010-introduce-grouped-scrcpy-profiler-layer.md) | Introduce a grouped scrcpy Profiler layer between feature settings and ScrcpyOptions | accepted | 2026-12-21 |
| [0011](0011-freeze-sidecar-with-pyinstaller-onedir.md) | Freeze the Python sidecar with PyInstaller in onedir mode | accepted | 2026-12-21 |
| [0012](0012-end-the-sidecar-with-the-app-through-a-job-object.md) | End the sidecar with the app through a Windows job object | accepted | 2026-12-22 |
| [0013](0013-play-phone-sound-with-one-hidden-scrcpy.md) | Play a phone's sound with one hidden scrcpy | accepted | 2026-12-23 |
| [0014](0014-read-launcher-icons-with-an-optional-android-helper.md) | Read launcher icons with an optional Android helper | proposed | 2026-12-23 |
| [0015](0015-talk-to-the-adb-server-over-its-socket.md) | Talk to the adb server over its socket | accepted | 2026-12-23 |
| [0016](0016-layer-the-app-around-blocs-and-inject-with-riverpod.md) | Layer the app around blocs, and use Riverpod only for dependency injection | accepted | 2026-12-23 |
| [0017](0017-store-templates-as-named-choices.md) | Store templates as named choices, not as scrcpy settings | accepted | 2026-12-27 |
| [0018](0018-play-phone-sound-without-a-window.md) | Play a phone's sound without a window | accepted, changes one rule of ADR-0013 | 2026-12-28 |
