---
type: workflow
title: Launching Mirror, Dex, Camera and apps
description: What happens from a click to a scrcpy window for each feature, how settings and app lists are remembered, how icons are loaded, and what a success answer means.
tags: [mirror, dex, camera, apps, icons, workflow]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T07:31:24.357Z
sources:
  - id: openwiki-source-b907cb42f6f974d6e75f4243
    resource: repo://descpy-api/src/descpy_api/api/routers/camera.py
  - id: openwiki-source-3f74339724d552e10cd68409
    resource: repo://descpy-api/src/descpy_api/application/apps/run_app.py
  - id: openwiki-source-98fc6d6ef1f0583f68f66d68
    resource: repo://descpy-api/src/descpy_api/application/camera/run_camera.py
  - id: openwiki-source-c1ae8fafcced84e15723fe97
    resource: repo://descpy-api/src/descpy_api/application/mirror/run_mirror.py
  - id: openwiki-source-de4e6974147fc1518b727f43
    resource: repo://descpy-api/src/descpy_api/domain/apps/options.py
  - id: openwiki-source-0c851bd1350beac946157c50
    resource: repo://descpy-api/src/descpy_api/domain/camera/entities.py
  - id: openwiki-source-4addde3927f5dd6547ea544d
    resource: repo://descpy-api/src/descpy_api/infrastructure/adb/app_icons.py
  - id: openwiki-source-3d092a4040b28c38b71fb40d
    resource: repo://descpy-api/src/descpy_api/infrastructure/scrcpy/adapter.py
  - id: openwiki-source-fd999b3f6b7d67fe819dfdd4
    resource: repo://descpy-app/lib/features/apps/presentation/bloc/apps_bloc.dart
  - id: openwiki-source-3da53336e345a3d6ac5aca64
    resource: repo://descpy-icon-provider/src/app/descpy/iconprovider/IconProvider.java
generated: { by: "claude-code", at: "2026-12-28T07:31:24.357Z" }
---

# Launching Mirror, Dex, Camera and apps

| Feature | Shows | Request | Settings saved |
|---|---|---|---|
| Mirror | The phone's screen | `POST /mirror/run` | Yes |
| Dex | A new virtual display, the phone as a desktop | `POST /dex/run` | Yes |
| Camera | A camera of the phone | `POST /camera/run` | Yes |
| Apps | One app on a virtual display of its own | `POST /apps/run` | No, uses `DEFAULT_TEMPLATE` |

**A `202` means that scrcpy was started, not that a picture is visible.** Nothing reports later that a window failed or was closed, because session tracking is not built.

## Mirror and Dex

1. The bloc loads the saved settings when its mode is opened. Edits are kept as a draft on top of them.
2. A click sends the resolved settings with the serial of the target device.
3. `RunMirror` or `RunDex` compiles the settings through the [Profiler](../concepts/scrcpy-profiler.md) and launches scrcpy.
4. Only then are the settings saved. A failed save is logged and the request still succeeds, since failing would make the user open a second window.

## Camera

Camera differs in two ways:

- **It checks the phone first.** scrcpy needs Android 12 (API level 31). An older phone gives `409`. The app also disables Camera for a phone that it knows is too old, but the sidecar decides.
- **It watches the start.** A camera that is in use fails late, so the request waits up to 10 seconds. An early exit with an error gives `502` and a text for the user.

With a wait for an earlier start on the same phone, an answer can take about 21 seconds. The app allows 30.

## Apps

### Listing

`GET /devices/{serial}/apps` asks scrcpy for the apps, which can take up to 30 seconds. It then adds apps that the phone has put to sleep, which scrcpy leaves out. These are named by their package, because adb cannot tell their name. If finding them fails, the others are still returned.

The sidecar remembers the last list of each device in memory. The app keeps the last lists too, so changing the mode or device shows something at once while a new list loads.

### Opening

`RunApp` accepts only a serial and a package:

1. It looks the package up in the remembered list, and lists the apps again if it is missing.
2. A package that the device does not have gives `404`.
3. The window title is the app's name from that list, never a text from the client. It is shortened to 200 characters.
4. `StartAppDecorator` adds the package to the default template for this launch only.

An app counts as opening for at least 3 seconds in the UI. The answer comes before the window, and without the delay users would click again and get two windows.

### Icons

Icons are optional. They need the `descpy-icon-provider` helper, which users build, sign and install themselves; descpy never installs it. Without it, letter tiles are shown.

- Tiles ask for an icon when they are built. `AppIconCache` joins the requests of a frame into batches of up to 12.
- The sidecar only asks for apps in its remembered list that are not asleep, and runs at most two reads at once.
- It accepts only 64×64 PNG images of at most 20 KiB. Any failure means no icon, never an error.
- The endpoint requires the header `x-descpy-app-icons: 1`, which a plain web form cannot set.
- On the phone, the helper answers only the debugging shell.

## Failures in the app

A failed launch shows the message from the API and asks for a health check. If the user has changed device or mode meanwhile, the result is dropped. See [Flutter app architecture](../architecture/flutter-app.md).

## Extending

- **A setting:** follow the list in [Scrcpy options and the Profiler](../concepts/scrcpy-profiler.md).
- **A feature:** give it its own domain model, schemas, table and Flutter feature folder. Launch it only through `ScrcpyAdapter`, which queues starts and handles sound. See [Running scrcpy processes](../integrations/scrcpy-processes.md).
- **A client timeout** must stay longer than the sidecar's limits for the same request.

## Tests

Sidecar: `test_mirror_and_dex_*.py`, `test_camera_*.py`, `test_apps_*.py`, `test_app_icons.py` and `test_sleeping_apps.py`. App: the folders under `test/features/`. No automated test opens a real mirror, so try a change with a phone.
