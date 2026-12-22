# ADR Review Manifest

- Status: completed
- Review date: 2026-12-22

## Review Summary

ADR review completed for this change. The repository keeps its ADRs in `docs/adr/` (per `openspec/config.yaml`). The design contains one durable decision: Windows ends the sidecar with the app through a job object, and a release build runs once per Windows session. It was drafted as ADR-0012 and accepted by the project owner on 2026-12-22. It chooses between the mitigations for orphaned processes that ADR-0001 lists, and supersedes no ADR.

## In-Force ADRs Reviewed

- [ADR-0001](../../../../docs/adr/0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md): Integrate scrcpy as a CLI launcher behind a Python sidecar, with a Flutter desktop UI
- [ADR-0002](../../../../docs/adr/0002-scrcpy-version-subprocess-worker-thread.md): Run scrcpy version checks in a worker thread
- [ADR-0003](../../../../docs/adr/0003-scrcpy-exit-hang-on-windows.md): Do not rely on scrcpy exiting after a failed connection
- [ADR-0004](../../../../docs/adr/0004-flutter-ui-mix-remix.md): Style the Flutter app with Mix, and build controls on Remix
- [ADR-0005](../../../../docs/adr/0005-push-sidecar-events-over-server-sent-events.md): Push sidecar events to clients with server-sent events
- [ADR-0006](../../../../docs/adr/0006-organize-sidecar-with-inward-layer-boundaries.md): Organize the sidecar around inward domain and application boundaries
- [ADR-0007](../../../../docs/adr/0007-store-app-data-in-one-sqlite-file.md): Store app data in one SQLite file that upgrades itself on first use
- [ADR-0009](../../../../docs/adr/0009-model-mirror-and-dex-as-dedicated-features.md): Model Mirror and Dex as dedicated built-in features (supersedes ADR-0008)
- [ADR-0010](../../../../docs/adr/0010-introduce-grouped-scrcpy-profiler-layer.md): Introduce a grouped scrcpy Profiler layer between feature settings and ScrcpyOptions
- [ADR-0011](../../../../docs/adr/0011-freeze-sidecar-with-pyinstaller-onedir.md): Freeze the Python sidecar with PyInstaller in onedir mode

## New Durable ADRs Created

- [ADR-0012](../../../../docs/adr/0012-end-the-sidecar-with-the-app-through-a-job-object.md): End the sidecar with the app through a Windows job object (accepted)
