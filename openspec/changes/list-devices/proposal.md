# Proposal

## Why

Users can't see which phones descpy can mirror. The app has one "Open mirror" button that doesn't say which device it uses, and nothing happens when no phone is attached, when USB debugging isn't allowed yet, or when two phones are attached. This is DESCPY-2 (UC2 "See my devices"). Starting a session (DESCPY-8) also needs a device to pick.

## What Changes

- **API**: add `GET /devices`. It lists the attached Android devices, each with a friendly `name`, its `serial` and a `state` of `ready`, `unauthorized` or `offline`.
- **API**: `POST /poc/mirror` accepts an optional device `serial`. Requests without one work as before.
- **API**: `GET /health` also checks adb. descpy can't list or mirror devices without it.
- **App**: a Devices section lists the devices by name with a state indicator. Ready devices show their serial, the others a one-line hint.
- **App**: a manual refresh, an empty state, and a message when the list can't be loaded.
- **App**: one ready device can be selected. Nothing uses the selection until DESCPY-8.
- **App**: each ready device has its own Mirror button. These replace the single "Open mirror" button.

**BREAKING** for existing `tools.json` files: a manifest must now name `adb` as well as `scrcpy`. Without an `adb` entry, `GET /health` reports unhealthy and the app blocks mirroring.

Decided with the project owner: the Mirror button is part of this task, although sessions come later. `AGENTS.md` says not to build on `/poc/mirror`, so the serial is a deliberate, small exception until the sessions API replaces that endpoint.

Differences from the Notion wireframe:

- The wireframe shows a model name for an unauthorized phone. adb doesn't report one until the user allows debugging, so the serial is shown instead.
- The name is the one set on the phone, such as "Galaxy S23", and the model only when that can't be read. Some makers' model is a code, such as "SM S911B".
- Hints use the wording of the page's "States" list, which differs slightly from the drawing.

Out of scope:

- Refreshing when a device is plugged in or unplugged (DESCPY-3).
- Templates, tracking or stopping a session, and one session per device (DESCPY-4 to DESCPY-10).
- Pairing or connecting to a device over Wi-Fi. Devices that adb is already connected to over Wi-Fi are listed.

## Capabilities

### New Capabilities
- `devices`: which Android devices are attached, whether each can be mirrored, and how the app lists, selects and mirrors them.

### Modified Capabilities
- `app-health`: descpy is healthy only when the device connection tool works too, not just the mirroring tool.
- `bundled-tools`: adb is located in the same way as scrcpy, and scrcpy uses that same adb.

## Impact

- **API code**: new adb code in `tools/`, a new router, and changes to the health and POC routers. Running a short command moves to a shared helper, and the web page check moves out of the POC router.
- **API contract**: one new endpoint and one optional request field.
- **App code**: a device call in the sidecar client, shared device state in `core/`, a new `features/devices/` folder, and a per-device button in `features/mirror/`. The status colors move to `core/`.
- **Dependencies**: none added.
- **Docs**: the three READMEs and `AGENTS.md`.
- **Order**: `app-health` is still part of the finished change `app-health-check`. That change must be archived first.
