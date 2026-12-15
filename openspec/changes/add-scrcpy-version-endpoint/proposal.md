# Proposal

## Why

`descpy-api` has no scrcpy integration yet; it only serves a hello-world route. ADR-0001 commits the sidecar to launching a bundled `scrcpy` binary, but nothing yet proves the two foundations every later endpoint depends on: locating the binary and running it as a subprocess under uvicorn on Windows (a risk ADR-0001 calls out). A read-only version endpoint exercises both with no device, no window, and no long-lived process, and gives Flutter a post-handshake health check.

## What Changes

- Add `GET /scrcpy/version`: resolves the scrcpy binary, runs `scrcpy --version`, returns the parsed version and the resolved binary path.
- Add binary resolution: read the tools manifest (`tools.json`, per ADR-0001) when configured; fall back to the `PATH` for local development.
- Map failures to distinct HTTP errors: binary not found / not runnable → `503`; non-zero exit, timeout, or unparseable output → `502`.
- Add a test setup (pytest) with unit tests and one opt-in integration test against a real scrcpy binary.
- **BREAKING** (no known consumers): remove the placeholder `GET /` hello-world route and update the README.

Out of scope: adb version, comparing the reported version with the manifest's pinned version, per-launch token / `Host` header checks (required before the first process-spawning session endpoint, not for this read-only call), session endpoints.

## Capabilities

### New Capabilities
- `bundled-tools`: locating the external binaries the sidecar runs (scrcpy now, adb later) and reporting their identity and version over the API.

### Modified Capabilities
<!-- None: openspec/specs/ is empty. -->

## Impact

- Code: `descpy-api/src/descpy_api/` — new tool-resolution and scrcpy-runner modules, new router, `main.py` route changes.
- API: new `GET /scrcpy/version`; `GET /` removed. OpenAPI schema changes (feeds the future generated Dart client).
- Dependencies: dev-only `pytest`. No new runtime dependency.
- Config: new optional env var naming the tools manifest path.
- Docs: `descpy-api/README.md`.
