# ADR Review Manifest

- Status: completed
- Review date: 2026-12-19

## Review Summary

ADR review completed for this change. The repository keeps its ADRs in `docs/adr/` (per `openspec/config.yaml`), following `docs/adr/template.md`. The design introduces one durable architectural decision, the sidecar layer boundaries with a bounded migration scope. It was drafted as ADR-0006 and accepted by the project owner on 2026-12-19. It supplements the in-force ADRs below and supersedes none of them.

## In-Force ADRs Reviewed

- [ADR-0001](../../../docs/adr/0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md): scrcpy CLI launcher with a Flutter frontend and Python sidecar (accepted)
- [ADR-0002](../../../docs/adr/0002-scrcpy-version-subprocess-worker-thread.md): run `scrcpy --version` with a blocking subprocess in a worker thread (accepted)
- [ADR-0003](../../../docs/adr/0003-scrcpy-exit-hang-on-windows.md): do not rely on scrcpy exiting after a failed connection (accepted)
- [ADR-0004](../../../docs/adr/0004-flutter-ui-mix-remix.md): style the Flutter app with Mix and build controls on Remix (accepted)
- [ADR-0005](../../../docs/adr/0005-push-sidecar-events-over-server-sent-events.md): push sidecar events to clients with server-sent events (accepted)

## New Durable ADRs Created

- [ADR-0006](../../../docs/adr/0006-organize-sidecar-with-inward-layer-boundaries.md): Organize the sidecar around inward domain and application boundaries (accepted)
