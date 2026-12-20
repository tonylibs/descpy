# descpy

A desktop GUI for [scrcpy](https://github.com/Genymobile/scrcpy), the tool for mirroring and controlling Android devices.

descpy launches the real `scrcpy` command-line tool rather than reimplementing it, so new scrcpy features become available by exposing their flags. A local Python API runs scrcpy and adb, and the desktop UI is one client of that API. Scripts and AI agents can use the same API.

> **Status: early development.** The Flutter app (`descpy-app`) is a proof of concept with one screen: it shows whether descpy is ready to mirror, keeps the list of attached devices up to date by itself, and runs Mirror or Dex (your phone as a desktop) on one of them through the Python API (`descpy-api`). Session tracking is not built yet.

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
- **The Flutter app** provides the UI. It will also start and supervise the sidecar; for now you start the sidecar by hand. It never starts scrcpy or adb sessions itself.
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

## API

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Reports whether descpy is ready to mirror: `healthy`, plus a user-friendly `reason` and `hint` when it isn't. Always `200`; the technical cause is in the sidecar's log. |
| `GET` | `/devices` | Lists the attached Android devices with `name`, `serial` and `state` (`ready`, `unauthorized` or `offline`). Responds `503` if adb can't be found or started, `502` if it fails or times out, and `403` to requests from web pages. |
| `GET` | `/devices/events` | Sends the device list as a server-sent event at once and after every change, with a `: ping` comment every 15 s while nothing changes. Errors before the first event are as for `/devices`; a later failure ends the stream, and the client reconnects. |
| `GET` | `/devices/{serial}/displays` | Lists the active displays of a device (`id` and optional `size`, main screen first). Responds `503` if scrcpy or adb can't be found or started, `502` if listing fails or times out, and `403` to requests from web pages. |
| `GET` | `/scrcpy/version` | Returns the scrcpy `version` and the absolute `path` of the binary that was run. Responds `503` if scrcpy can't be found or started, and `502` if it fails, times out (5 s) or prints unrecognized output. |
| `GET` | `/mirror/settings` | Returns the last-used typed Mirror settings (`display_id`, `quality`, `audio`, `phone_screen`, `window_mode`), or defaults on first use. Responds `503` if app data can't be read, and `403` to requests from web pages. |
| `POST` | `/mirror/run` | Runs Mirror on the device with the given `serial` and remembers the resolved settings. Responds `202` without waiting for scrcpy, `422` for invalid fields, `503` if scrcpy or adb can't be found or started, and `403` to requests from web pages. |
| `GET` | `/dex/settings` | Returns the last-used typed Dex settings (`resolution`, `on_close`, `audio`, `window_mode`), or defaults on first use. Responds `503` if app data can't be read, and `403` to requests from web pages. |
| `POST` | `/dex/run` | Runs Dex on the device with the given `serial` and remembers the resolved settings. Responds `202` without waiting for scrcpy, `422` for invalid fields, `503` if scrcpy or adb can't be found or started, and `403` to requests from web pages. |

Configuration, the manifest format and error behavior are described in the [descpy-api README](descpy-api/README.md).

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

scrcpy is a separate project licensed under Apache-2.0. Builds that bundle scrcpy, such as the Docker image, also ship its binaries under their own licenses.
