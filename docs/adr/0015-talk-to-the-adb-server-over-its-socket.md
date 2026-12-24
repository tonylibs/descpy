# ADR-0015: Talk to the adb server over its socket

**Date**: 2026-12-23
**Status**: accepted
**Deciders**: Project owner; Claude Code (research and measurements)

## Context

The sidecar starts the adb program for every question about a phone. The program only passes the question on to adb's server, which listens on a local port. The project owner mostly uses phones over Wi-Fi and wants pairing and discovery in descpy. The server pushes the wireless phones that it discovers to a connected client, while `adb help` lists only a command that prints them once.

[ADR-0006](0006-organize-sidecar-with-inward-layer-boundaries.md) says that tool integration remains CLI-based. [ADR-0001](0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md) rules out scrcpy's wire protocol, because it needs an exact version match, but doesn't mention adb's.

## Decision

The sidecar talks to adb's server over its local socket, with a small asyncio client of its own in `infrastructure/adb/`. The bundled adb program is still used to start that server and to check the version, and scrcpy keeps using it. This is an exception to ADR-0006 for adb only: scrcpy stays CLI-based, and the rest of ADR-0006 stays in force.

## Alternatives Considered

### Alternative 1: Keep starting the adb program
- **Pros**: no protocol code; adb handles every version difference.
- **Cons**: a process per question, and discovery has to poll.
- **Why not**: live discovery is the main reason for this change.

### Alternative 2: `adbutils`
- **Pros**: maintained, MIT license, covers most services.
- **Cons**: version 2.12.0 blocks, its device tracking leaves out the model and reports differences, it can pick another adb than the bundled one, and it adds four packages to the frozen sidecar.
- **Why not**: tracking and starting the server would have to be written anyway, and little else is needed.

### Alternative 3: `adb-shell`, which talks to phones without a server
- **Pros**: needs no adb program.
- **Cons**: scrcpy needs the server, and both would compete for a phone on USB. Its last release is from 2023.
- **Why not**: it can't work next to scrcpy.

## Consequences

### Positive
- Discovery, pairing and connecting can build on one client, with changes pushed instead of polled.
- Over Wi-Fi, reading a phone's name and Android version takes 43 ms instead of 101 ms.
- Following devices needs no process per client, so none is left behind if the sidecar is killed.

### Negative
- descpy maintains protocol code, and its tests need a fake server.
- adb is used in two ways: the socket for questions, the program to start the server.

### Risks
- **Local filters reset connections**: AdGuard's "Filter localhost" does so for short HTTP connections. Mitigation: tested with adb's server on 2026-12-23, and none of 2,000 connections was reset. A reading request is also repeated once.
- **The service that reports discovered phones isn't in the protocol documentation that was checked**, so an adb update could change it. Mitigation: the bundled adb is pinned, and an integration test covers every service in use.
- **A server of another adb version**: mitigation: opening a device stream runs `adb start-server`, which replaces it, as every adb command does today.
- **The client grows into an adb library**: mitigation: add a service only with the feature that needs it. No endpoint passes on shell commands.
