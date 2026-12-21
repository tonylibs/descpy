## Why

Cutting a release of descpy currently has no automated path: verifying `main`, picking the next version tag, building the Windows desktop app, freezing the Python sidecar, bundling pinned `scrcpy`/`adb` binaries, and publishing a GitHub Release would all be manual, error-prone steps. A manual-trigger GitHub Actions release workflow combined with a PyInstaller-bundled sidecar and pinned Windows tools lets a maintainer click **Run workflow** on `main` to publish a verified, portable Windows release that requires no Python, `uv`, or separate `scrcpy` install.

## What Changes

- Add a manually triggered (`workflow_dispatch`) GitHub Actions release workflow that runs only against `main`.
- Compute the next release version from the latest `v*` git tag using a selectable semver bump (`patch`, `minor`, `major`, starting at `v0.1.0` when no `v*` tag exists yet), or accept an optional explicit version override (including prereleases such as `0.2.0-rc.1`), failing fast if the version is invalid or the tag already exists.
- Gate every release on the repository's full sidecar and Flutter CI checks by reusing `.github/workflows/ci.yml` via `workflow_call` so PR checks and release checks cannot drift.
- Freeze `descpy-api` for Windows into a standalone **PyInstaller `--onedir`** bundle (`sidecar/descpy-api.exe` + `_internal/`, including Alembic migrations), driven by a dedicated Python entrypoint that serves FastAPI via uvicorn without requiring Python or `uv` on the target machine and automatically uses the bundled `../tools/tools.json` when running frozen without `DESCPY_TOOLS_MANIFEST` set.
- Pin and checksum-verify the official Windows `scrcpy` release (matching `SCRCPY_CLI_VERSION` in `descpy-api`) so the release build bundles `tools/scrcpy/` (`scrcpy.exe`, `adb.exe`, `scrcpy-server`, runtime DLLs), generates `tools/tools.json`, and ships required third-party notices alongside `LICENSE`.
- Build `descpy-app` in release mode (`flutter build windows --release`) with the resolved version injected at build time (`--build-name` and `--build-number`), smoke-test the frozen `descpy-api.exe` against the bundled `tools.json` and a temporary data directory, and package everything into `descpy-windows-x64-v<version>.zip` plus `SHA256SUMS.txt`.
- Create the `v<version>` git tag on the exact verified commit and publish the GitHub Release directly from CI with GitHub auto-generated release notes, the portable `.zip`, and `SHA256SUMS.txt` (with optional `draft` and `prerelease` dispatch flags, both defaulting to `false`), without pushing version-bump commits back to `main`.
- Document the manual release process, frozen sidecar packaging, and current portable-bundle usage in `README.md`, `descpy-api/README.md`, and `AGENTS.md`.

Out of scope: Flutter-managed sidecar startup and supervision (spawning `sidecar/descpy-api.exe` on an ephemeral port, per-launch auth token handshake, Windows Job Object, stdin EOF watchdog, single-instance lock), Windows installers (MSIX/Inno Setup), code signing, macOS/Linux desktop builds, and Docker/GHCR publishing. Until Flutter sidecar supervision lands in its own change, a user extracts the portable zip and runs `sidecar\descpy-api.exe` and `descpy_app.exe` with no Python, `uv`, or separate `scrcpy`/`adb` installation required.

## Capabilities

### New Capabilities

- `manual-release`: Manual GitHub Actions release pipeline from `main` covering ref enforcement, semver tag resolution and collision checks, CI verification gating, portable Windows archive assembly with checksums, and tag-only GitHub Release publication.
- `sidecar-bundle`: Freezing `descpy-api` into a Windows PyInstaller `--onedir` executable with Alembic migrations, bundling the checksum-verified Windows `scrcpy`/`adb` release with `tools.json` and license notices, and smoke-testing the frozen bundle.

### Modified Capabilities

<!-- None: existing capabilities (`app-health`, `bundled-tools`, `devices`, `scrcpy-settings`) keep their behavior; development runs without a manifest still fall back to PATH. -->

## Impact

- **Workflows**: adds `.github/workflows/release.yml` and enables `workflow_call` on `.github/workflows/ci.yml` so the release pipeline reuses the exact same sidecar and Flutter checks without duplication.
- **Sidecar (`descpy-api`)**: adds a packaging dependency group (`pyinstaller`), a top-level server entrypoint (`src/descpy_api/entrypoint.py`), a PyInstaller spec/build configuration, a Windows scrcpy pin file checked by a unit test against `SCRCPY_CLI_VERSION`, and frozen-bundle smoke test coverage. Layer boundaries in `test_architecture.py` remain intact.
- **Scripts & tests**: adds `.github/scripts/resolve_release_version.py` (with `unittest` tests) and a Windows bundle assembly/verification helper.
- **App (`descpy-app`)**: no Dart/Flutter runtime code changes in this change; Windows executable version metadata is injected at build time via `--build-name` / `--build-number`.
- **GitHub permissions**: uses `GITHUB_TOKEN` with `contents: write` scoped strictly to the `publish` job (verification and build jobs stay `contents: read`).
- **Docs & ADRs**: introduces a durable architectural decision choosing **PyInstaller `--onedir`** as the sidecar packager (resolving ADR-0001's packager open question), plus updates to `README.md`, `descpy-api/README.md`, and `AGENTS.md`.
