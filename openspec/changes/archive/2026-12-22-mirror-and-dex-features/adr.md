# ADR Review Manifest

- Status: completed
- Review date: 2026-12-20

## Review Summary

ADR review completed for this change. The repository keeps its ADRs in `docs/adr/` (per `openspec/config.yaml`). The revised design replaces ADR-0008's generic feature/option/choice catalogue with dedicated, hard-coded Mirror and Dex built-in features across the sidecar and Flutter app. It was drafted as ADR-0009 and accepted by the project owner on 2026-12-20, superseding ADR-0008.

## In-Force ADRs Reviewed

- [ADR-0001](../../../../docs/adr/0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md): scrcpy CLI launcher with a Flutter frontend and Python sidecar (accepted)
- [ADR-0002](../../../../docs/adr/0002-scrcpy-version-subprocess-worker-thread.md): run blocking subprocess calls in a worker thread (accepted)
- [ADR-0003](../../../../docs/adr/0003-scrcpy-exit-hang-on-windows.md): do not rely on scrcpy exiting after a failed connection (accepted)
- [ADR-0004](../../../../docs/adr/0004-flutter-ui-mix-remix.md): style the Flutter app with Mix and build controls on Remix (accepted)
- [ADR-0005](../../../../docs/adr/0005-push-sidecar-events-over-server-sent-events.md): push sidecar events to clients with server-sent events (accepted)
- [ADR-0006](../../../../docs/adr/0006-organize-sidecar-with-inward-layer-boundaries.md): organize the sidecar around inward domain and application boundaries (accepted)
- [ADR-0007](../../../../docs/adr/0007-store-app-data-in-one-sqlite-file.md): store app data in one SQLite file that upgrades itself on first use (accepted)
- [ADR-0008](../../../../docs/adr/0008-define-features-in-code-as-named-choices.md): define features in code, as options with named choices (superseded by ADR-0009)

## New Durable ADRs Created

- [ADR-0009](../../../../docs/adr/0009-model-mirror-and-dex-as-dedicated-features.md): Model Mirror and Dex as dedicated built-in features (accepted, supersedes ADR-0008)
