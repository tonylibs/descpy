---
type: architecture
title: System overview and ownership
description: Runtime topology, single-owner boundaries, local API trust boundary, and deployment modes for descpy, including shared phone-sound ownership.
tags: [architecture, ownership, security, scrcpy, sidecar]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T18:33:44.769Z
sources:
  - id: openwiki-source-136fc3b098262a4a544ee19a
    resource: repo://descpy-api/compose.yaml
  - id: openwiki-source-487d249d867010b0a0d86d56
    resource: repo://descpy-api/Dockerfile
  - id: openwiki-source-ecb32b31c2f0b9ad1c9e5623
    resource: repo://descpy-api/README.md
  - id: openwiki-source-ba61f49b8c925e78f5d9e9e6
    resource: repo://descpy-api/src/descpy_api/api/routers/sessions.py
  - id: openwiki-source-bceb4acb48e22d2c7ac148e1
    resource: repo://descpy-api/src/descpy_api/api/web_pages.py
  - id: openwiki-source-bfadccd60d0a628d902faa78
    resource: repo://descpy-api/src/descpy_api/domain/templates/entities.py
  - id: openwiki-source-aefc0f71aebfecada1515010
    resource: repo://descpy-api/src/descpy_api/entrypoint.py
  - id: openwiki-source-08190e1f6f6f70a98e92e857
    resource: repo://descpy-api/src/descpy_api/infrastructure/repositories/templates/models.py
  - id: openwiki-source-294d5ebc0d6f57de6f2d2856
    resource: repo://descpy-api/src/descpy_api/infrastructure/repositories/templates/repository.py
  - id: openwiki-source-bfd857a796c941eb666031b3
    resource: repo://descpy-api/src/descpy_api/main.py
  - id: openwiki-source-2a0fee49f0415892eaf47393
    resource: repo://descpy-app/lib/core/data/app_config.dart
  - id: openwiki-source-41ca4c3c9e9ea7b2919c3990
    resource: repo://descpy-app/lib/core/data/sidecar/sidecar_process.dart
  - id: openwiki-source-5f6d3bb3a80ab85b28447b7a
    resource: repo://descpy-app/windows/runner/app_lifetime.cpp
  - id: openwiki-source-a9fa2b65be04adc34fa93db9
    resource: repo://descpy-app/windows/runner/main.cpp
  - id: openwiki-source-029927929adc82e8071a832a
    resource: repo://docs/adr/0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md
  - id: openwiki-source-a4cc37e576cd151168b09bb6
    resource: repo://docs/adr/0003-scrcpy-exit-hang-on-windows.md
  - id: openwiki-source-f9a2e695e904452009f5e464
    resource: repo://docs/adr/0013-play-phone-sound-with-one-hidden-scrcpy.md
  - id: openwiki-source-01b60757a303203ef891634a
    resource: repo://docs/adr/0018-play-phone-sound-without-a-window.md
generated: { by: "openwiki/0.11.0", at: "2026-12-28T18:33:44.769Z" }
---

# System overview and ownership

descpy is a Flutter desktop GUI and a local Python API for the `scrcpy` Android mirroring tool. Rather than implementing scrcpy’s wire protocol, the sidecar launches the version-pinned `scrcpy` CLI; mirrored content therefore appears in scrcpy’s native window, not inside Flutter. The local API is also intended for scripts and AI agents. This is the architectural choice in [ADR-0001](../../docs/adr/0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md) and the project [README](../../README.md).

## Runtime topology

```mermaid
flowchart LR
  Flutter["Flutter desktop app"] -->|"local HTTP"| Sidecar["descpy-api FastAPI sidecar"]
  Clients["Scripts and AI agents"] -->|"local HTTP"| Sidecar
  Flutter -->|"starts and supervises in Windows releases"| Sidecar
  Sidecar -->|"launches"| Scrcpy["scrcpy processes and native windows"]
  Sidecar -->|"runs operations through"| Adb["adb"]
  Scrcpy -->|"uses"| Adb
  Adb -->|"connects"| Device["Android device"]
  Sidecar -->|"persists"| Data["sidecar app data"]
```

This diagram shows the current process boundaries: Flutter is an API client and release supervisor; the FastAPI sidecar is the sole operational boundary for device tooling and persisted app state. `main.py` registers routers for health, devices, apps, `scrcpy`, Mirror, Dex, Camera, Audio, templates, sessions, and events, so these features share one sidecar API surface. See [Sidecar layers and HTTP API](sidecar.md) and [Flutter app architecture](flutter-app.md).

## Single-owner boundaries

Each resource has one owner, rather than being jointly controlled by the two desktop processes:

| Resource | Owner | Boundary consequence |
|---|---|---|
| `scrcpy` sessions and `adb` operations | Sidecar | Flutter must not construct or launch `scrcpy`/`adb` sessions. |
| Sidecar-owned application data | Sidecar | API clients use the same settings and templates rather than maintaining their own copies. |
| Sidecar process startup and supervision | Flutter application | A bundled Windows app starts and watches its own sidecar. |
| UI-local OS helpers | Flutter application | These stay outside the API process boundary. |
| A phone’s captured sound | `PhoneSound` in the sidecar | Windows and the explicit Audio mode share one hidden `scrcpy` player per phone. |

The rule prevents split session registries, duplicated command construction, and conflicting device launches. It also explains why the Flutter app starts the sidecar but never directly starts `scrcpy` or `adb`. [ADR-0001](../../docs/adr/0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md) defines this allocation; [scrcpy processes](../integrations/scrcpy-processes.md) covers the process integration in more detail.

### Shared sound ownership

Audio is not a second independent player. The sidecar opens Mirror, Dex, and app windows without sound, then uses one hidden `scrcpy` for the phone when an eligible window needs sound or when Audio is explicitly on. `PhoneSound` owns both that player and Audio state, avoiding the echo that two simultaneous players would produce. The Audio router exposes start, stop, media-button, and per-device server-sent-event endpoints, but its request and state behavior belongs in [Phone audio](../workflows/phone-audio.md), not this overview. This ownership model is the combined decision of [ADR-0013](../../docs/adr/0013-play-phone-sound-with-one-hidden-scrcpy.md) and [ADR-0018](../../docs/adr/0018-play-phone-sound-without-a-window.md).

## Deployment and lifetime modes

### Bundled Windows application

`main()` loads `AppConfig` before constructing the widget tree. In a Windows release with no `DESCPY_API_URL`, configuration selects a free loopback port and resolves the bundled `sidecar\descpy-api.exe`; development and builds configured with `DESCPY_API_URL` instead use an externally started sidecar. The chosen URL stays fixed for the app run, including sidecar restarts.

The release supervisor waits up to 30 seconds for the sidecar to answer, restarts an unexpectedly stopped sidecar up to three times with a one-second delay, and resets the consecutive-restart count after a minute of uptime. On Windows, the runner assigns itself to a kill-on-close Job Object before Flutter starts; closing the app consequently ends its job children, including the sidecar and processes it started. A per-session mutex optionally enforces one app instance. See [App and sidecar lifecycle](../workflows/app-and-sidecar-lifecycle.md) and [Quickstart](../quickstart.md).

### Development, external clients, and Docker

During development, a developer starts the API separately (by default at `http://127.0.0.1:8000`) and `flutter run` connects to it. Scripts and AI agents can likewise use the API, but they are API clients—not alternative process owners. A portable Windows release contains the application, sidecar, and tools, so it does not require a separate Python, `scrcpy`, or `adb` installation.

Docker is a distinct API-oriented deployment mode: it bundles static scrcpy 5.0 and is useful for the documented `/scrcpy/version` check. The container does not have the display and device `adb` access required for mirroring, so it is not a desktop-mirroring runtime.

## Local API trust boundary

The API can launch local processes, making its loopback HTTP boundary security-sensitive. Browser-page protection accepts only the `127.0.0.1` and `localhost` host names and rejects requests with a mismatched `Origin`; this mitigates cross-site browser requests and DNS rebinding. It is deliberately not authentication: local programs can still call the API. ADR-0001 identifies a per-launch token as intended additional protection, but the current guard does not implement it.

The API is designed around typed feature requests, not raw shell commands or arbitrary `scrcpy` arguments. This boundary lets the Flutter application, scripts, and agents reuse the same local control plane while the sidecar retains ownership of executable invocation.

## Implemented capabilities and explicit gaps

The sidecar currently exposes implemented operational features including health checks, device discovery, app listing and launching, Mirror, Dex, Camera, templates, and Audio. App templates are persisted by the sidecar; `Default` is the immutable, built-in fallback rather than a user-editable row.

**Session tracking is not implemented.** Although `main.py` registers the sessions router, the router is explicitly reserved and declares no endpoints. Do not interpret an asynchronous launch response as a session record or a guarantee that a mirror remains usable. This is separate from the implemented launch and Audio APIs above. See [Launching sessions](../workflows/launching-sessions.md).

For operational setup and supported checks, use [Quickstart](../quickstart.md). Decision records in [/docs/adr/](../../docs/adr/) explain durable choices; behavior specifications in [/openspec/specs/](../../openspec/specs/) describe the current accepted behavior.
