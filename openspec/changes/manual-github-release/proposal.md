## Why

Cutting a release of descpy currently has no automated path: verifying `main`, picking the next version tag, building the Windows release app, and publishing a GitHub Release would all be manual, error-prone steps. A manual-trigger GitHub Actions release workflow lets a maintainer click **Run workflow** whenever it is time to cut a release and publish a verified, versioned portable Windows build from `main` without pushing bot commits back to the branch.

## What Changes

- Add a manually triggered (`workflow_dispatch`) GitHub Actions release workflow that runs only against `main`.
- Compute the next release version from the latest `v*` git tag using a selectable semver bump (`patch`, `minor`, `major`, starting at `v0.1.0` when no `v*` tag exists yet), or accept an optional explicit version override (including prereleases such as `0.2.0-rc.1`), failing fast if the version is invalid or the tag already exists.
- Gate every release on the repository's full sidecar and Flutter CI checks by reusing the existing CI verification workflow so PR checks and release checks cannot drift.
- Build the Windows desktop app in release mode (`flutter build windows --release`) with the resolved version injected at build time (`--build-name` and `--build-number`) and package the portable Windows bundle (`descpy_app.exe`, its required DLLs, `data/`, and `LICENSE`) into a versioned `.zip` archive plus a `SHA256SUMS.txt` file.
- Create the `v<version>` git tag on the exact verified commit and publish the GitHub Release directly from CI with GitHub auto-generated release notes, the portable `.zip`, and `SHA256SUMS.txt` (with optional `draft` and `prerelease` dispatch flags, both defaulting to `false`).
- Never commit version bumps back to `main` (tag-only versioning), keeping branch history clean and compatible with protected `main`.
- Document the manual release process and sync notes in `README.md` and `AGENTS.md`.

Out of scope: freezing the Python sidecar (`descpy-api` via PyInstaller/Nuitka), bundling `scrcpy`/`adb`/`tools.json` and third-party license notices, Flutter-managed sidecar startup/supervision, Windows installers (MSIX/Inno Setup), code signing, macOS/Linux release builds, and Docker/GHCR publishing. Until sidecar freezing and supervision land in a separate change, the portable Windows release contains the Flutter desktop app (`descpy_app.exe` and its runtime files) and connects to a separately started `descpy-api` sidecar.

## Capabilities

### New Capabilities

- `manual-release`: Manual GitHub Actions release pipeline from `main` covering ref enforcement, semver tag resolution and collision checks, CI verification gating, portable Windows executable packaging with checksums, and tag-only GitHub Release publication.

### Modified Capabilities

<!-- None: no existing capability spec changes behavior. -->

## Impact

- **Workflows**: adds `.github/workflows/release.yml` and enables `workflow_call` on `.github/workflows/ci.yml` so the release pipeline reuses the exact same sidecar and Flutter checks without duplication.
- **Scripts & tests**: adds a small version-resolution script with automated unit tests so semver calculation, override validation, and prerelease handling are tested rather than buried in inline shell code.
- **App & API code**: no runtime behavior changes to `descpy-app` or `descpy-api`; `descpy-app/pubspec.yaml` and `descpy-api/pyproject.toml` remain unchanged by release runs because the Windows executable version metadata is injected at build time via `flutter build windows --release --build-name ... --build-number ...`.
- **GitHub permissions**: uses the built-in `GITHUB_TOKEN` with `contents: write` scoped strictly to the publish job (verification and build jobs stay `contents: read`). Works out of the box unless a repository tag ruleset restricts `github-actions[bot]`.
- **Docs**: updates `README.md` (how to cut a release and run the portable app) and `AGENTS.md` (keep release workflow commands aligned with CI).
