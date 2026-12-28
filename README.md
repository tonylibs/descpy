# descpy

A desktop GUI for [scrcpy](https://github.com/Genymobile/scrcpy), the tool for mirroring and controlling Android devices.

descpy launches the real `scrcpy` command-line tool rather than reimplementing it, so new scrcpy features become available by exposing their flags. A local Python API runs scrcpy and adb, and the desktop UI is one client of that API. Scripts and AI agents can use the same API.

> **Status: early development.** The Flutter app (`descpy-app`) is a proof of concept with one screen: it shows whether descpy is ready to mirror, keeps the list of attached devices up to date by itself, runs Mirror, Dex (your phone as a desktop) or Camera (your phone's camera in a window) on one of them, opens its apps in windows of their own, with templates for their size, sound and more, and plays its sound without a window, all through the Python API (`descpy-api`). Session tracking is not built yet.

## How it works

```
┌──────────────────┐   HTTP (localhost)   ┌──────────────────────┐   subprocess   ┌──────────────┐
│ Flutter desktop  │ ───────────────────▶ │ descpy-api (FastAPI) │ ─────────────▶ │ scrcpy / adb │
│ UI (POC)         │                      │ sidecar              │                └──────────────┘
└──────────────────┘                      └──────────────────────┘
        ▲                                            ▲
        │ starts and supervises the sidecar          │ scripts, AI agents
```

- **descpy-api** is the only component that starts scrcpy and adb. It keeps a single list of devices and sessions that every client sees.
- **The Flutter app** provides the UI. A released app also starts and supervises the sidecar; during development you start it by hand. It never starts scrcpy or adb sessions itself.
- Mirroring is shown in scrcpy's own native window, not inside the app.
- Binaries are found through a bundled `tools.json` manifest, or on `PATH` during development.

The reasoning behind these choices is in [ADR-0001](docs/adr/0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md).

## Quick start

Requirements:

- [uv](https://docs.astral.sh/uv/) (it installs Python 3.13 if needed)
- `scrcpy` and `adb` on your `PATH` (scrcpy's Windows and Linux downloads contain both), or a `tools.json` manifest (see the [descpy-api README](descpy-api/README.md))

```sh
cd descpy-api
uv sync
uv run fastapi dev src/descpy_api/main.py
```

In another terminal:

```sh
curl http://127.0.0.1:8000/scrcpy/version
# {"version":"5.0","path":"C:\\...\\scrcpy.exe"}
```

No Android device is needed for this check. Interactive API docs are served at http://127.0.0.1:8000/docs.

To try the desktop app, install [Flutter](https://docs.flutter.dev/get-started/install), connect one Android device with USB debugging on, keep the API running, and then:

```sh
cd descpy-app
flutter run -d windows
```

### Docker

The image includes a static scrcpy 5.0 Linux build:

```sh
cd descpy-api
docker compose up --build -d
curl http://127.0.0.1:8000/scrcpy/version
```

Inside the container only the version check works: mirroring needs a display and adb access to a device.

## Windows releases

Download `descpy-windows-x64-v<version>.zip` and `SHA256SUMS.txt` from the
[GitHub Releases page](https://github.com/tonylibs/descpy/releases). Compare the
zip's SHA-256 digest with the matching line in `SHA256SUMS.txt`:

```powershell
Get-FileHash .\descpy-windows-x64-v0.1.0.zip -Algorithm SHA256
```

Extract the entire zip, keeping its DLLs, `data/`, `sidecar/`, and `tools/`
folders beside `descpy_app.exe`, and run `descpy_app.exe` inside the extracted
folder. No Python, `uv`, or separate `scrcpy`/`adb` installation is required.
Connect an Android device with USB debugging enabled to mirror it.

The app starts its sidecar, `sidecar\descpy-api.exe`, by itself and starts it
again if it stops. Closing the app also ends the sidecar and all mirror windows.
Only one app runs at a time: opening it again shows the window that is already
open.

To look into a problem, open `%LOCALAPPDATA%\descpy\logs\sidecar.log`, or
`sidecar.previous.log` for the time before the app was last opened. Before you
share a log, note that it can contain the serial numbers of your devices.

The app's sidecar uses a different port each time. For scripts, start a second one
on a port of your choice (`8000` by default). It uses the bundled
`tools\tools.json` too:

```powershell
.\sidecar\descpy-api.exe --port 8000
```

### Cutting a release

1. Merge the intended changes into `main`.
2. Open **Actions → Release → Run workflow** and select `main`.
3. Choose a `bump` (`patch` by default, or `minor` / `major`), or enter an explicit
   `version` such as `0.2.0` or `0.2.0-rc.1` without a leading `v`. An explicit
   version overrides the bump. Versions cannot contain build metadata or leading
   numeric zeros. Invalid versions and existing tags fail before CI or building.
4. Set `draft=true` for a review run, especially the first release. Set
   `prerelease=true` if needed; a version with a prerelease suffix sets it
   automatically. Run the workflow.
5. Review the generated release notes, zip contents (`descpy_app.exe`, DLLs,
   `data/`, `sidecar/`, `tools/`, `LICENSE`, `THIRD_PARTY_NOTICES/`), and
   checksum. For a draft, publish it from GitHub Releases after review, or
   delete it before dispatching the same version again.

The workflow bumps the highest numeric stable `vX.Y.Z` tag, ignoring prerelease
and other tags, and starts at `0.1.0` when no stable version exists. It reuses all
CI checks before building the Windows release, then creates the `v<version>`
GitHub Release with the zip, checksum and generated notes. The build and release
target the commit captured at dispatch even if `main` advances. Release runs are
serialized, and only the publish job has permission to write releases. Drafts
and prereleases are not marked as latest; a normal published release is.
Version metadata is supplied at build time; the workflow does not commit
version changes to `main`.

## API

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Reports whether descpy is ready to mirror: `healthy`, plus a user-friendly `reason` and `hint` when it isn't. Always `200`; the technical cause is in the sidecar's log. |
| `GET` | `/devices` | Lists the attached Android devices with `name`, `serial`, `state` (`ready`, `unauthorized` or `offline`), and `android_version` and `api_level`, which are `null` when unknown. Responds `503` if adb can't be found or started, `502` if it fails or times out, and `403` to requests from web pages. |
| `GET` | `/devices/events` | Sends the device list as a server-sent event at once and after every change, with a `: ping` comment every 15 s while nothing changes. Errors before the first event are as for `/devices`; a later failure ends the stream, and the client reconnects. |
| `GET` | `/devices/{serial}/displays` | Lists the active displays of a device (`id` and optional `size`, main screen first). Responds `503` if scrcpy or adb can't be found or started, `502` if listing fails or times out, and `403` to requests from web pages. |
| `GET` | `/devices/{serial}/apps` | Lists the apps of a device that can be opened, by name, with `name`, `package`, `kind` (`user` or `system`) and `asleep`. Takes a few seconds, 30 at most. Responds `503` if scrcpy or adb can't be found or started, `502` if listing fails or times out, and `403` to requests from web pages. |
| `GET` | `/scrcpy/version` | Returns the scrcpy `version` and the absolute `path` of the binary that was run. Responds `503` if scrcpy can't be found or started, and `502` if it fails, times out (5 s) or prints unrecognized output. |
| `GET` | `/mirror/settings` | Returns the last-used typed Mirror settings (`display_id`, `quality`, `audio`, `phone_screen`, `window_mode`), or defaults on first use. Responds `503` if app data can't be read, and `403` to requests from web pages. |
| `POST` | `/mirror/run` | Runs Mirror on the device with the given `serial` and remembers the resolved settings. Responds `202` without waiting for scrcpy, `422` for invalid fields, `503` if scrcpy or adb can't be found or started, and `403` to requests from web pages. |
| `GET` | `/dex/settings` | Returns the last-used typed Dex settings (`resolution`, `on_close`, `audio`, `window_mode`), or defaults on first use. Responds `503` if app data can't be read, and `403` to requests from web pages. |
| `POST` | `/dex/run` | Runs Dex on the device with the given `serial` and remembers the resolved settings. Responds `202` without waiting for scrcpy, `422` for invalid fields, `503` if scrcpy or adb can't be found or started, and `403` to requests from web pages. |
| `GET` | `/camera/settings` | Returns the last-used typed Camera settings (`facing`, `quality`, `rotation`, `microphone`), or defaults on first use. Responds `503` if app data can't be read, and `403` to requests from web pages. |
| `POST` | `/camera/run` | Opens a camera of the device with the given `serial` and remembers the resolved settings. Responds `202` once scrcpy has run for 10 s without failing, `409` if the device has an Android version older than 12, `422` for invalid fields, `502` if the device doesn't answer or the camera can't be opened, `503` if scrcpy or adb can't be found or started, and `403` to requests from web pages. |
| `POST` | `/devices/{serial}/apps/icons` | Reads available icons for 1–12 packages from the latest app list of this device. Send `{"packages":["com.example.app"]}` with `X-Descpy-App-Icons: 1`. Returns `{"icons":{}}` when none are available; values are base64 64×64 PNGs. Local only, no caching by browsers. |
| `POST` | `/apps/run` | Opens the app with the given `package` on the device with the given `serial`, in a window of its own, with the template `template_id` or else Default. Responds `202` without waiting for scrcpy, `404` if the device doesn't have the app or there is no such template, `422` for invalid fields, `502` if the device's apps had to be listed first and that failed, `503` if scrcpy or adb can't be found or started, and `403` to requests from web pages. |
| `GET` | `/templates` | Lists the templates for opening apps, the built-in Default first, and the `selected_id` of the picked one. Responds `503` if app data can't be read. This and the other `/templates` endpoints respond `403` to requests from web pages. |
| `POST` | `/templates` | Creates a template from a `name` and any of `starting_size`, `on_close`, `on_open`, `keyboard`, `audio` and `quality`; the others are as in Default. Responds `201` with it, `409` if the name is taken, and `422` for invalid fields. |
| `PUT` | `/templates/{id}` | Replaces the name and all settings of a template. Responds `200` with it, `404` if there is no such template, `409` if the name is taken, and `422` for missing or invalid fields, or for Default. |
| `DELETE` | `/templates/{id}` | Deletes a template, and picks Default if it was the picked one. Responds `204`, `404` if there is no such template, and `422` for Default. |
| `PUT` | `/templates/selected` | Remembers the template with the given `id` as the picked one. Responds `204`, or `404` if there is no such template. |
| `POST` | `/audio/start` | Plays the sound of the device with the given `serial` on this PC, without a window. Responds `202` before the sound plays, `409` if the device has an Android version older than 11, `422` for invalid fields, `502` if the device doesn't answer, `503` if scrcpy or adb can't be found or started, and `403` to requests from web pages. |
| `POST` | `/audio/stop` | Ends that sound, unless an open window plays it too. Responds `204`, also if it is off, `422` for invalid fields, and `403` to requests from web pages. |
| `POST` | `/audio/button` | Presses the media `button` (`previous`, `play_pause` or `next`) once on the device with the given `serial`. Responds `204`, `409` if the sound isn't on, `422` for invalid fields, `502` if the device doesn't answer, `503` if adb can't be found or started, and `403` to requests from web pages. |
| `GET` | `/devices/{serial}/audio/events` | Sends the sound of a device as a server-sent event at once and after every change: `state` (`off`, `connecting`, `playing` or `ended`), `reason`, `window_plays` and `now_playing`. Responds `403` to requests from web pages. |

Configuration, the manifest format and error behavior are described in the [descpy-api README](descpy-api/README.md).

### Android launcher icons (optional)

The desktop Apps grid can show icons from the currently active Android user.
Build and manually install the [optional Android icon helper](descpy-icon-provider/README.md)
on a device you control, then choose **Refresh apps** in DESCpy. If you switch
Android users on the same device, refresh again; profiles are not merged.
Without the helper or if it cannot read a specific icon, the existing letter or
sleeping indicator remains. App lists and launches do not depend on the helper.
The desktop client never installs the helper or downloads installed APKs.

## Development

From `descpy-api/`:

```sh
uv run pytest                                            # unit tests (no device or scrcpy needed)
uv run pytest -m integration                             # runs the real scrcpy on PATH
uv run pytest --cov=descpy_api --cov-report=term-missing
uv run ruff check src tests
uv run ruff format src tests
```

The project is developed spec-first:

- [`openspec/specs/`](openspec/specs/) holds the current behavior specs. Changes are proposed and tracked in [`openspec/changes/`](openspec/changes/) and archived once done.
- [`docs/adr/`](docs/adr/README.md) records architecture decisions.

## Repository layout

```
descpy-app/   Flutter desktop app
descpy-api/   Python FastAPI sidecar that runs scrcpy and adb
docs/adr/     Architecture decision records
openspec/     Behavior specs and change proposals
AGENTS.md     Guidance for AI coding agents
```

## License

descpy is released under the [MIT License](LICENSE).

scrcpy is a separate project licensed under Apache-2.0. Builds that bundle
scrcpy, such as the portable Windows releases (see `THIRD_PARTY_NOTICES/`) and
the Docker image, also ship its binaries under their own licenses.
