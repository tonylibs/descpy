# ADR-0008: Freeze the Python sidecar with PyInstaller in onedir mode

**Date**: 2026-12-21
**Status**: accepted
**Deciders**: Project owner

## Context

[ADR-0001](0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md) requires shipping three things together on Windows: the Flutter desktop app, a frozen Python sidecar (`descpy-api`), and the pinned `scrcpy`/`adb` binaries. ADR-0001 left the choice of Python packager (**PyInstaller vs Nuitka**) as an open question and noted that `onedir` should be preferred over `onefile` to reduce antivirus and SmartScreen false positives.

Now that descpy is adding a manual GitHub Actions release workflow that builds a portable Windows `.zip`, we need a repeatable, CI-friendly way to freeze `descpy-api` (FastAPI, uvicorn, Pydantic, SQLAlchemy, and Alembic migrations) into a standalone `sidecar/descpy-api.exe` that requires no Python or `uv` installation on the user's machine.

## Decision

Freeze `descpy-api` for release builds using **PyInstaller in `--onedir` mode**, driven by a checked-in spec file (`descpy-api/packaging/descpy-api.spec`) and a dedicated top-level server entrypoint (`descpy_api/entrypoint.py`), with `pyinstaller` pinned in an optional `packaging` dependency group in `descpy-api/pyproject.toml`. Bundle `src/descpy_api/infrastructure/migrations/` as data files inside the `onedir` output, keep the executable as a console-subsystem binary (suppressed via `CREATE_NO_WINDOW` when Flutter spawns it later), and smoke-test the frozen `descpy-api.exe` against the staged `tools.json` and an isolated data directory during release builds.

## Alternatives Considered

### Alternative 1: Nuitka (`--standalone`)
- **Pros**: Compiles Python modules to C, often producing smaller output and faster cold startup, and can trigger fewer antivirus false positives than PyInstaller.
- **Cons**: Substantially slower Windows CI build times, requires configuring a C compiler toolchain (MSVC/MinGW) and extra plugin/module tuning for FastAPI, Pydantic, SQLAlchemy, and Alembic, and adds maintenance friction when upgrading Python or dependencies.
- **Why not**: Build simplicity, speed on `windows-latest` runners, and well-known recipes for FastAPI/Alembic matter more than cold-start micro-optimizations right now. The portable bundle layout (`sidecar/descpy-api.exe`) stays identical if we switch to Nuitka later.

### Alternative 2: PyInstaller `--onefile`
- **Pros**: Produces a single `.exe` file for the sidecar instead of `descpy-api.exe` plus `_internal/`.
- **Cons**: Extracts the entire Python runtime and packages into `%TEMP%` on every launch (slower startup, leftover temp directories on crash), frequently triggers Windows Defender/SmartScreen flags, and does not produce a single-file app overall because Flutter (`flutter_windows.dll`, `data/`) and `scrcpy`/`adb` still require a directory layout.
- **Why not**: Already discouraged by ADR-0001; all downside with no single-file benefit in a portable directory bundle.

### Alternative 3: Ship a standalone embeddable Python runtime + wheels (no freezer)
- **Pros**: No bootloader executable to trigger antivirus heuristics; uses official signed `python.exe`.
- **Cons**: Requires custom build scripting to assemble CPython embeddable + `.pth` paths + prebuilt wheels + launcher shim, and loses the single `descpy-api.exe` process name in Task Manager and tooling.
- **Why not**: More custom packaging code to maintain than a standard PyInstaller spec.

## Consequences

### Positive
- Fast, deterministic Windows builds in GitHub Actions using `uv sync --frozen --group packaging` and a checked-in `.spec` file.
- Users get a portable Windows bundle requiring no Python, `uv`, or separate `scrcpy`/`adb` installation.
- Keeps the sidecar cleanly separated in `sidecar/` with a stable `sidecar/descpy-api.exe` entrypoint for both manual/script use today and Flutter process supervision later.

### Negative
- Larger portable archive (~80–120 MB uncompressed/compressed bundle including Flutter, Python 3.13 runtime, dependencies, and scrcpy/adb).
- Dynamic imports (uvicorn loops/protocols, SQLAlchemy dialects) and package data (`infrastructure/migrations/`) must be declared in `descpy-api.spec`.

### Risks
- **Missing hidden imports or migration files after dependency upgrades**: Mitigation: run a mandatory frozen-executable smoke test in the Windows release job that starts `sidecar/descpy-api.exe`, asserts `GET /health` is `healthy: true` (exercising Alembic migrations and bundled tool checks), and asserts `GET /scrcpy/version` returns the pinned version.
- **Unsigned frozen binary flagged by SmartScreen or antivirus**: Mitigation: use `--onedir` (never `--onefile`), publish `SHA256SUMS.txt`, and plan Authenticode code signing for a future release change (per ADR-0001).
- **Subprocess behavior differences in frozen Windows binaries (ADR-0002)**: Mitigation: test `GET /health` and `GET /scrcpy/version` against the real frozen `descpy-api.exe` on `windows-latest` during release packaging.
