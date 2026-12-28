# ADR Review Manifest

- Status: completed
- Review date: 2026-12-28

## Review Summary

ADR review completed for this change. The repository keeps its ADRs in `docs/adr/` (per `openspec/config.yaml`). The requirement asks for sound without a window, which ADR-0013 ruled out, so this got an ADR of its own. It is accepted because the project owner made that decision in the requirement. No ADR is superseded. The number 0017 is taken by an open pull request.

## In-Force ADRs Reviewed

- [ADR-0001](../../../docs/adr/0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md): integrate scrcpy as a CLI launcher behind a Python sidecar, with a Flutter desktop UI (accepted)
- [ADR-0002](../../../docs/adr/0002-scrcpy-version-subprocess-worker-thread.md): run scrcpy version checks in a worker thread (accepted)
- [ADR-0003](../../../docs/adr/0003-scrcpy-exit-hang-on-windows.md): do not rely on scrcpy exiting after a failed connection (accepted)
- [ADR-0004](../../../docs/adr/0004-flutter-ui-mix-remix.md): style the Flutter app with Mix, and build controls on Remix (accepted)
- [ADR-0005](../../../docs/adr/0005-push-sidecar-events-over-server-sent-events.md): push sidecar events to clients with server-sent events (accepted)
- [ADR-0006](../../../docs/adr/0006-organize-sidecar-with-inward-layer-boundaries.md): organize the sidecar around inward domain and application boundaries (accepted)
- [ADR-0007](../../../docs/adr/0007-store-app-data-in-one-sqlite-file.md): store app data in one SQLite file that upgrades itself on first use (accepted)
- [ADR-0009](../../../docs/adr/0009-model-mirror-and-dex-as-dedicated-features.md): model Mirror and Dex as dedicated built-in features (accepted, supersedes ADR-0008)
- [ADR-0010](../../../docs/adr/0010-introduce-grouped-scrcpy-profiler-layer.md): introduce a grouped scrcpy Profiler layer between feature settings and `ScrcpyOptions` (accepted)
- [ADR-0011](../../../docs/adr/0011-freeze-sidecar-with-pyinstaller-onedir.md): freeze the Python sidecar with PyInstaller in onedir mode (accepted)
- [ADR-0012](../../../docs/adr/0012-end-the-sidecar-with-the-app-through-a-job-object.md): end the sidecar with the app through a Windows job object (accepted)
- [ADR-0013](../../../docs/adr/0013-play-phone-sound-with-one-hidden-scrcpy.md): play a phone's sound with one hidden scrcpy (accepted; ADR-0018 changes when it runs)
- [ADR-0015](../../../docs/adr/0015-talk-to-the-adb-server-over-its-socket.md): talk to the adb server over its socket (accepted)
- [ADR-0016](../../../docs/adr/0016-layer-the-app-around-blocs-and-inject-with-riverpod.md): layer the app around blocs, and use Riverpod only for dependency injection (accepted)

## New Durable ADRs Created

- [ADR-0018](../../../docs/adr/0018-play-phone-sound-without-a-window.md): play a phone's sound without a window (accepted)
