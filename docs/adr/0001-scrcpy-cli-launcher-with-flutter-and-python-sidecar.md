# ADR-0001: Integrate scrcpy as a CLI launcher behind a Python sidecar, with a Flutter desktop UI

**Date**: 2026-12-15
**Status**: accepted
**Deciders**: Project owner; Claude Code (research assist)

## Context

descpy is a desktop GUI for scrcpy, comparable to existing scrcpy GUI apps (guiscrcpy, Escrcpy, ScrcpyHub). Besides the GUI, its Python API (`descpy-api`, FastAPI) must be usable by other clients such as scripts and AI agents.

scrcpy offers no official API or SDK. A program can either launch the `scrcpy` binary, or speak the client/server wire protocol to `scrcpy-server` directly. That protocol requires an exact client/server version match and has no backward compatibility. The third-party Python clients are pinned to old server versions: `py-scrcpy-client` targets 1.20, while upstream is at 4.x or later. Launcher-style GUIs get new upstream features just by exposing flags. Apps that re-implement the client (QtScrcpy) carry a large codebase and lag upstream.

## Decision

1. **scrcpy integration**: descpy launches the bundled, version-pinned `scrcpy` CLI as a subprocess. Mirroring happens in scrcpy's own SDL window. descpy does not implement the scrcpy wire protocol or use third-party scrcpy Python SDKs.
2. **Stack**: a Flutter desktop frontend talks to a local Python FastAPI sidecar (`descpy-api`). The sidecar runs scrcpy and adb.
3. **Single-owner rule**: every resource has exactly one owner.

| Resource | Owner |
|---|---|
| scrcpy sessions (spawn, track, stop) | Python sidecar |
| adb operations (devices, pair, tcpip, connect) | Python sidecar |
| App data (profiles, settings, session history) | Python sidecar |
| The sidecar process (spawn, handshake, supervise) | Flutter |
| UI-local OS helpers (open folder, reveal file) | Flutter |
| Diagnostics while the sidecar is down (`--version` checks only) | Flutter, read-only |

Flutter never spawns scrcpy or adb sessions. Both sides find the binaries through one bundled `tools.json` manifest (paths plus the pinned scrcpy version).

## Alternatives Considered

### Alternative 1: Implement the scrcpy wire protocol ("API") in Python
- **Pros**: Full programmatic control (frames, input injection); video can be embedded in the app's own UI.
- **Cons**: The exact-version rule means every scrcpy upgrade is a protocol port. Video decode and render become our code. Much larger surface.
- **Why not**: Not needed for a launcher-style GUI. We can revisit this in a separate ADR if the app ever needs video inside its own UI, such as a multi-device grid.

### Alternative 2: Third-party Python scrcpy SDK (`scrcpy-client`, `mysc`, `pyscrcpy`, `scrcpy-core`)
- **Pros**: Less code up front.
- **Cons**: Pinned to stale server versions and maintained irregularly. Inherits the same exact-version problem with someone else's schedule.
- **Why not**: Dependency risk without the benefits of the CLI path.

### Alternative 3: Flutter only (Dart spawns scrcpy/adb, no Python)
- **Pros**: One language, one process to ship, no Python runtime to bundle.
- **Cons**: Nothing outside the GUI can reuse the logic.
- **Why not**: The API must serve non-GUI clients (scripts, agents).

### Alternative 4: Both Flutter and Python spawn scrcpy/adb
- **Pros**: Flutter could launch sessions without the sidecar.
- **Cons**: Two session registries (split brain): API clients can't see sessions the UI started. Flag and path logic duplicated in Dart and Python. Conflicting sessions on the same device. Two process trees that can leave orphans.
- **Why not**: Breaks the single source of truth that justifies keeping the API.

## Consequences

### Positive
- New upstream scrcpy features become available by exposing their flags.
- A single session and device registry, visible to every API client.
- The FastAPI OpenAPI schema generates the Dart client, which keeps the contract in sync.
- Session state comes from scrcpy's documented exit codes (0 normal, 1 initial connection failed, 2 device disconnected), not from log parsing. [ADR-0003](0003-scrcpy-exit-hang-on-windows.md) adds one exception: on Windows, scrcpy may never exit after a failed connection, so one log line serves as a backstop.

### Negative
- Three things to ship: the Flutter app, a frozen Python sidecar, and the scrcpy/adb binaries.
- Mirroring stays in a separate native window and cannot be embedded in the Flutter UI.
- Flutter must manage the sidecar lifecycle (startup handshake, crash handling, shutdown).

### Risks
- **Sidecar exposure on localhost**: the API spawns processes, so it is reachable by local processes and by browsers (CSRF, DNS rebinding). Mitigation: bind to `127.0.0.1` on a random port, require a per-launch token passed from Flutter via env, validate the `Host` header, and expose no raw `adb shell` endpoint.
- **Orphaned processes**: Mitigation: the sidecar exits on stdin EOF, and the sidecar plus its children run in a Windows Job Object (kill-on-close). The app also enforces a single instance.
- **Graceful stop on Windows**: `terminate()` is a hard kill and may leave unfinalized mp4 recordings. Mitigation: default recordings to mkv, and spike `CTRL_BREAK_EVENT` with a new process group.
- **asyncio subprocess under uvicorn on Windows**: some event-loop setups raise `NotImplementedError`. The 2026-12-15 development-server spike reproduced this for the scrcpy version endpoint; [ADR-0002](0002-scrcpy-version-subprocess-worker-thread.md) records the worker-thread fallback. Frozen-build and long-lived session checks remain necessary.
- **Console window flashes**: Mitigation: `CREATE_NO_WINDOW` and `--pause-on-exit=false`.
- **adb server version conflicts** with a user-installed adb: Mitigation: point scrcpy's `ADB` env var at the same adb the sidecar uses. Prefer the system adb when present, and stop the adb server on exit only if descpy started it.
- **Flag drift across scrcpy versions**: Mitigation: pinned bundled binary, a per-version flag schema, and a CI diff of `scrcpy --help` on each upgrade.
- **Antivirus and SmartScreen flags on frozen Python and unsigned binaries**: Mitigation: code-sign all executables and the installer, and use PyInstaller onedir rather than onefile.
- **Licensing of bundled binaries**: ship the scrcpy (Apache-2.0) NOTICE and the FFmpeg/SDL notices, and confirm the adb redistribution terms.

## Open Questions

- Platform scope: Windows only, or macOS and Linux too (macOS notarization, Linux packaging format)?
- Policy for multiple sessions per device (for example mirror plus camera).
- Sidecar packager: PyInstaller or Nuitka.

## References

- scrcpy developer docs (protocol, standalone server, version matching): https://github.com/Genymobile/scrcpy/blob/master/doc/develop.md
- scrcpy man page (exit status, options): https://github.com/Genymobile/scrcpy/blob/master/app/scrcpy.1
- py-scrcpy-client: https://github.com/leng-yue/py-scrcpy-client
- guiscrcpy features: https://github.com/srevinsaju/guiscrcpy/blob/main/docs/FEATURES.md
- Escrcpy: https://github.com/US00126/escrcpy
- QtScrcpy: https://github.com/barry-ran/QtScrcpy
