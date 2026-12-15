# Tasks

All paths below are relative to `descpy-api/`. Work test-first: write each test, see it fail, then implement.

## 1. Setup

- [x] 1.1 Add a `uv` dev dependency group with `pytest` and `pytest-cov`, declare `pydantic-settings` as a runtime dependency, and configure pytest in `pyproject.toml` (`testpaths = ["tests"]`, register an `integration` marker); verify `uv sync` succeeds and `uv run pytest` runs (collects 0 tests without error)
- [x] 1.2 Create the empty package skeleton from design D1 (`config.py`, `tools/__init__.py`, `tools/errors.py`, `routers/__init__.py`) and `tests/` with a `conftest.py`; verify `uv run python -c "import descpy_api.tools, descpy_api.routers"` succeeds

## 2. Configuration and tool resolution

- [x] 2.1 Implement `Settings` (`env_prefix="DESCPY_"`, `tools_manifest: Path | None = None`) and a `get_settings` dependency; verify with a unit test that `DESCPY_TOOLS_MANIFEST` set via `monkeypatch.setenv` is read, and that it defaults to `None`
- [x] 2.2 Define `ToolUnavailableError` and `ToolExecutionError` in `tools/errors.py`; verified through the tests in 2.3–3.3
- [x] 2.3 Implement `resolve_tool("scrcpy", settings)` per design D3; verify unit tests pass for: valid manifest with absolute path, relative path resolved against the manifest's directory, manifest file missing, invalid JSON, missing `scrcpy.path`, named binary not found (no `PATH` fallback), no manifest and `which` found, no manifest and `which` returns `None`

## 3. scrcpy version runner

- [x] 3.1 Implement `parse_version(output)` per design D5; verify unit tests pass for real scrcpy 5.0 output (with the dependency list), leading blank lines, `scrcpy 3.3.4`, and unparseable text (raises `ToolExecutionError`)
- [x] 3.2 Add a test fixture that writes fake executables in `tmp_path` (`.cmd` on Windows, `#!/bin/sh` + chmod on POSIX) that print given output, exit with a given code, or sleep
- [x] 3.3 Implement `get_scrcpy_version(path, timeout)` per design D4 (asyncio subprocess, `CREATE_NO_WINDOW` on Windows, kill on timeout; replaced by the worker-thread fallback in 5.2, see ADR-0002); verify `@pytest.mark.anyio` tests pass for: successful run returns version and path, non-zero exit → `ToolExecutionError` with the exit status, timeout (short timeout against the sleeping fake) → `ToolExecutionError` and the process has exited, path that cannot be started → `ToolUnavailableError`

## 4. HTTP endpoint

- [x] 4.1 Add `routers/scrcpy.py` with `GET /scrcpy/version` (`ScrcpyVersionResponse` model, 503/502 mapping and documented `responses=` per design D6), include it in `main.py`, and remove the `GET /` route; verify `TestClient` tests with `dependency_overrides[get_settings]` pass for 200, 502 (failing fake), 503 (missing binary, invalid manifest), and `GET /` → 404
- [x] 4.2 Verify `/openapi.json` lists `/scrcpy/version` with the `200` response schema (`version`, `path`) and the `502`/`503` responses, via a test assertion
- [x] 4.3 Update `README.md`: replace the hello-world section with `GET /scrcpy/version` usage, the `DESCPY_TOOLS_MANIFEST` env var with an example `tools.json`, the `PATH` fallback, and the commands to run the tests; verify the documented commands run as written

## 5. Integration checks

- [x] 5.1 Add an `integration`-marked test that is skipped unless `scrcpy` is on the `PATH`, calls `GET /scrcpy/version` with no manifest, and asserts `200` with a non-empty version; verify it passes locally (scrcpy 5.0)
- [x] 5.2 Settle the ADR-0001 asyncio spike: run `uv run fastapi dev src/descpy_api/main.py`, then `curl http://127.0.0.1:8000/scrcpy/version`; verify `200` with `"version": "5.0"` and no console window flash. If it raises `NotImplementedError`, apply the design D4 fallback and re-run 3.3 and 5.1
  - Development-server spike reproduced `NotImplementedError`; applied the planned worker-thread fallback and reran the full suite (36 passed, 98% coverage). Restarted dev server returned HTTP 200 with version 5.0.
  - No-flash check (2026-12-16): a window-show watcher saw a flash in the control (console-less parent without `CREATE_NO_WINDOW`) and no window during three HTTP 200 calls to a console-less `fastapi run` server. Suite rerun: 39 passed, 100% coverage. See ADR-0002.
- [x] 5.3 Run `uv run pytest --cov=descpy_api --cov-report=term-missing`; verify all tests pass and coverage is ≥ 80%

## Workflow follow-up

- Record the result of the asyncio-under-uvicorn spike (5.2) in ADR-0001's risks section, or in a new ADR if the fallback was needed.
- Archive the change after review.
