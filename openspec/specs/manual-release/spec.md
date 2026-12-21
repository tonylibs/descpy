# manual-release Specification

## Purpose

Lets maintainers cut and publish portable Windows releases of descpy on demand from `main` via GitHub Actions, with automatic SemVer tag resolution, CI verification gating, SHA-256 checksums, and tag-only GitHub Release publication.

## Requirements

### Requirement: Trigger releases manually from main only
The release workflow SHALL be triggered manually through GitHub Actions (`workflow_dispatch`) and SHALL only run against `refs/heads/main`. Runs dispatched from any other branch or tag SHALL fail before verification, building, tagging, or release creation. Concurrent release runs SHALL be serialized without cancelling an in-progress run.

#### Scenario: Dispatched on main
- **GIVEN** a maintainer opens the Release workflow in GitHub Actions and selects branch `main`
- **WHEN** the maintainer clicks **Run workflow**
- **THEN** the workflow accepts the dispatch and runs against the `main` commit SHA captured at dispatch time

#### Scenario: Dispatched from a non-main branch
- **GIVEN** a maintainer selects a branch other than `main` (such as `feat/example`)
- **WHEN** the maintainer clicks **Run workflow**
- **THEN** the workflow fails in its initial guard step, and no build, git tag, or GitHub Release is created

#### Scenario: Second release triggered while one is in progress
- **GIVEN** a release workflow run is already running on `main`
- **WHEN** another release workflow run is dispatched on `main`
- **THEN** the in-progress run is not cancelled, and the second run waits until the first finishes

### Requirement: Compute the next release version from existing tags
The release workflow SHALL accept a `bump` choice (`patch`, `minor`, or `major`, defaulting to `patch`) and an optional `version` override. When `version` is empty, the workflow SHALL select the highest existing stable `vX.Y.Z` tag and increment the chosen component, defaulting to `0.1.0` when no stable `vX.Y.Z` tag exists.

#### Scenario: First release with no existing version tags
- **GIVEN** the repository has no existing `vX.Y.Z` tags
- **WHEN** the release workflow is dispatched with default inputs (`bump=patch`, `version=""`)
- **THEN** the resolved version is `0.1.0` and the target tag is `v0.1.0`

#### Scenario: Bump patch, minor, or major from latest stable tag
- **GIVEN** the highest existing stable tag is `v0.1.2`
- **WHEN** the release workflow is dispatched with `version=""` and `bump` set to `patch`, `minor`, or `major`
- **THEN** the resolved tag is `v0.1.3`, `v0.2.0`, or `v1.0.0` respectively

#### Scenario: Stable bump ignores existing prerelease tags
- **GIVEN** the repository contains tags `v0.1.2` and `v0.2.0-rc.1`
- **WHEN** the release workflow is dispatched with `bump=patch` and `version=""`
- **THEN** the resolved tag is `v0.1.3`

### Requirement: Validate explicit version overrides and reject duplicate tags
When `version` is provided, it SHALL match strict SemVer (`MAJOR.MINOR.PATCH` with an optional `-PRERELEASE` suffix and no leading `v`). The workflow SHALL fail before verification or building if `version` is invalid or if tag `v<version>` already exists.

#### Scenario: Explicit version override
- **GIVEN** the repository has tag `v0.1.2`
- **WHEN** the release workflow is dispatched with `version="0.2.0-rc.1"`
- **THEN** the resolved version is `0.2.0-rc.1`, the target tag is `v0.2.0-rc.1`, and `bump` is ignored

#### Scenario: Invalid explicit version
- **GIVEN** a maintainer dispatches the release workflow with `version="v1.0.0"` or `version="1.2"`
- **WHEN** version resolution runs
- **THEN** the workflow fails immediately with a clear validation error, and no build, tag, or release is created

#### Scenario: Target tag already exists
- **GIVEN** tag `v0.1.0` already exists in the repository
- **WHEN** the release workflow is dispatched with `version="0.1.0"`
- **THEN** the workflow fails immediately before running verification or builds, and the existing tag and release are untouched

### Requirement: Gate releases on full CI verification
Before building release artifacts or publishing a release, the release workflow SHALL run the full repository CI checks (sidecar lint, format, and tests on Ubuntu and Windows; Flutter format, analyze, tests, and Windows debug build) against the exact commit SHA being released. If any check fails, the workflow SHALL NOT create a tag or publish a GitHub Release.

#### Scenario: All CI checks pass
- **GIVEN** the target `main` commit passes all sidecar and Flutter checks
- **WHEN** verification finishes
- **THEN** the workflow proceeds to build and package the portable Windows release

#### Scenario: A CI check fails
- **GIVEN** any sidecar or Flutter check fails on the target `main` commit
- **WHEN** verification finishes
- **THEN** the workflow fails, and no git tag or GitHub Release is created

### Requirement: Package a portable Windows release bundle with checksums
The release workflow SHALL build `descpy-app` on `windows-latest` in release mode for the verified commit SHA, injecting the release version via `--build-name` and `--build-number` without modifying tracked version files. It SHALL assemble the Flutter release output, the frozen `sidecar/` bundle, `tools/`, `LICENSE`, and third-party notices into `descpy-windows-x64-v<version>.zip` with a matching `SHA256SUMS.txt`.

#### Scenario: Portable Windows archive contents and checksum
- **GIVEN** verification and frozen sidecar smoke checks succeeded for resolved version `0.1.0`
- **WHEN** the Windows release build and packaging job completes
- **THEN** `descpy-windows-x64-v0.1.0.zip` contains `descpy-windows-x64-v0.1.0/descpy_app.exe`, Flutter runtime files (`data/` and DLLs), `sidecar/descpy-api.exe`, `tools/tools.json`, `tools/scrcpy/`, `LICENSE`, and `THIRD_PARTY_NOTICES/`, and `SHA256SUMS.txt` matches the zip's SHA-256 digest

#### Scenario: Version metadata embedded without modifying tracked files
- **GIVEN** the resolved version is `0.1.0`
- **WHEN** the Windows release build runs
- **THEN** the build passes `--build-name=0.1.0` and a positive integer `--build-number` so the executable metadata reflects the release version, while `pubspec.yaml` and `pyproject.toml` remain unchanged in git

### Requirement: Publish a tag-only GitHub Release from CI
After verification and packaging succeed, the workflow SHALL create a GitHub Release for `v<version>` targeting the verified `main` commit SHA with auto-generated release notes, `descpy-windows-x64-v<version>.zip`, and `SHA256SUMS.txt`, without pushing commits to `main`. Only the publish job SHALL request `contents: write`.

#### Scenario: Standard published release
- **GIVEN** verification and packaging succeeded for commit `<sha>` and resolved version `0.1.0`, with `draft=false` and `prerelease=false`
- **WHEN** the publish job runs
- **THEN** tag `v0.1.0` is created pointing to `<sha>`, a published latest GitHub Release `v0.1.0` is created with auto-generated release notes and both release assets attached, and `main` receives no new commits

#### Scenario: Main advances while the release workflow is running
- **GIVEN** a release workflow was dispatched when `main` pointed to commit `<sha-1>`
- **WHEN** a new commit `<sha-2>` is pushed to `main` before the publish job runs
- **THEN** the release builds, tags, and publishes `<sha-1>`, never `<sha-2>`

### Requirement: Support draft and prerelease publication flags
The release workflow SHALL accept optional boolean dispatch inputs `draft` (default `false`) and `prerelease` (default `false`). Any SemVer prerelease version containing `-` SHALL be marked as a prerelease automatically. Draft and prerelease releases SHALL NOT be marked as the latest GitHub Release.

#### Scenario: Prerelease version published
- **GIVEN** the resolved version is `0.2.0-rc.1` and `draft=false`
- **WHEN** the publish job runs
- **THEN** the GitHub Release for `v0.2.0-rc.1` is marked as a prerelease and is not marked as the latest release

#### Scenario: Draft release created
- **GIVEN** the maintainer dispatched the workflow with `draft=true`
- **WHEN** the publish job runs
- **THEN** a Draft GitHub Release targeting `<sha>` for `v<version>` is created with auto-generated notes and both release assets attached, without marking it as latest
