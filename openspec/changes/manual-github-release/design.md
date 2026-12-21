## Context

descpy currently has one GitHub Actions workflow, `.github/workflows/ci.yml`, which runs on `pull_request` and `push` to `main`:

- `sidecar`: `ubuntu-latest` (with the scrcpy 5.0 release pinned in `descpy-api/Dockerfile`) and `windows-latest`, running `uv sync --frozen`, `ruff check`, `ruff format --check`, and `pytest`.
- `app`: `windows-latest` with Flutter `3.50.3`, running `flutter pub get`, `dart format --output=none --set-exit-if-changed`, `flutter analyze`, `flutter test`, and `flutter build windows --debug`.

The repository currently has no git tags, no release workflow, and mismatched static versions in `descpy-api/pyproject.toml` (`0.1.0`) and `descpy-app/pubspec.yaml` (`1.0.0+1`). In addition, `descpy-app` is still a proof-of-concept UI that talks to a manually started `descpy-api` sidecar on `127.0.0.1:8000`; freezing the Python sidecar (`PyInstaller` vs `Nuitka`) remains an open question in [ADR-0001](../../../docs/adr/0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md), and Flutter-managed sidecar startup/supervision is not yet built.

### In-force ADRs reviewed

All seven ADRs in `docs/adr/` (`ADR-0001` through `ADR-0007`) are `accepted` and none have been superseded:

- **ADR-0001** (scrcpy CLI launcher behind Python sidecar with Flutter desktop UI): constrains this design by keeping sidecar packaging (`PyInstaller`/`Nuitka`), bundled scrcpy/adb, `tools.json`, and third-party license notices as a separate future step rather than forcing an unmade packager choice here.
- **ADR-0002** through **ADR-0007** (subprocess worker thread, Windows scrcpy exit hang, Mix/Remix UI, SSE events, inward API layers, SQLite storage): unaffected by the release workflow.

None of the in-force ADRs need to be revisited or superseded.

## Goals / Non-Goals

**Goals:**

- Let a maintainer cut a release with one manual click (**Actions → Release → Run workflow** on `main`) without preparing version commits locally.
- Enforce `main`-only execution, strict SemVer validation, tag collision detection, and full CI verification before building or publishing.
- Pin every job (`prepare`, `verify`, `build-windows`, `publish`) to the exact `main` commit SHA captured at dispatch time.
- Produce a ready-to-extract portable Windows release archive (`descpy-windows-x64-v<version>.zip`) containing `descpy_app.exe` and its runtime files, verified with `SHA256SUMS.txt`.
- Create the git tag and GitHub Release directly from CI without pushing bot commits to `main`.
- Keep the packaging directory structure easy to extend once sidecar freezing and scrcpy bundling land.

**Non-Goals:**

- Freezing `descpy-api` (PyInstaller/Nuitka), bundling `scrcpy`/`adb`/`tools.json` or third-party notices, or having Flutter spawn the sidecar.
- Building Windows installers (MSIX, Inno Setup) or Authenticode code signing.
- Building macOS/Linux desktop artifacts or publishing Docker images to GHCR.
- Mutating or committing `descpy-app/pubspec.yaml` or `descpy-api/pyproject.toml` during a release.

## Decisions

### 1. Four-job release pipeline reusing `.github/workflows/ci.yml` via `workflow_call`

`.github/workflows/release.yml` defines a `workflow_dispatch` workflow with four sequential stages:

1. **`prepare`** (`ubuntu-latest`, `permissions: { contents: read }`):
   - Rejects any ref other than `refs/heads/main`.
   - Checks out the repo (`fetch-depth: 0`, `fetch-tags: true`, `persist-credentials: false`).
   - Runs unit tests for the version-resolution script, then resolves `version`, `tag`, `build_name`, `is_prerelease`, and `target_sha` (`github.sha`).
   - Fails fast on invalid `version` input or an already-existing tag before spending runner time on CI and release builds.
2. **`verify`** (`needs: prepare`, `uses: ./.github/workflows/ci.yml`):
   - Adds `workflow_call:` to `.github/workflows/ci.yml` so the release pipeline invokes the exact same `sidecar` and `app` checks as PR/push CI against the dispatch commit SHA.
   - `ci.yml`'s concurrency group uses `ci-${{ github.workflow }}-${{ github.ref }}`, which evaluates to `ci-Release-refs/heads/main` during a release call and will not collide with `ci-CI-refs/heads/main`, while `cancel-in-progress` evaluates to `false` because `github.event_name` is `workflow_dispatch`.
3. **`build-windows`** (`needs: [prepare, verify]`, `runs-on: windows-latest`, `permissions: { contents: read }`):
   - Checks out `needs.prepare.outputs.target_sha` (`persist-credentials: false`).
   - Installs Flutter `3.50.3` using the same SHA-pinned `subosito/flutter-action` as `ci.yml`.
   - Runs `flutter pub get` and `flutter build windows --release --build-name <build_name> --build-number <github.run_number>`.
   - Stages `descpy-app/build/windows/x64/runner/Release/` and root `LICENSE` into `descpy-windows-x64-v<version>/`, verifies `descpy_app.exe` and `data/` exist, archives it into `descpy-windows-x64-v<version>.zip`, writes `SHA256SUMS.txt` (`<lowercase-sha256>  <filename>`), and uploads both via SHA-pinned `actions/upload-artifact`.
4. **`publish`** (`needs: [prepare, build-windows]`, `runs-on: ubuntu-latest`, `permissions: { contents: write }`):
   - Downloads the build artifact via SHA-pinned `actions/download-artifact`.
   - Verifies integrity with `sha256sum --check SHA256SUMS.txt`.
   - Creates the GitHub Release and tag atomically via `gh release create`.

*Alternatives considered:*
- Duplicate the CI test steps inside `release.yml`. Rejected: two copies of lint/test/scrcpy-install commands drift over time.
- Trigger releases automatically when a human pushes a `v*` tag locally. Rejected: the user explicitly wants a manual click in GitHub Actions that takes current `main` and handles versioning, tagging, and publishing from CI.

### 2. Tag-only SemVer resolution in a tested stdlib Python script

Version logic lives in `.github/scripts/resolve_release_version.py` (with unit tests in `.github/scripts/test_resolve_release_version.py`, using only Python's standard library) rather than inline shell in YAML:

- Inputs: `bump` (`patch` | `minor` | `major`, default `patch`), optional `version` override (no leading `v`), optional `prerelease` boolean, and the list of existing git tags.
- When `version` is empty:
  - Filters existing tags matching strict stable `^v(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$` (ignoring prereleases and non-version tags) and sorts numerically by `(major, minor, patch)`.
  - If none exist, returns `0.1.0`.
  - Otherwise increments the chosen component and zeroes lower components.
- When `version` is provided:
  - Validates strict SemVer `MAJOR.MINOR.PATCH` with optional `-PRERELEASE` (`[0-9A-Za-z-]+` dot-separated identifiers, no leading zeros on numeric identifiers, no leading `v`, no `+build` suffix to keep git tags and archive filenames clean).
- Rejects any resolved tag `v<version>` that already exists among all git tags (stable or prerelease).
- Outputs `build_name` as the numeric `MAJOR.MINOR.PATCH` core so Windows `VS_VERSION_INFO` in `descpy-app/windows/runner/Runner.rc` always receives valid numeric version fields even for prerelease tags like `v0.2.0-rc.1`, while the git tag, release title, zip filename, and top-level zip folder carry the full `v<version>`.
- Sets `is_prerelease=true` whenever `inputs.prerelease` is `true` OR `version` contains `-`.

*Alternatives considered:*
- Inline bash/awk in `release.yml`. Rejected: fragile for SemVer sorting (`v0.10.0` vs `v0.9.0`), prerelease filtering, and edge cases; hard to unit test locally.
- Commit version bumps to `pyproject.toml` and `pubspec.yaml` from CI. Rejected: adds bot commits to `main`, conflicts with branch protection rules requiring PRs, and is unnecessary when Windows version metadata is injected via `--build-name` and `--build-number`.

### 3. Atomic tag and release creation via `gh release create --target <sha>`

`publish` runs `gh release create "$TAG" --target "$TARGET_SHA" --title "$TAG" --generate-notes` (with `--notes` prepending a short portable-usage note, `--draft` when `inputs.draft == true`, `--prerelease` when `is_prerelease == true`, and `--latest` when neither draft nor prerelease, else `--latest=false`) and attaches both release assets.

*Alternatives considered:*
- Run `git tag` + `git push origin "$TAG"` and then `gh release create`. Rejected: non-atomic (a failure during upload leaves a dangling tag without a release), requires persisted git push credentials, and would prematurely create a public git tag even when `draft=true`.

### 4. Portable Windows zip layout and future sidecar extension point

A Flutter Windows release executable (`descpy_app.exe`) cannot run alone without `flutter_windows.dll`, plugin DLLs, and the `data/` directory beside it. Packaging them inside a single top-level folder `descpy-windows-x64-v<version>/` inside `descpy-windows-x64-v<version>.zip` keeps extraction tidy and immediately runnable.

When frozen sidecar packaging and bundled scrcpy/adb land in a later change, the staging step in `build-windows` can place the frozen sidecar, `tools.json`, scrcpy/adb binaries, and third-party license notices into that same `descpy-windows-x64-v<version>/` folder without changing the release trigger, versioning, or publish flow.

### 5. Workflow security and concurrency

- Concurrency on `release.yml` uses `group: release-main` with `cancel-in-progress: false` so an active release is never interrupted partway through publishing.
- Top-level `permissions: contents: read`; only `publish` elevates to `permissions: contents: write`.
- Every GitHub Action is pinned to a full commit SHA with a version comment (matching `.github/workflows/ci.yml`).
- All `workflow_dispatch` inputs are passed through step `env:` variables instead of inline `${{ inputs.* }}` shell interpolation to eliminate script injection risk.

## Risks / Trade-offs

- **[Portable zip ships the Flutter app without a bundled sidecar yet]** → Prepend a brief note to the generated GitHub Release body (and document in `README.md`) stating that `descpy-api` must be started separately on `127.0.0.1:8000` until sidecar bundling and supervision are implemented.
- **[Unsigned Windows executable triggers SmartScreen warnings]** → Accepted for early releases (already noted in ADR-0001). `SHA256SUMS.txt` enables download verification; code signing is deferred.
- **[Flutter version pin (`3.50.3`) appears in both `ci.yml` and `release.yml`]** → Document the sync requirement in `AGENTS.md` and comments in both workflow files so Flutter upgrades update both together.
- **[GitHub tag rulesets could restrict `github-actions[bot]`]** → Works with default repository settings using `GITHUB_TOKEN`; if a ruleset later restricts `v*` tags, grant GitHub Actions bypass or switch to a release app token.
- **[Tag-only versioning leaves `pubspec.yaml` and `pyproject.toml` static]** → Accepted trade-off for simpler releases and protected-branch compatibility; the Windows `.exe` still gets accurate version metadata from `--build-name` and `--build-number`.

## Migration Plan

No existing tags or releases exist, so no data or release migration is needed.

1. Merge the workflow, script, tests, and docs to `main`.
2. Run a first verification dispatch via **Actions → Release → Run workflow** on `main` with `draft=true` to verify end-to-end packaging, checksums, and release notes without creating a public tag.
3. Either publish that draft or delete it and run a normal dispatch (`draft=false`) to cut `v0.1.0`.

Rollback: revert the merge commit. Any test draft release can be deleted directly in the GitHub Releases UI without affecting `main`.

## Open Questions

None. All in-force ADRs were reviewed and none need supersession.
