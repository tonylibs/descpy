# ADR Review Manifest

- Status: completed
- Review date: 2026-12-21

## Review Summary

ADR review completed for this change. The repository keeps its ADRs in `docs/adr/` (per `openspec/config.yaml`), following `docs/adr/template.md`. The highest existing ADR number is `0007`.

No major durable architectural decisions were introduced and no repository-level ADRs were created: adding a manual GitHub Actions release workflow with tag-only SemVer and portable Windows `.zip` packaging is reversible CI/release automation and does not constrain application architecture. The deferred packaging architecture choice in ADR-0001 (freezing the Python sidecar with PyInstaller vs Nuitka and bundling scrcpy/adb) remains explicitly out of scope for this change and will warrant its own ADR when tackled.

## In-Force ADRs Reviewed

- [ADR-0001](../../../docs/adr/0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md): Integrate scrcpy as a CLI launcher behind a Python sidecar, with a Flutter desktop UI (accepted)
- [ADR-0002](../../../docs/adr/0002-scrcpy-version-subprocess-worker-thread.md): Run scrcpy version checks in a worker thread (accepted)
- [ADR-0003](../../../docs/adr/0003-scrcpy-exit-hang-on-windows.md): Do not rely on scrcpy exiting after a failed connection (accepted)
- [ADR-0004](../../../docs/adr/0004-flutter-ui-mix-remix.md): Style the Flutter app with Mix, and build controls on Remix (accepted)
- [ADR-0005](../../../docs/adr/0005-push-sidecar-events-over-server-sent-events.md): Push sidecar events to clients with server-sent events (accepted)
- [ADR-0006](../../../docs/adr/0006-organize-sidecar-with-inward-layer-boundaries.md): Organize the sidecar around inward domain and application boundaries (accepted)
- [ADR-0007](../../../docs/adr/0007-store-app-data-in-one-sqlite-file.md): Store app data in one SQLite file that upgrades itself on first use (accepted)

## New Durable ADRs Created

- None - no major durable architectural decisions were introduced.
