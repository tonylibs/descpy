# Design

## Context

See [proposal.md](proposal.md) for motivation and [specs/](specs/) for requirements. What shapes the approach:

- `resolve_tool(name, settings)` already works for any tool name, so `resolve_tool("adb", settings)` needs no change.
- `_get_scrcpy_version()` holds the subprocess rules from AGENTS.md (no console window, `stdin` closed, time limit, error mapping). adb needs the same rules.
- `adb devices` starts adb's background server when none is running. Measured on Windows with adb 37.0.1 on a spare port: 2.2 s for a cold start and 0.1 s after that. Reading through pipes doesn't hang although the server outlives the command, and after a cold start was cut off by a time limit, the next call succeeded.
- `adb devices -l` gives a model such as `SM_S938B`, with every special character replaced by `_`. The same phone's own name, from `settings get global device_name`, is readable. Reading it took 0.5 s over Wi-Fi.
- App features must not import from each other, and the app's request time limit is 10 s.

## Goals / Non-Goals

**Goals:**
- One helper for running a short command, used for both scrcpy and adb.
- Device and selection state in `core/`, where the sessions feature (DESCPY-8) can use it.

**Non-Goals:**
- `adb track-devices`, polling or push updates (DESCPY-3).
- A cache of names or devices. Each request asks adb.
- Telling USB from Wi-Fi devices, or merging one phone that is attached both ways. It appears twice, with two serials.
- A per-launch token, or the web page check on every route. Those come with the sessions API.

## Decisions

### D1. Shared helper for short commands
`tools/process.py` gets `run_tool(path, args, *, label, timeout) -> str`, extracted from `_get_scrcpy_version()`. It raises the same `ToolUnavailableError` and `ToolExecutionError` messages, built from `label`. stdout and stderr are captured separately, because adb prints "daemon not running" notices to stderr, and those must not reach the parser. It stays synchronous, and callers wrap it in `asyncio.to_thread` (ADR-0002).

scrcpy's version check merges stderr into stdout today, and a test asserts that. scrcpy 5.0 prints its version to stdout, so the check can use the helper; the integration test confirms it, and the assertion changes.

### D2. List with `adb devices -l`, and parse strictly
`tools/adb.py` holds `Device(name, serial, state)`, `DeviceState`, `get_adb_version()`, `list_devices()` and a pure `parse_devices()`.

- Output without the `List of devices attached` header is a `ToolExecutionError`, like unrecognized version output.
- A serial can contain spaces: adb names some Wi-Fi devices `adb-XXXX (2)._adb-tls-connect._tcp`. The parser therefore looks for the first known state word after the serial instead of splitting on whitespace.
- A device line without a known state is skipped and logged, so one odd device doesn't hide the others.

| adb state | `state` |
|---|---|
| `device` | `ready` |
| `unauthorized`, `authorizing` | `unauthorized` |
| `offline`, `connecting`, `recovery`, `sideload`, `rescue`, `bootloader`, `host`, `detached`, `no permissions…` | `offline` |

*Alternative:* talk to the adb server's socket, or add a Python adb library. Rejected: ADR-0001 wraps the command-line tools, and one command is enough.

### D3. Ask ready devices for their name
For each ready device, the sidecar runs `adb -s <serial> shell settings get global device_name`, all in parallel, with a limit of 2 s. An error, a timeout, an empty answer or `null` falls back to the model with `_` replaced by a space, then to the serial. The command is fixed and the serial comes from adb, so no client input reaches a shell.

The listing has a limit of 5 s. Together that is 7 s at most, within the app's 10 s.
*Alternative:* the model only, which costs no extra command. Rejected: Samsung and others report codes, and the task asks for a friendly name.

### D4. `GET /devices`
`routers/devices.py` returns `{"devices": [...]}`. The object leaves room for more fields, and the app's client already expects objects. The app-wide handlers map tool errors to 502 and 503. The hints are not in the response: they are UI text, and `state` is enough for other clients.

The route uses `reject_web_pages`, which moves from `routers/poc.py` to `routers/web_pages.py`. AGENTS.md requires the check only for endpoints that change something. Here it stops a page from reading serials and phone names through DNS rebinding.

### D5. Health checks both tools
`GET /health` runs the scrcpy and adb version checks with `asyncio.gather`, so the worst case stays 5 s. `adb version` doesn't start the server or need a device. The response and its texts don't change.

### D6. A serial for `/poc/mirror`
The optional body is a Pydantic model with one field, `serial` (not empty, no NUL, unknown fields forbidden). The route builds its arguments with `build_scrcpy_args(ScrcpyOptions(window_title=..., max_size=1024, serial=...))`, which gives `--serial=<value>` as one argument. A value that looks like an option therefore stays a value. This was checked with `--record=x.mp4`.

`202` still only means that scrcpy was started. With an unknown serial, scrcpy exits by itself.

### D7. scrcpy uses the sidecar's adb
`launch_scrcpy()` takes the adb path and sets `ADB` in the child's environment. scrcpy 5.0 documents that variable, and a test run confirmed it is used. Without it, two adb versions would keep stopping each other's server, and refreshing the list could end a running mirror. ADR-0001 already plans this. `/poc/mirror` therefore responds `503` when adb is missing.

### D8. App structure
```
lib/core/api/device.dart                     # Device, DeviceState
lib/core/devices/device_providers.dart       # devicesProvider, selectedDeviceProvider
lib/core/theme/status_colors.dart            # moved from features/health/
lib/features/devices/devices_section.dart    # title, refresh, and which body to show
lib/features/devices/device_tile.dart
lib/features/mirror/mirror_button.dart       # replaces open_mirror_button.dart and mirror_screen.dart
```
- `DevicesSection` takes an `actionBuilder: Widget Function(Device)`. `app.dart` passes `MirrorButton.new`, so neither feature imports the other, as with `HealthShell(child: ...)`.
- `openMirror()` takes the serial. `fetchDevices()` rejects a malformed body, including an unknown state, with `SidecarResponseException`.
- `mirrorLaunchProvider` becomes a family keyed by serial, so each row shows its own result. Its `ref.mounted` and readiness rules stay.

### D9. Map device state to views

| State | Section body | Refresh |
|---|---|---|
| Not ready, first check running | "Looking for devices…" | Disabled |
| Not ready, problem found | "Devices appear here once descpy is ready." | Disabled |
| First load | "Looking for devices…" | Disabled |
| Loaded, with devices | List | Enabled |
| Loaded, empty | Empty state | Enabled |
| Loading again | Current list, empty state or message | Disabled |
| Failed | "Couldn't load devices. Refresh to try again." | Enabled |

- `devicesProvider` is an auto-disposed `FutureProvider` that only the "ready" branch watches. It therefore loads when descpy becomes ready and starts without an old value, so the empty state never flashes.
- The error case is matched before the value, as in `canMirrorProvider`, because a failed refresh still carries the old list.
- A failed load invalidates `healthProvider`. That leads to the service-down view or the banner when they apply. It can't loop: a check that stays healthy doesn't change `canMirrorProvider`, so nothing loads again.

### D10. Selection
The notifier stores the chosen serial. `selectedDeviceProvider` returns the device only while it is in the current list and ready, so an unplugged device stops being selected without extra code. When it comes back, it is selected again. Nothing is selected automatically.

## Risks / Trade-offs

- [An existing `tools.json` without `adb` makes descpy unhealthy] → Intended, since devices can't be listed without adb. The sidecar log names the missing entry, and the READMEs show the new format.
- [The selection has no effect yet] → DESCPY-8 uses it. The task asks for it now.
- [More code depends on the temporary `/poc/mirror`] → One optional field and one client method. The sessions API replaces both, and AGENTS.md records the exception.
- ["Disconnected, reconnect the cable" is wrong for a Wi-Fi device, or on Linux without USB permissions] → The task defines three states. The log line and `adb devices` show the real one.
- [A phone can be unplugged after the list loads] → Mirror then opens nothing until a refresh, as today. DESCPY-3 and the sessions API address this.
- [`device_name` may be a personal name] → It stays on the machine, is not logged, and web pages can't read it (D4).
- [The sidecar starts an adb server that keeps running afterwards] → Normal adb behavior. Stopping it on exit belongs with sidecar supervision (DESCPY-14).
