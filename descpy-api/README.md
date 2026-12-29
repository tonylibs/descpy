# descpy-api

[ARCHITECTURE.md](ARCHITECTURE.md) explains the layers and where new code goes.

Run these commands from `descpy-api/`:

```sh
uv sync
uv run fastapi dev src/descpy_api/main.py
```

In another terminal, request the scrcpy version (no device is required):

```sh
curl http://127.0.0.1:8000/scrcpy/version
```

Example response:

```json
{"version":"5.0","path":"C:\\app\\tools\\scrcpy\\scrcpy.exe"}
```

By default, scrcpy and adb are found on `PATH`. For bundled binaries, set
`DESCPY_TOOLS_MANIFEST` to a `tools.json` file, for example in PowerShell:

```powershell
$env:DESCPY_TOOLS_MANIFEST = 'C:/app/tools/tools.json'
uv run fastapi dev src/descpy_api/main.py
```

Example `tools.json`:

```json
{"scrcpy": {"path": "scrcpy/scrcpy.exe"}, "adb": {"path": "scrcpy/adb.exe"}}
```

Both entries are required: without `adb`, descpy can't list devices and reports
that it is not ready to mirror.

Relative binary paths are resolved against the manifest's directory; absolute
paths also work. A configured manifest is authoritative: invalid or missing
manifests and missing or unrunnable binaries return `503` with a `detail`
message. There is no PATH fallback when a manifest is configured. A non-zero
exit, a five-second timeout, or unrecognized version output returns `502`.
The timed-out process is killed. The placeholder `GET /` route has been removed.

## Data folder

descpy keeps its data in `descpy.db` in the app data folder of the current user, such as
`%LOCALAPPDATA%\descpy` on Windows and `~/.local/share/descpy` on Linux. Set
`DESCPY_DATA_DIR` to use another folder. It must be on a local disk, not a network drive.

The folder and the file are created when they are first needed, and a new version of descpy
upgrades the file before it uses it. Opening `/docs` doesn't touch them, but a health check
does. An older version can't open a file that a newer one upgraded: it leaves the file alone
and reports a problem. When storage doesn't work, requests that need it return `503`.

In Docker, the file is inside the container and is lost with it.

## Health check

`GET /health` tells whether descpy is ready to mirror, which needs a working
scrcpy and adb, and storage that can be written. No device is needed.

```sh
curl http://127.0.0.1:8000/health
# {"healthy":true,"reason":null,"hint":null}
```

When something is wrong, the response is still `200`, with `healthy` set to
`false` and a `reason` and `hint` to show to the user:

```json
{"healthy":false,"reason":"A required component is missing or damaged.","hint":"Reinstall descpy, then try again."}
```

The response never names internal tools. The technical cause, such as scrcpy
missing from `PATH`, is logged as a warning in the sidecar's terminal. Use
`GET /scrcpy/version` for tool details.

## List devices

`GET /devices` lists the attached Android devices:

```sh
curl http://127.0.0.1:8000/devices
# {"devices":[{"name":"Galaxy S23","serial":"R5CT1234","state":"ready","android_version":"14","api_level":34}]}
```

| `state` | Meaning |
|---|---|
| `ready` | Can be mirrored |
| `unauthorized` | The user still has to allow USB debugging on the device |
| `offline` | Anything else: not responding, in recovery mode, or no USB permission on Linux |

`name` is the name set on the device, or its model or serial when that can't be
read, for example because the device isn't ready. A phone attached over both USB
and Wi-Fi appears twice, with two serials.

`android_version` is for people, and `api_level` is the number to compare. Both are
`null` when the device isn't ready or didn't tell them within two seconds.

The first request starts adb's background server if it isn't running, which
takes about two seconds. The sidecar talks to that server on port 5037, or on
the one in `ANDROID_ADB_SERVER_PORT`, like adb itself. If adb can't be found or
started, the response is `503`, also while its server runs; if it fails or takes
more than five seconds, `502`. Requests from web
pages get `403`, as for running a feature below.

## Follow device changes

`GET /devices/events` sends the same list as a
[server-sent event](https://html.spec.whatwg.org/multipage/server-sent-events.html)
at once, and again whenever a device is plugged in, removed or changes state:

```sh
curl -N http://127.0.0.1:8000/devices/events
# data: {"devices":[]}
#
# data: {"devices":[{"name":"Galaxy S23","serial":"R5CT1234","state":"ready","android_version":"14","api_level":34}]}
```

Each event holds the whole list, so a client only keeps the latest one. States
that last less than about 200 ms, such as the `offline` a phone shows while it
connects, are not sent, and neither is a list that didn't change. After 15 seconds
without a change, the stream sends a `: ping` comment, so a client that hears
nothing for much longer can assume the connection is lost.

Each open stream has its own connection to adb's server, which is closed when the
client leaves. Errors before the first event get the same `503`, `502` and `403` as
`GET /devices`. A later failure, such as adb's server being stopped, is logged
and ends the stream: reconnect to start again. Stopping the sidecar ends open
streams too ([ADR-0005](../docs/adr/0005-push-sidecar-events-over-server-sent-events.md)).

Both endpoints list devices by serial, so a device keeps its place when its name
or state changes.

## Run Mirror or Dex

Mirror and Dex are dedicated built-in features with typed settings and endpoints
([ADR-0009](../docs/adr/0009-model-mirror-and-dex-as-dedicated-features.md)). Mirror shows
and controls a screen of the phone. Dex opens a new virtual display on the phone and shows
it in a window, like a desktop.

Read the last-used settings (or defaults on first use; neither contacts a device):

```sh
curl http://127.0.0.1:8000/mirror/settings
# {"display_id":0,"quality":"balanced","audio":true,"phone_screen":"on","window_mode":"normal"}

curl http://127.0.0.1:8000/dex/settings
# {"resolution":"1920x1080","on_close":"move","audio":true,"window_mode":"normal"}
```

Run Mirror or Dex on a device with the `serial` from `GET /devices`. Any omitted setting
uses its default:

```sh
curl -X POST http://127.0.0.1:8000/mirror/run -H "Content-Type: application/json" \
  -d '{"serial":"R5CT1234","quality":"low","audio":false}'

curl -X POST http://127.0.0.1:8000/dex/run -H "Content-Type: application/json" \
  -d '{"serial":"R5CT1234","resolution":"1280x720","audio":false}'
```

The response is `202` without waiting for scrcpy, so it means that scrcpy was started, not
that a window is open. The resolved settings are then saved in SQLite and returned by the
matching `/settings` endpoint from then on.

To pick a display for Mirror, list the device's active displays (this contacts the device
and takes a few seconds):

```sh
curl http://127.0.0.1:8000/devices/R5CT1234/displays
# {"displays":[{"id":0,"size":"1080x2340"},{"id":2,"size":"1280x720"}]}
```

| Status | Cause |
|---|---|
| `403` | A web page of another origin, or a host other than `127.0.0.1` or `localhost` |
| `422` | Unknown field, invalid setting value, or invalid/missing serial |
| `502` | Listing displays failed or took more than eight seconds |
| `503` | scrcpy or adb can't be found or started, or the app data can't be read |

scrcpy is started with the sidecar's adb, because two adb versions would keep
stopping each other's server. See [ARCHITECTURE.md](ARCHITECTURE.md#built-in-features-mirror-dex-and-camera)
for how the built-in features are structured.

## Open the camera

Camera shows a camera of the phone in a window. It needs Android 12 or later.

```sh
curl http://127.0.0.1:8000/camera/settings
# {"facing":"back","quality":"1080p","rotation":0,"microphone":false}

curl -X POST http://127.0.0.1:8000/camera/run -H "Content-Type: application/json" \
  -d '{"serial":"R5CT1234","facing":"front","quality":"720p"}'
```

| Setting | Values |
|---|---|
| `facing` | `back`, `front` |
| `quality` | `720p`, `1080p`, `1440p`: the largest 16:9 picture to use. The phone may only have a smaller one. |
| `rotation` | `0`, `90`, `180`, `270`: degrees clockwise |
| `microphone` | `true` plays the sound of the phone's microphone |

Unlike Mirror and Dex, the response takes a while. A camera that can't be opened makes
scrcpy end only after some seconds, so the sidecar watches it for 10 seconds. `202` means
that scrcpy didn't fail in that time, or that the user closed the window. It is no proof
that the picture is visible, and a later failure isn't reported. Set a client timeout of
about 30 seconds, because the camera may also have to wait for another start of scrcpy.

| Status | Cause |
|---|---|
| `409` | The phone has an Android version older than 12, so trying again doesn't help |
| `502` | The phone didn't answer, or the camera couldn't be opened, for example because another app uses it |

The other statuses are as for Mirror and Dex. Each `detail` of a `409` or `502` can be shown
to the user. The settings are saved only after a `202`.

## Open an app

List the apps that can be opened on a device, by name. `kind` is `user` for an app that
the user installed, and `system` for one that came with the phone:

```sh
curl http://127.0.0.1:8000/devices/R5CT1234/apps
# {"apps":[{"name":"Chrome","package":"com.android.chrome","kind":"system","asleep":false},
#          {"name":"Zalo","package":"com.zing.zalo","kind":"user","asleep":false}]}
```

Samsung phones disable apps that weren't used for a while until they are opened again. Such
an app comes last, with `asleep` set to `true` and its package as its `name`. Opening it wakes
it, and the next list has its name.

This contacts the device and takes a few seconds, or longer just after the phone started.
It fails after 30 seconds, so give your client a longer limit than that.

Open one of them in a window of its own:

```sh
curl -X POST http://127.0.0.1:8000/apps/run -H "Content-Type: application/json" \
  -d '{"serial":"R5CT1234","package":"com.android.chrome"}'
```

The response is `202` without waiting for scrcpy, so it means that scrcpy was started, not
that the app is open. Each request opens another window, on a new virtual display that takes
the size of the window when the user resizes it. The window's title is the app's name from the
last list, which for a sleeping app is its package. Without a template, the window starts with
the size of a phone (412x915), has sound and the best quality, shows the keyboard on the
phone, and ends the app when it closes. Add `"template_id": 1` to open the app with a
[template](#save-templates-for-opening-apps) instead. The window shows only the app, without the
phone's taskbar. A right-click goes back, and going back from the first page of the app leaves
the window black until it is closed.

The sound of a phone is always that of the whole phone, so the sidecar plays it once per
device, with an additional scrcpy that has no window
([ADR-0013](../docs/adr/0013-play-phone-sound-with-one-hidden-scrcpy.md)). It starts a second
or more after the first Mirror, Dex or app window that wants sound, and ends with the last
one, or with the sidecar, unless [Audio](#play-only-the-sound) is on. The windows themselves always get `--no-audio`. Camera's microphone
is not affected.

Two scrcpy processes that start on one device at the same time can make each other fail. The
sidecar therefore starts one only when the start before it is over, which usually takes about
a second, and a request waits for its turn. This also holds for Mirror, Dex, Camera and the
lists of apps and displays.

The sidecar only opens apps that the device has. It remembers the last list of each device
until it stops. For a package that isn't in it, the sidecar lists the apps again before it
answers, which takes as long as the request above.

| Status | Cause |
|---|---|
| `403` | A web page of another origin, or a host other than `127.0.0.1` or `localhost` |
| `404` | The device doesn't have the app, or there is no such template |
| `422` | Unknown field, an invalid or missing serial or package, or an invalid `template_id` |
| `502` | Listing the apps failed or took more than 30 seconds |
| `503` | scrcpy or adb can't be found or started, or the template can't be read |

## Save templates for opening apps

A template is a name with settings for opening any app on any device. The sidecar stores the
templates and which one is picked. The picked one is only what a client should offer first:
`POST /apps/run` uses the `template_id` that it gets, and Default without one.

```sh
curl http://127.0.0.1:8000/templates
# {"templates":[{"id":0,"name":"Default","built_in":true,"starting_size":"phone",
#   "on_close":"close","on_open":"resume","keyboard":"phone","audio":true,"quality":"best"}],
#  "selected_id":0}
curl -X POST http://127.0.0.1:8000/templates -H "Content-Type: application/json" \
  -d '{"name":"Big browser","starting_size":"1440p","audio":false}'
curl -X PUT http://127.0.0.1:8000/templates/selected -H "Content-Type: application/json" \
  -d '{"id":1}'
curl -X DELETE http://127.0.0.1:8000/templates/1
```

| Setting | Values, Default's first | Effect |
|---|---|---|
| `starting_size` | `phone`, `tablet`, `1080p`, `1440p` | 412x915, 1280x800, 1920x1080 or 2560x1440, until the window is resized. On a smaller screen, the window starts smaller and shows the whole app scaled down |
| `on_close` | `close`, `move` | Closing the window ends the app, or moves it to the phone, where it is among the recent apps |
| `on_open` | `resume`, `restart` | The app goes on where it was, or is stopped first, also in its other windows |
| `keyboard` | `phone`, `window` | Where the on-screen keyboard shows |
| `audio` | `true`, `false` | Whether the window wants the phone's sound |
| `quality` | `best`, `balanced`, `low` | 16 Mbit/s, 8 Mbit/s with 60 fps, or 2 Mbit/s with 30 fps |

`POST` needs only a `name`, and `PUT /templates/{id}` everything. A name has 1 to 40
characters, without spaces around it. Names that differ only in case count as the same, and
"Default" is taken. Default has the `id` 0 and can't be changed or deleted. Changing or
deleting a template doesn't affect open windows.

| Status | Cause |
|---|---|
| `403` | A web page of another origin, or a host other than `127.0.0.1` or `localhost` |
| `404` | No template has this `id` |
| `409` | Another template has this name |
| `422` | Unknown field, invalid or missing value, or an attempt to change Default |
| `503` | App data can't be read or written |

## Play only the sound

Audio plays the sound of a phone on this PC without a window. The phone itself is silent
meanwhile. It needs Android 11 or later.

```sh
curl -X POST http://127.0.0.1:8000/audio/start -H "Content-Type: application/json" \
  -d '{"serial":"R5CT1234"}'
curl -X POST http://127.0.0.1:8000/audio/button -H "Content-Type: application/json" \
  -d '{"serial":"R5CT1234","button":"next"}'
curl -X POST http://127.0.0.1:8000/audio/stop -H "Content-Type: application/json" \
  -d '{"serial":"R5CT1234"}'
```

`start` answers `202` before the sound plays, usually after about four seconds. Follow the
sound to learn what came of it:

```sh
curl -N http://127.0.0.1:8000/devices/R5CT1234/audio/events
# data: {"state":"connecting","reason":null,"window_plays":false,"now_playing":null}
#
# data: {"state":"playing","reason":null,"window_plays":false,
#        "now_playing":{"track":"Tone One, The Sines, Basic","app":"Example Music",
#                       "is_playing":true,"buttons":["previous","play_pause","next"]}}
```

(One line per event; wrapped here.) The first event is the state at that moment, and one
follows each change. The sound goes on when you stop following it.

| Field | Meaning |
|---|---|
| `state` | `off`, `connecting`, `playing`, or `ended` if the sound ended by itself |
| `reason` | Why it `ended`: `could_not_start`, `unlock_phone` (the same on Android 11, where the phone has to be unlocked), `disconnected` or `stopped`. It doesn't start again by itself |
| `window_plays` | An open Mirror, Dex or app window plays the sound, so it goes on after `stop` |
| `now_playing` | The app that gets the buttons, at most about two seconds old. `null` if nothing is known. Each field but `buttons` can be `null` too |

`button` is `previous`, `play_pause` or `next`, and works like the button of a headset. The
sidecar sends it once. After a `502` it may still have arrived, so don't repeat it blindly.
Some apps ignore buttons that they don't support; `buttons` lists those that the app supports.

What plays is never logged or stored, and the phone is asked only while a client follows it.

| Status | Cause |
|---|---|
| `409` | `start`: the phone has an Android version older than 11. `button`: the sound isn't on |
| `502` | The phone didn't answer |

The other statuses are as for Mirror and Dex. Each `detail` of a `409` or `502` can be shown
to the user.

## Build scrcpy profiles from Python

`descpy_api.sdk` is the import path for scripts and other Python callers. A `Profiler`
groups the settings of a scrcpy window and names no device, so one profile works for all of
them. Nothing here starts scrcpy or looks for it.

```python
from descpy_api.sdk import (
    AudioConfig,
    OptionsPipeline,
    Profiler,
    ProfilerBuilder,
    VideoConfig,
    WindowConfig,
    build_scrcpy_args,
)


def low_bandwidth(profile: ProfilerBuilder) -> ProfilerBuilder:
    return profile.video(VideoConfig(max_size=1024, bit_rate="2M")).audio(
        AudioConfig(enabled=False)
    )


desk = Profiler.for_display().apply(low_bandwidth).window(WindowConfig(title="Desk")).build()
build_scrcpy_args(desk.to_scrcpy_options("R5CT1234"))
# ["--display-id=0", "--max-size=1024", "--no-audio", "--serial=R5CT1234",
#  "--video-bit-rate=2M", "--window-title=Desk"]
```

- Start with `Profiler.for_display()`, `Profiler.for_virtual_display()` or
  `Profiler.for_camera()`. A profile shows one of them: call `clear_source()` on
  `desk.to_builder()` before you set another.
- Each group (`display`, `virtual_display`, `camera`, `video`, `audio`, `window`, `device`)
  takes its config, which replaces the group, or a function that changes the group's builder,
  such as `.video(lambda v: v.max_fps(30))`.
- `desk.merge(other)` returns a new profile with the fields that `other` sets. `None` clears a
  field, and fields that `other` doesn't mention keep their values.
- To change the compiled options, pass a pipeline. The step added last has the final say:

```python
capped = OptionsPipeline.default().hook(lambda profile, options: options.update(max_size=800))
desk.to_scrcpy_options("R5CT1234", compiler=capped)
```

Profiles can't be changed, reject unknown fields and invalid values with
`pydantic.ValidationError`, and leave out options that write files, such as `record`. For
those, use `ScrcpyOptions`.

## Build scrcpy commands from Python

Use the flat, immutable settings model for all 112 options in the pinned scrcpy
5.0 CLI. Field names follow long option names with underscores, including
negative switches such as `no_audio`. The short-only `-K`, `-M`, and `-G` flags
are `keyboard_hid`, `mouse_hid`, and `gamepad_hid`, and `--help` is `show_help`.

```python
from pathlib import Path

from descpy_api.sdk import (
    ScrcpyOptions,
    build_scrcpy_args,
    build_scrcpy_command,
    format_scrcpy_command,
)

options = ScrcpyOptions(max_size=1024, no_audio=True, window_title="My phone")
args = build_scrcpy_args(options)
# ["--max-size=1024", "--no-audio", "--window-title=My phone"]

command = build_scrcpy_command(Path("tools/scrcpy.exe"), options)
print(format_scrcpy_command(command))
```

The older paths `descpy_api.tools.scrcpy_command` and `descpy_api.tools.scrcpy_options`
keep working.

Value options default to `None` and switches to `False`; both are omitted so
scrcpy supplies its own defaults. Explicit zero values are preserved.
`tcpip=True` and `new_display=True` emit bare flags; strings supply their
values, for example `tcpip="+192.168.1.2:5555"` or `new_display="/240"`.
`pause_on_exit=False` explicitly emits `--pause-on-exit=false`.

Numbers use numeric Python types, except bitrates also accept strings such as
`"8M"`. Fixed choices use strings such as `video_codec="h265"` and
`display_orientation="90"`. Compound options use validated CLI strings:
`crop="800:600:0:0"`, `port="27183:27199"`, or
`video_codec_options="profile=1"`. In scrcpy 5.0 shortcut modifiers are
comma-separated alternatives (`"lctrl,ralt"`); `+` combinations are rejected.
Paths and free text use strings and are preserved exactly, including spaces.

Some strings are restricted because scrcpy would reject or misread them.
Bitrates and ports must not have leading zeros, which scrcpy reads as octal
(`"010M"` would mean 8M). `camera_id`, the encoders and the codec options must
not contain spaces, line breaks or shell characters. That includes backslashes,
so a codec option value cannot contain a comma. `record` must not be empty.

The model rejects unknown fields, invalid types and values, and NUL characters
with `pydantic.ValidationError`. It validates individual settings; scrcpy checks
option combinations, platform availability, and device support. Building or
formatting a command performs no binary discovery, filesystem lookup, or
process launch. `ScrcpyOptions.model_json_schema()` describes the Python
input shape, and models can be serialized with `model_dump_json()`.

`format_scrcpy_command(command, platform="windows")` uses Windows process
argument quoting; `platform="posix"` uses POSIX shell quoting. Omitting
`platform` selects the host. The string is a preview; Windows output is not
cmd.exe or PowerShell escaping. Execute argument lists directly with
`shell=False`, using the sidecar's `ProcessRunner`.

This model is not exposed by HTTP and is not an HTTP authorization policy.
Recording, adb, and device-setting options still require authorization when
executed. Over HTTP, clients can only send the typed settings accepted by
`/mirror/run`, `/dex/run`, `/camera/run` and `/templates`, a serial, a package and the
`id` of a template to `/apps/run`, and a serial and one of three named buttons to
`/audio/*`.

The tests record upstream option names and argument modes in
`tests/fixtures/scrcpy-5.0-options.json`, with the source tag and blob SHA.
On a scrcpy upgrade, update that inventory from the upstream option table,
update both `Dockerfile` and `packaging/scrcpy-win64.json`, check that the path in
`WAIT_FOR_SERVER` (`infrastructure/scrcpy/adapter.py`) is still right, review field
validators against both the CLI and server parsers, and run the integration
help comparison with the matching binary. Tests fail while `Dockerfile` or
`packaging/scrcpy-win64.json` diverges from `SCRCPY_CLI_VERSION`, and CI runs
the comparison on Ubuntu with the release pinned in the Dockerfile.

To add an option, declare a field named after it, in alphabetical order, as
`Switch`, `Value[T]` or `OptionalValue[T]`. The flag comes from the field name;
pass it to `CliOption` only when it differs, as for `show_help`. `CLI_OPTIONS`
holds the resolved flag and mode of every field.

## Packaging (Windows)

Release builds freeze `descpy-api` into a standalone PyInstaller `--onedir`
bundle (`dist/descpy-api/descpy-api.exe` + `_internal/`, including Alembic
migrations) using the optional `packaging` dependency group
([ADR-0011](../docs/adr/0011-freeze-sidecar-with-pyinstaller-onedir.md)):

```sh
uv sync --frozen --group packaging
uv run --group packaging pyinstaller --noconfirm --clean packaging/descpy-api.spec
```

The frozen entrypoint (`src/descpy_api/entrypoint.py`) accepts `--host`
(default `127.0.0.1`) and `--port` (default `8000`) and runs uvicorn with
`reload=False`. When running frozen with `DESCPY_TOOLS_MANIFEST` unset, it
automatically detects a sibling `../tools/tools.json` relative to
`descpy-api.exe`; an explicit `DESCPY_TOOLS_MANIFEST` always takes precedence,
and unfrozen dev runs keep `PATH` fallback behavior.

`packaging/scrcpy-win64.json` pins the official Windows `scrcpy` archive URL
and SHA-256 matching `SCRCPY_CLI_VERSION`. The release workflow verifies this
checksum, stages `tools/` and `THIRD_PARTY_NOTICES/`, and smoke-tests the
frozen executable via `.github/scripts/package_windows_release.py` before
creating the release zip.

## Reset connections on Windows

If clients on Windows often get `ConnectionResetError` (WinError 10054) from
`127.0.0.1`, look for a program that filters local network traffic. The known
one is AdGuard: turn off **Filter localhost** in its advanced settings. The
sidecar may have done the work and logged a normal status, so don't blindly
repeat a `POST`.

This was measured with AdGuard's network driver 8.0.93.0. With the setting on,
27 to 60 of 100 `POST` requests with `Connection: close` were reset, with both
event loops and both HTTP parsers of uvicorn. Two plain Python sockets without
the sidecar were reset too, so neither the sidecar nor uvicorn causes it. With
the setting off, or on `::1`, there were none. Others have
[reported it to AdGuard](https://github.com/AdguardTeam/AdguardForWindows/issues/6407).

Connections to adb's server aren't affected: with the setting on, none of 2,000
short ones was reset, and the frozen sidecar listed a fake phone 300 times without
an error.

To avoid the resets without changing that setting:

- Keep connections open. `Connection: keep-alive` had no resets, but a request
  on a connection that was idle for more than 5 seconds can still get no answer.
  Python's `urllib` always sends `Connection: close`; `http.client` doesn't.
- Or start the sidecar on IPv6 and call it as `localhost`:

  ```sh
  uv run python -m descpy_api.entrypoint --host ::1 --port 8000
  curl http://localhost:8000/health
  ```

## Docker

From `descpy-api/`:

```sh
docker compose up --build -d
curl http://127.0.0.1:8000/scrcpy/version
# {"version":"5.0","path":"/opt/scrcpy/scrcpy"}
docker compose down
```

The image bundles the official static scrcpy 5.0 Linux release and puts it
on `PATH`. Only the version check works inside a container: mirroring needs a
display and adb access to a device, which the container does not have.

## Tests

Run the tests:

```sh
uv run pytest
uv run pytest -m integration
uv run pytest --cov=descpy_api --cov-report=term-missing
```

Unit tests use temporary fake executables and a fake adb server on `::1`. The
integration tests run the real scrcpy and adb, and are skipped when those are
absent from `PATH`. They need no device, but leave adb's background server
running. Those in `test_real_adb_server.py` start an adb server on a port of
its own, attach a fake phone to it, and stop it again.

Lint and format:

```sh
uv run ruff check src tests
uv run ruff format src tests
```
