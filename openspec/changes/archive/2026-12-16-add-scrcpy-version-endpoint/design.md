# Design

## Context

- `descpy-api` is a bare FastAPI app (`src/descpy_api/main.py`, one `GET /` route), Python 3.13, managed with `uv`. No tests or test dependencies yet; `httpx` is already installed through `fastapi[standard]`, so `TestClient` works.
- ADR-0001 sets the constraints: run the pinned scrcpy CLI as a subprocess, find binaries through one `tools.json` manifest shared with Flutter, avoid console window flashes (`CREATE_NO_WINDOW`), and spike asyncio subprocesses under uvicorn on Windows.
- No `tools.json` exists yet. The developer machine has scrcpy 5.0 on the `PATH`; its `--version` prints `scrcpy 5.0 <https://github.com/Genymobile/scrcpy>` first, followed by a dependency list.
- Requirements: see `specs/bundled-tools/spec.md`.

## Goals / Non-Goals

**Goals:**
- A tool-resolution module that adb and session endpoints can reuse unchanged.
- Find out early whether asyncio subprocesses work under uvicorn on Windows.
- Unit tests for every error path that need no real scrcpy installed.

**Non-Goals:**
- Defining the full `tools.json` schema (adb entry, pinned version checks, checksums). Only the `scrcpy.path` field is read now; unknown fields are ignored so the schema can grow.
- Caching the version result. The call is cheap and rare; caching can come later if Flutter polls it.
- Auth token / `Host` header middleware (scheduled before session endpoints, per ADR-0001).

## Decisions

### D1. Module layout
```
src/descpy_api/
  main.py                 # app factory: include routers, no route bodies
  config.py               # Settings (pydantic-settings): tools_manifest: Path | None
  tools/
    errors.py             # ToolError base; ToolUnavailableError, ToolExecutionError
    resolver.py           # resolve_tool("scrcpy", settings) -> Path
    scrcpy.py             # get_scrcpy_version(path, timeout) -> ScrcpyVersion; parse_version(text)
  routers/
    errors.py             # ToolErrorResponse; app-level handlers mapping tool errors to HTTP
    scrcpy.py             # GET /scrcpy/version
```
The domain code (`tools/`) does not import FastAPI, so a CLI or another router can reuse it. *Alternative:* everything in `main.py`. Rejected: adb and session code would grow straight into it.

### D2. Configuration through `DESCPY_TOOLS_MANIFEST`
Use a `pydantic-settings` `Settings` with `env_prefix="DESCPY_"`. Settings are injected with `Depends(get_settings)`, so tests can override them. `pydantic-settings` 2.15 is already installed through `fastapi[standard]`. It is still declared explicitly in `pyproject.toml`, because the code imports it directly. Flutter will later set this env var when it spawns the sidecar.
*Alternative:* a CLI flag. Rejected: `fastapi dev` does not pass app flags, and the env var matches the ADR's "pass from Flutter via env".

### D3. Resolution order: manifest, then `PATH` only when no manifest is set
- If a manifest is configured, it is authoritative: a missing file, bad JSON, a missing `scrcpy.path`, or a path that doesn't exist raises `ToolUnavailableError`. There is no silent `PATH` fallback, which would hide packaging bugs.
- If no manifest is configured, use `shutil.which("scrcpy")`; `None` raises `ToolUnavailableError`.
- Return `Path.resolve()`-d absolute paths. Relative manifest paths are joined to the manifest's parent directory.
Minimal manifest shape read now: `{"scrcpy": {"path": "scrcpy/scrcpy.exe"}}`.

### D4. Run with `asyncio.create_subprocess_exec`
Run `[path, "--version"]` with stdout piped, stderr merged into stdout, and stdin set to `DEVNULL`. Pass `creationflags=CREATE_NO_WINDOW` on Windows only. Wait with `asyncio.wait_for(proc.communicate(), timeout=5)`. On timeout, `proc.kill()` then `await proc.wait()`, then raise `ToolExecutionError`. Map `FileNotFoundError` / `PermissionError` / `OSError` at spawn to `ToolUnavailableError`, which covers a file that exists but cannot run. Decode output as UTF-8 with `errors="replace"`.
*Why asyncio:* later session endpoints need non-blocking process supervision, and ADR-0001 flagged this exact risk. The cheapest place to find out is here.
*Alternative:* `subprocess.run` in a threadpool (`def` endpoint). This is the fallback if asyncio subprocesses raise `NotImplementedError` under uvicorn on Windows. The fallback only changes `tools/scrcpy.py`; the router and tests stay the same.
*Outcome:* The spike (task 5.2) hit `NotImplementedError` under `fastapi dev` on Windows, so the fallback shipped. It differs slightly from the plan above: the endpoint stays `async`, and `get_scrcpy_version` runs `subprocess.run` through `asyncio.to_thread`. `subprocess.run(timeout=...)` kills and waits for the child before it raises. See [ADR-0002](../../../docs/adr/0002-scrcpy-version-subprocess-worker-thread.md).

### D5. Parsing
`parse_version(output)` matches the first non-empty line against `^scrcpy\s+(\S+)`. The version is kept as an opaque string (scrcpy versions like `5.0`, `3.3.4`, and possibly `-rc` suffixes). There is no semver parsing until something compares versions.

### D6. HTTP mapping through app-level exception handlers
- `ToolUnavailableError` → `503`
- `ToolExecutionError` → `502`
- The mapping lives in `routers/errors.py` and is registered once in `main.py` with `add_tool_error_handlers(app)`, so adb and session routers get the same mapping without their own try/except. Each route still lists its 502/503 responses (with the shared `ToolErrorResponse` model) in `responses=`.
- Response model is `ScrcpyVersionResponse(version: str, path: str)`, so OpenAPI documents the contract for the generated Dart client. The error responses are declared in `responses=` for the same reason.
- `detail` messages say what failed (not found, exit status N, timeout, unparseable) but leave out raw subprocess output. That keeps responses small and avoids echoing arbitrary text.

### D7. Testing strategy
- `parse_version`: pure unit tests (real 5.0 output, leading blank lines, garbage).
- Resolver: `tmp_path` manifests (valid, relative, missing file, bad JSON, missing key, path not found) plus a monkeypatched `shutil.which` for the `PATH` branch.
- Runner: fake executables generated in `tmp_path` (`.cmd` on Windows, `#!/bin/sh` + chmod on POSIX) that print fixed output, exit non-zero, or sleep past a short timeout. This tests the real subprocess path without mocks. Async tests use the AnyIO pytest plugin that ships with Starlette (`@pytest.mark.anyio`), so there is no extra dependency.
- Router: `TestClient` with `app.dependency_overrides[get_settings]` pointing at a fake manifest, asserting 200/502/503 bodies and that `GET /` is 404.
- Integration: one test marked `integration`, skipped unless `scrcpy` is on the `PATH`, that calls the real binary. Run it through `uvicorn` too, once by hand, to settle the D4 spike.
- Dev dependencies: `pytest`, `pytest-cov` (for the 80% coverage gate) in a `uv` dev group.

## Risks / Trade-offs

- [asyncio subprocess `NotImplementedError` under uvicorn on Windows] → The manual uvicorn check in the tasks catches it; switch to the D4 fallback without changing the API.
- [`.cmd` fakes behave differently from real `.exe` (cmd.exe wrapper, quoting)] → Fakes take no arguments that need quoting. The integration test covers a real `.exe`.
- [Killing a `.cmd` fake on timeout may leave its child process alive] → Keep the timeout fake to a single `ping`/`timeout`-style wait. Process-tree killing (Job Object) is ADR-0001's concern for sessions, not this one-shot call.
- [Version output format changes in a future scrcpy] → A parse failure returns a clear `502`. The ADR's `--help` diff on upgrade can be extended to cover `--version`.
- [Removing `GET /` breaks a consumer] → None known. The README is updated in the same change.

## Migration Plan

No data or deployment yet. To roll back, revert the change. Developers without a manifest keep working through the `PATH` fallback.
