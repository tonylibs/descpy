---
type: architecture
title: System overview and ownership
description: The processes that make up descpy, which one owns which resource, where the trust boundaries are, and what is planned but not built.
tags: [architecture, ownership, security, scrcpy, sidecar]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T07:31:24.357Z
sources:
  - id: openwiki-source-487d249d867010b0a0d86d56
    resource: repo://descpy-api/Dockerfile
  - id: openwiki-source-ba61f49b8c925e78f5d9e9e6
    resource: repo://descpy-api/src/descpy_api/api/routers/sessions.py
  - id: openwiki-source-bceb4acb48e22d2c7ac148e1
    resource: repo://descpy-api/src/descpy_api/api/web_pages.py
  - id: openwiki-source-aefc0f71aebfecada1515010
    resource: repo://descpy-api/src/descpy_api/entrypoint.py
  - id: openwiki-source-5f6d3bb3a80ab85b28447b7a
    resource: repo://descpy-app/windows/runner/app_lifetime.cpp
  - id: openwiki-source-a9fa2b65be04adc34fa93db9
    resource: repo://descpy-app/windows/runner/main.cpp
  - id: openwiki-source-029927929adc82e8071a832a
    resource: repo://docs/adr/0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md
  - id: openwiki-source-a4cc37e576cd151168b09bb6
    resource: repo://docs/adr/0003-scrcpy-exit-hang-on-windows.md
generated: { by: "claude-code", at: "2026-12-28T07:31:24.357Z" }
---

# System overview and ownership

descpy is a desktop GUI for scrcpy, the Android mirroring tool. It launches the real, version-pinned `scrcpy` program instead of implementing its protocol. A picture therefore always appears in scrcpy's own window, never inside the app.

## Processes

<!-- openwiki: mermaid parse failed and this diagram was converted to a text fence so it does not break rendering. Fix the diagram source and restore the mermaid fence. Parser error: Heuristic: an unescaped angle bracket inside a label breaks rendering; rephrase the label. -->
```text
flowchart LR
  App[descpy_app<br/>Flutter] -->|HTTP and SSE on 127.0.0.1| API[descpy-api<br/>FastAPI sidecar]
  Scripts[Scripts and agents] -->|HTTP| API
  App -.->|starts and restarts in a release| API
  API -->|starts| Scrcpy[scrcpy windows]
  API -->|local socket| Adb[adb server]
  API --> DB[(descpy.db)]
  Scrcpy --> Adb
  Adb --> Phone[Android device]
```

- **descpy-app** shows the UI and calls the API. See [Flutter app architecture](flutter-app.md).
- **descpy-api** does the work. See [Sidecar layers and HTTP API](sidecar.md).
- **scrcpy and adb** are external programs, bundled with a release and taken from `PATH` in development.
- **descpy-icon-provider** is an optional Android helper that supplies launcher icons. Nothing installs it automatically.

## Single-owner rule

ADR-0001 gives every resource exactly one owner:

| Resource | Owner |
|---|---|
| scrcpy sessions, adb operations, app data | Sidecar |
| The sidecar process itself | Flutter app |
| UI-local helpers such as opening a folder | Flutter app |

The app must never start scrcpy or adb sessions. Two owners would mean two views of what is running, duplicated flag logic and conflicting sessions on one device. A feature that needs a tool belongs in the sidecar, even if only the app uses it.

## Lifetime

On Windows the app puts itself into a job object before it starts anything. Windows then ends the sidecar, scrcpy and an adb server that descpy started when the app ends, even after a crash. If only the sidecar crashes, mirror windows stay open while it restarts. Consequences:

- Processes are ended hard, so work that must finish needs an explicit stop first.
- A program that should outlive the app must be started outside the job.

Details are in [App and sidecar lifecycle](../workflows/app-and-sidecar-lifecycle.md).

## Trust boundaries

The API starts processes, so local exposure matters.

- The sidecar binds to `127.0.0.1` by default. The Docker image binds to all interfaces inside its container.
- Web pages are refused on private or state-changing endpoints by checking `Origin` and `Host`.
- Clients send typed settings, never scrcpy arguments or shell commands.
- Names and serials from a phone are untrusted. They must not reach a shell command, a batch file or an error text.

**Not covered:** any local program can call the API. The per-launch token from ADR-0001 is still planned.

## Not built yet

- **Session tracking.** The sessions router is empty. A `202` from a run endpoint says that scrcpy was started, and nothing reports later that it ended.
- **Templates.** Only one built-in template exists, for opening apps.
- **A generated client.** ADR-0001 expected one from the OpenAPI schema; today both sides are written by hand.
- **Other platforms.** The release pipeline and lifetime guarantee are for Windows only.

When sessions are added, final state should come from scrcpy's exit codes. A scrcpy that has not exited is not proof of a working mirror (ADR-0003).

## Where decisions live

- `docs/adr/`: durable decisions, indexed in its `README.md`
- `openspec/specs/`: current behavior per capability
- `openspec/changes/`: changes in progress; finished ones move to `archive/`
