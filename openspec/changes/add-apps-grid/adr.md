# ADR Review Manifest

- Status: completed
- Review date: 2026-12-22

## Review Summary

ADR review completed for this change. The repository keeps its ADRs in `docs/adr/` (per `openspec/config.yaml`). The highest number in use is 0011. The open PR [tonylibs/descpy#22](https://github.com/tonylibs/descpy/pull/22) adds 0012.

The design introduces no major durable architectural decisions, so no repository-level ADRs were created:

- Apps is one more dedicated feature (ADR-0009) with its own ports, use cases and adapters (ADR-0006).
- The Default template is a Profiler, and the package is added through a decorator, the extension point that ADR-0010 describes. How user templates are stored, and whether one is tied to an app, stays open for DESCPY-4.
- The packages of the last app list are kept in memory behind a port. Nothing outside the sidecar depends on this, and it can be replaced without a migration.
- scrcpy starts on a device only when the start before it is over, because they share a file on the device. This is a rule inside `ScrcpyAdapter` that no caller depends on.
- `202` means started, and scrcpy's log isn't read to find out whether the app opened (ADR-0003).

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

## New Durable ADRs Created

- None - no major durable architectural decisions were introduced.
