## Context

descpy currently has one GitHub Actions workflow, `.github/workflows/ci.yml`, which runs on `pull_request` and `push` to `main`:

- `sidecar`: `ubuntu-latest` (with the scrcpy 5.0 release pinned in `descpy-api/Dockerfile`) and `windows-latest`, running `uv sync --frozen`, `ruff check`, `ruff format --check`, and `pytest`.
- `app`: `windows-latest` with Flutter `3.50.3`, running `flutter pub get`, `dart format --output=none --set-exit-if-changed`, `flutter analyze`, `flutter test`, and `flutter build windows --debug`.

The repository currently has no git tags, no release workflow, and mismatched static versions in `descpy-api/pyproject.toml` (`0.1.0`) and `descpy-app/pubspec.yaml` (`1.0.0+1`). `descpy-api` already supports an authoritative `tools.json` manifest via `DESCPY_TOOLS_MANIFEST` (with relative paths resolved against the manifest's directory), keeps its SQLite database in `%LOCALAPPDATA%\descpy` via `platformdirs` (`DESCPY_DATA_DIR`), and ships Alembic migrations inside `src/descpy_api/infrastructure/migrations/`.

### In-force ADRs reviewed

All seven ADRs in `docs/adr/` (`ADR-0001` through `ADR-0007`) are `accepted` and none have been superseded:

- **ADR-0001** (scrcpy CLI launcher behind Python sidecar with Flutter desktop UI): specifies shipping three things (Flutter app, frozen Python sidecar, pinned scrcpy/adb + `tools.json` + notices), recommends PyInstaller `onedir` over `onefile` to reduce AV/SmartScreen friction, and leaves the packager choice (**PyInstaller vs Nuitka**) as an Open Question. This change resolves that Open Question via proposed **ADR-0008** (PyInstaller `--onedir`).
- **ADR-0002** (subprocess worker thread) and **ADR-0003** (Windows scrcpy exit hang): require frozen-build verification of subprocess execution (`ProcessRunner`) on Windows.
- **ADR-0006** (inward layer boundaries): `tests/test_architecture.py` enforces layer imports; the new server entrypoint sits at package root (`descpy_api/entrypoint.py`, outside `domain`/`application`/`infrastructure`) and never imports `alembic`/`sqlalchemy`/`sqlite3`.
- **ADR-0007** (SQLite storage + Alembic migrations): requires bundling `infrastructure/migrations/` as files inside the frozen sidecar and verifying migration execution on first use.
- **ADR-0004** and **ADR-0005**: unaffected.

None of the in-force ADRs need to be superseded.

## Goals / Non-Goals

**Goals:**

- Let a maintainer cut a release with one manual click (**Actions → Release → Run workflow** on `main`) without preparing version commits locally.
- Enforce `main`-only execution, strict SemVer validation, tag collision detection, and full CI verification before building or publishing.
- Pin every job (`prepare`, `verify`, `build-windows`, `publish`) to the exact `main` commit SHA captured at dispatch time.
- Freeze `descpy-api` into a Windows PyInstaller `--onedir` bundle (`sidecar/descpy-api.exe` + `_internal/`) with bundled Alembic migrations and automatic frozen discovery of `../tools/tools.json`.
- Bundle the checksum-verified pinned Windows `scrcpy`/`adb` release (kept in sync with `SCRCPY_CLI_VERSION`), `tools/tools.json`, and `THIRD_PARTY_NOTICES/` alongside the Flutter Windows release app in `descpy-windows-x64-v<version>.zip` + `SHA256SUMS.txt`.
- Smoke-test the staged `sidecar/descpy-api.exe` on Windows before zipping so broken hidden imports, missing migrations, or bad tool paths abort the release.
- Create the git tag and GitHub Release directly from CI without pushing bot commits to `main`.

**Non-Goals:**

- Flutter-managed sidecar startup and supervision (spawning `sidecar/descpy-api.exe` on an ephemeral port, per-launch auth token handshake, Windows Job Object, stdin EOF watchdog, single-instance lock) — tracked as a dedicated follow-up change.
- Windows installers (MSIX, Inno Setup) or Authenticode code signing.
- macOS/Linux desktop bundles or GHCR Docker publishing.
- Mutating or committing `descpy-app/pubspec.yaml` or `descpy-api/pyproject.toml` during a release.

## Decisions

### 1. Four-job release pipeline reusing `.github/workflows/ci.yml` via `workflow_call`

`.github/workflows/release.yml` defines a `workflow_dispatch` workflow with four sequential stages:

1. **`prepare`** (`ubuntu-latest`, `permissions: { contents: read }`):
   - Rejects any ref other than `refs/heads/main`.
   - Checks out the repo (`fetch-depth: 0`, `fetch-tags: true`, `persist-credentials: false`).
   - Runs unit tests for `.github/scripts/resolve_release_version.py`, resolves `version`, `tag`, `build_name`, `is_prerelease`, and `target_sha` (`github.sha`), and fails fast on invalid input or an existing tag.
2. **`verify`** (`needs: prepare`, `uses: ./.github/workflows/ci.yml`):
   - Adds `workflow_call:` to `.github/workflows/ci.yml` so the release pipeline invokes the exact same `sidecar` and `app` checks as PR/push CI against the dispatch commit SHA.
   - `ci.yml`'s concurrency group (`ci-${{ github.workflow }}-${{ github.ref }}`) evaluates to `ci-Release-refs/heads/main` with `cancel-in-progress: false` when called from `release.yml`, avoiding collision with `ci-CI-refs/heads/main`.
3. **`build-windows`** (`needs: [prepare, verify]`, `runs-on: windows-latest`, `permissions: { contents: read }`):
   - Checks out `needs.prepare.outputs.target_sha` (`persist-credentials: false`).
   - Sets up `uv` and Flutter `3.50.3` using the same SHA-pinned actions as `ci.yml`.
   - Builds the Flutter Windows release app (`flutter build windows --release --build-name <build_name> --build-number <github.run_number>`).
   - Builds the frozen sidecar with PyInstaller `--onedir` (`uv sync --frozen --group packaging` + `uv run --group packaging pyinstaller ...`).
   - Downloads and SHA-256-verifies the pinned Windows `scrcpy` release from `descpy-api/packaging/scrcpy-win64.json`, stages everything into `descpy-windows-x64-v<version>/`, runs the frozen bundle smoke test, zips the staged folder into `descpy-windows-x64-v<version>.zip`, writes `SHA256SUMS.txt`, and uploads both via SHA-pinned `actions/upload-artifact`.
4. **`publish`** (`needs: [prepare, build-windows]`, `runs-on: ubuntu-latest`, `permissions: { contents: write }`):
   - Downloads the build artifact via SHA-pinned `actions/download-artifact`, verifies `sha256sum --check SHA256SUMS.txt`, and runs `gh release create` atomically.

*Alternatives considered:*
- Duplicate CI test steps inside `release.yml`. Rejected: causes drift whenever CI checks, Flutter version, or scrcpy pin change.
- Trigger releases on local tag push. Rejected: maintainer wants a manual click on GitHub Actions against `main`.

### 2. Freeze `descpy-api` with PyInstaller `--onedir` (proposed ADR-0008)

- **Packager**: PyInstaller in `--onedir` mode (`descpy-api/packaging/descpy-api.spec`), declared in a dedicated `[dependency-groups] packaging` group in `descpy-api/pyproject.toml` so normal dev/test (`uv sync`) and Docker builds do not install PyInstaller.
- **Entrypoint (`descpy-api/src/descpy_api/entrypoint.py`)**:
  - Top-level module (`layer == ""`, honoring ADR-0006 and `tests/test_architecture.py`).
  - Parses `--host` (default `127.0.0.1`) and `--port` (default `8000`).
  - When `getattr(sys, "frozen", False)` is true and `DESCPY_TOOLS_MANIFEST` is unset or empty, checks `(Path(sys.executable).resolve().parent.parent / "tools" / "tools.json")`; if present, sets `os.environ["DESCPY_TOOLS_MANIFEST"]` to that path before starting uvicorn. Non-frozen runs never auto-discover `../tools/tools.json`, preserving `bundled-tools/spec.md` (`PATH` fallback in dev).
  - Imports `descpy_api.main.app` directly and runs `uvicorn.run(app, host=..., port=..., reload=False)` so PyInstaller traces all FastAPI routers and dependencies statically.
- **Console subsystem (`console=True`)**: keeps `descpy-api.exe` usable from terminals, scripts, and AI agents (and later allows stdout handshake + clean stdin EOF); when Flutter spawns it in the future supervision change, Flutter suppresses the console window via `CREATE_NO_WINDOW`.
- **Alembic migrations**: `descpy-api.spec` bundles `src/descpy_api/infrastructure/migrations` into `descpy_api/infrastructure/migrations` under PyInstaller's `_internal/` directory so `MIGRATIONS = Path(__file__).parents[1] / "migrations"` in `migrator.py` finds `env.py`, `script.py.mako`, and `versions/*.py` unchanged. Required dynamic imports (`uvicorn.*`, `sqlalchemy.dialects.sqlite`, `alembic`) are listed explicitly in the spec and verified by the frozen smoke test.

*Alternatives considered:*
- PyInstaller `--onefile`: rejected (already discouraged by ADR-0001) due to slow `%TEMP%` self-extraction on every start, leftover temp files on crash, and high AV/SmartScreen false-positive rates.
- Nuitka `--standalone`: rejected for now because Windows CI compile times are much longer and require MSVC toolchain/plugin tuning with higher maintenance overhead for a FastAPI/SQLAlchemy/Alembic stack. Can be revisited later without changing the portable bundle layout.

### 3. Pinned Windows `scrcpy`/`adb` manifest and portable bundle layout

A single checked-in JSON file, `descpy-api/packaging/scrcpy-win64.json`, records the Windows `scrcpy` release pin:
```json
{
  "version": "5.0",
  "url": "https://github.com/Genymobile/scrcpy/releases/download/v5.0/scrcpy-win64-v5.0.zip",
  "sha256": "<verified-upstream-sha256>"
}
```
A unit test in `descpy-api/tests/` asserts `scrcpy-win64.json`'s `version == SCRCPY_CLI_VERSION`, mirroring the existing Dockerfile version-sync test so scrcpy upgrades update both Linux and Windows pins together.

Staged portable archive layout (`descpy-windows-x64-v<version>.zip`):
```text
descpy-windows-x64-v<version>/
├── descpy_app.exe
├── flutter_windows.dll
├── data/
├── sidecar/
│   ├── descpy-api.exe
│   └── _internal/
├── tools/
│   ├── tools.json               # {"scrcpy": {"path": "scrcpy/scrcpy.exe"}, "adb": {"path": "scrcpy/adb.exe"}}
│   └── scrcpy/                  # scrcpy.exe, adb.exe, scrcpy-server, DLLs
├── LICENSE
└── THIRD_PARTY_NOTICES/         # scrcpy Apache-2.0 license/notice & bundled binary notices
```

When Flutter sidecar supervision lands in a follow-up change, `descpy_app.exe` will spawn `sidecar/descpy-api.exe` directly from this exact layout with no changes to the release packaging structure.

### 4. Frozen bundle smoke test before archiving

Before running `Compress-Archive`, `build-windows` executes a Python smoke-test script against the staged `descpy-windows-x64-v<version>/` folder:
1. Picks an unused localhost port and an isolated temporary `DESCPY_DATA_DIR` outside the staged directory.
2. Starts `sidecar/descpy-api.exe --host 127.0.0.1 --port <port>` with `DESCPY_TOOLS_MANIFEST` **unset** (proving automatic frozen discovery of `../tools/tools.json`).
3. Polls `GET /health` until `200`, asserting `healthy` is `true` (proving bundled scrcpy, bundled adb, and bundled Alembic SQLite migrations all work in the frozen executable).
4. Calls `GET /scrcpy/version`, asserting `200`, `version` equals the pinned `SCRCPY_CLI_VERSION`, and `path` resolves to the staged `tools/scrcpy/scrcpy.exe`.
5. Verifies `descpy.db` was created in the temporary `DESCPY_DATA_DIR` and no stray files were written inside the staged folder.
6. Terminates `descpy-api.exe` cleanly and waits for exit so no file handles remain open when zipping.

### 5. Tag-only SemVer resolution, atomic release publication, and security

- `.github/scripts/resolve_release_version.py` (stdlib Python 3, unit-tested in `.github/scripts/test_resolve_release_version.py`) resolves `patch`/`minor`/`major` from the highest numeric stable `vX.Y.Z` tag (defaulting to `0.1.0` when none exist), validates explicit SemVer overrides (no leading `v`, optional `-prerelease`, no `+build`), rejects duplicate tags, outputs numeric `build_name` (`MAJOR.MINOR.PATCH`) for `Runner.rc`, and sets `is_prerelease=true` if requested or if `-` is present.
- `publish` uses `gh release create "$TAG" --target "$TARGET_SHA" --title "$TAG" --generate-notes` (with `--notes` prepending brief portable usage instructions, `--draft` / `--prerelease` / `--latest` flags per inputs) so tagging and release creation are atomic and `draft=true` never leaves an orphan tag.
- Concurrency on `release.yml`: `group: release-main`, `cancel-in-progress: false`.
- Permissions: top-level `contents: read`; `contents: write` only on `publish`.
- Supply chain: every GitHub Action is SHA-pinned with a version comment; all `workflow_dispatch` inputs pass via `env:` instead of inline shell interpolation.

## Risks / Trade-offs

- **[Flutter does not auto-start `sidecar/descpy-api.exe` yet]** → Users start `sidecar\descpy-api.exe` and `descpy_app.exe` from the extracted folder; prepend clear 2-step run instructions to the generated GitHub Release notes and `README.md` until the Flutter supervision change lands.
- **[Unsigned Windows binaries (`descpy_app.exe` and `descpy-api.exe`) trigger SmartScreen / AV warnings]** → Mitigated partially by using PyInstaller `--onedir` (not `--onefile`) and shipping `SHA256SUMS.txt`; Authenticode signing is deferred (per ADR-0001).
- **[PyInstaller hidden imports or Alembic data files can break silently on dependency upgrades]** → Mitigated by the mandatory Windows frozen smoke test running `/health` (which runs Alembic migrations and tool checks) and `/scrcpy/version` before zipping.
- **[Larger Windows zip size (~80–120 MB with Flutter + frozen Python + scrcpy/adb)]** → Accepted trade-off for a zero-dependency portable Windows bundle; well within GitHub Releases' 2 GB per-asset limit.
- **[Flutter version pin (`3.50.3`) appears in both `ci.yml` and `release.yml`]** → Document the sync requirement in `AGENTS.md` and comments in both workflows.
- **[Third-party binary redistribution obligations (scrcpy Apache-2.0, FFmpeg, SDL, adb)]** → Stage upstream notices under `THIRD_PARTY_NOTICES/` in the portable bundle; review notice completeness during implementation before first public release.

## Migration Plan

No existing tags or releases exist.

1. Merge this change to `main`.
2. Run a first verification dispatch via **Actions → Release → Run workflow** on `main` with `draft=true` to verify end-to-end CI checks, PyInstaller build, scrcpy bundling, frozen smoke test, zip layout, checksums, and release notes without creating a public tag.
3. Download and manually test the draft portable zip on a clean Windows machine (with and without an Android device attached), then publish or delete the draft and run a standard dispatch for `v0.1.0`.

Rollback: revert the merge commit; delete any draft release in GitHub UI.

## Open Questions

- **ADR-0008 (proposed)**: Confirm [docs/adr/0008-freeze-sidecar-with-pyinstaller-onedir.md](../../../docs/adr/0008-freeze-sidecar-with-pyinstaller-onedir.md) before finalizing `adr.md` and `tasks.md`.
