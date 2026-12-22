# ADR Review Manifest

- Status: completed
- Review date: 2026-12-21
- Original migration review completed: 2026-12-19
- Highest ADR sequence reviewed: 0010

## Review Summary

ADR review completed for the original layer migration and the grouped Profiler extension. Repository-level decisions remain in `docs/adr/`, following `docs/adr/template.md`.

ADR-0006 records the original migration and was accepted on 2026-12-19. The supplied ADR-0010 records the Profiler extension; the owner explicitly accepted it on 2026-12-21. Its existing draft was reused without creating a duplicate ADR. It refines ADR-0009's internal direct settings-to-options mapping while retaining dedicated features, typed HTTP contracts, SQLite tables, and Flutter modules. It does not supersede ADR-0009 or revive ADR-0008. No additional durable decisions were identified, and prior accepted ADR files remain unchanged.

## In-Force ADRs Reviewed

- [ADR-0001](../../../docs/adr/0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md): CLI integration, sidecar ownership, and typed client input boundaries (accepted).
- [ADR-0002](../../../docs/adr/0002-scrcpy-version-subprocess-worker-thread.md): short subprocess work in worker threads (accepted).
- [ADR-0003](../../../docs/adr/0003-scrcpy-exit-hang-on-windows.md): scrcpy environment workaround and session-state constraints (accepted).
- [ADR-0004](../../../docs/adr/0004-flutter-ui-mix-remix.md): shared Flutter styling and controls (accepted).
- [ADR-0005](../../../docs/adr/0005-push-sidecar-events-over-server-sent-events.md): SSE state delivery and shutdown ownership (accepted).
- [ADR-0006](../../../docs/adr/0006-organize-sidecar-with-inward-layer-boundaries.md): inward layer dependencies and bounded migration scope (accepted).
- [ADR-0007](../../../docs/adr/0007-store-app-data-in-one-sqlite-file.md): lazy, single-file SQLite storage and migration ownership (accepted).
- [ADR-0009](../../../docs/adr/0009-model-mirror-and-dex-as-dedicated-features.md): dedicated Mirror/Dex features and typed external contracts (accepted, supersedes ADR-0008).
- [ADR-0010](../../../docs/adr/0010-introduce-grouped-scrcpy-profiler-layer.md): grouped Profiler data, functional builders, and decorator compilation (accepted).

[ADR-0008](../../../docs/adr/0008-define-features-in-code-as-named-choices.md) was also reviewed for the supersession chain. It is superseded by accepted ADR-0009 and does not constrain this design.

## New Durable ADRs Created

- [ADR-0006](../../../docs/adr/0006-organize-sidecar-with-inward-layer-boundaries.md): created for the original migration; accepted on 2026-12-19.
- [ADR-0010](../../../docs/adr/0010-introduce-grouped-scrcpy-profiler-layer.md): existing owner-supplied draft reused for the extension; accepted on 2026-12-21. No additional ADR was created for this extension.
