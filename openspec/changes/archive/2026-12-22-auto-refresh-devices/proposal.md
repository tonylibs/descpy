# Proposal

## Why

The device list only changes when the user presses refresh. After plugging in a phone or allowing USB debugging, the app keeps showing an outdated list, and it offers Mirror for phones that are gone. This is DESCPY-3 (UC2 "See my devices").

## What Changes

- **API**: add `GET /devices/events`, a stream of server-sent events. The first event is the current device list, and another one follows whenever the list changes. Each event has the same content as `GET /devices`.
- **API**: both endpoints list devices in a fixed order, by serial, so that a device that didn't change never moves.
- **API**: the sidecar ends open streams when it shuts down. Without this, one open app would keep the sidecar from stopping or reloading.
- **App**: device rows appear, disappear and change without user action.
- **App**: when updates stop, the list stays, a small "Reconnecting…" hint appears, and the app reconnects by itself.
- **App**: when the selected device is unplugged or stops being ready, the selection is cleared for good. Today it comes back with the device.
- **App**: a list that couldn't be loaded is also retried without pressing refresh. Refresh stays as a fallback.

Assumptions, since the task doesn't settle them:

- While "Reconnecting…" is shown, the app doesn't switch to "descpy service isn't running", even when the service stays down. The task asks for the list to stay. Pressing refresh or Mirror still leads to that view.
- A device that is unplugged and plugged in again isn't selected again. The task says that the selection clears.
- If the service answers but can't list devices, for example because adb is broken, that isn't a lost connection. The app then shows the existing message or banner instead of the hint.

Out of scope:

- What happens to a running mirror when its device is unplugged (session tasks, DESCPY-8 to DESCPY-10).
- Starting or restarting the sidecar from the app (DESCPY-14).
- Leaving the issue banner or the service-down view without Retry.

## Capabilities

### New Capabilities

None.

### Modified Capabilities
- `devices`: adds the event stream, the fixed order, live updates in the app and reconnecting. Changes how the selection, refresh and a failed list behave.

## Impact

- **API code**: adb tracking in `tools/`, a new route in the devices router, and a small module that ends streams on shutdown.
- **API contract**: one new endpoint. `GET /devices` keeps its format, but its order changes from adb's to by serial.
- **App code**: the sidecar client gets a streaming call in place of the single device request. The shared device state in `core/devices/` and the Devices section change.
- **Dependencies**: none added. FastAPI and the Dart `http` package already support streaming.
- **Docs**: a new ADR for the event stream, the three READMEs and `AGENTS.md`.
- **Order**: `devices` is still part of the finished change `list-devices`. That change must be archived first.
