# descpy-api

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

By default, scrcpy is found on `PATH`. For a bundled binary, set
`DESCPY_TOOLS_MANIFEST` to a `tools.json` file, for example in PowerShell:

```powershell
$env:DESCPY_TOOLS_MANIFEST = 'C:/app/tools/tools.json'
uv run fastapi dev src/descpy_api/main.py
```

Example `tools.json`:

```json
{"scrcpy": {"path": "scrcpy/scrcpy.exe"}}
```

Relative binary paths are resolved against the manifest's directory; absolute
paths also work. A configured manifest is authoritative: invalid or missing
manifests and missing or unrunnable binaries return `503` with a `detail`
message. There is no PATH fallback when a manifest is configured. A non-zero
exit, a five-second timeout, or unrecognized version output returns `502`.
The timed-out process is killed. The placeholder `GET /` route has been removed.

## Open a mirror (temporary)

`POST /poc/mirror` starts scrcpy with fixed options and returns `202` without
waiting for it. `202` means that scrcpy was started, not that a device is being
mirrored. If scrcpy can't be found or started, it returns `503`. Requests
from web pages of another origin, or for a host other than `127.0.0.1` or
`localhost`, get `403`. A sessions API will replace this endpoint.

```sh
curl -X POST http://127.0.0.1:8000/poc/mirror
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

Unit tests use temporary fake executables. The integration test runs the real
scrcpy binary and is skipped when scrcpy is absent from `PATH`.

Lint and format:

```sh
uv run ruff check src tests
uv run ruff format src tests
```
