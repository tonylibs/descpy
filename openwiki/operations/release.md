---
type: operations
title: Windows release pipeline
description: How a portable Windows release is versioned, built, staged, smoke-tested and published, how to try it locally, and what to change on a scrcpy upgrade.
tags: [release, windows, github-actions, pyinstaller, packaging]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T07:31:24.357Z
sources:
  - id: openwiki-source-78e5f3bb9f3e4da6ce6a5b27
    resource: repo://.github/scripts/package_windows_release.py
  - id: openwiki-source-c8558c030cd322f533378d93
    resource: repo://.github/scripts/resolve_release_version.py
  - id: openwiki-source-4d1d392666be6dfdd7a91a2e
    resource: repo://.github/workflows/release.yml
  - id: openwiki-source-41ca4c3c9e9ea7b2919c3990
    resource: repo://descpy-app/lib/core/data/sidecar/sidecar_process.dart
generated: { by: "claude-code", at: "2026-12-28T07:31:24.357Z" }
---

# Windows release pipeline

A release is one portable zip, `descpy-windows-x64-v<version>.zip`, plus `SHA256SUMS.txt`. It is started by hand with **Actions → Release → Run workflow** on `main`. The README has the step-by-step guide; this page explains how it works.

## Stages

<!-- openwiki: mermaid parse failed and this diagram was converted to a text fence so it does not break rendering. Fix the diagram source and restore the mermaid fence. Parser error: Heuristic: an unescaped angle bracket inside a label breaks rendering; rephrase the label. -->
```text
flowchart LR
  P[prepare<br/>version, commit] --> V[verify<br/>calls ci.yml] --> B[build-windows<br/>build, freeze, stage, smoke test] --> U[publish<br/>GitHub Release]
```

1. **prepare** refuses any branch but `main`, resolves the version and fixes the commit. Later stages build that commit, even if `main` moves on.
2. **verify** runs the whole CI workflow. See [Testing and CI](testing.md).
3. **build-windows** builds the app, freezes the sidecar with PyInstaller and runs `package_windows_release.py`.
4. **publish** checks the checksum and creates the release. Only this job may write to the repository.

Releases run one at a time and are never cancelled by a newer one.

## Version

Tags are the only source of versions; nothing is committed to `main`.

- Without an explicit version, the highest stable `vX.Y.Z` tag is bumped by `patch`, `minor` or `major`. With no such tag, the first version is `0.1.0`.
- An explicit version has no leading `v` and no build metadata. A suffix such as `-rc.1` makes it a prerelease.
- An existing tag is an error.
- Drafts and prereleases are not marked as latest.

## Layout of the zip

| Path | Content |
|---|---|
| `descpy_app.exe`, DLLs, `data/` | Flutter release build with the Visual C++ runtime |
| `sidecar/` | Frozen `descpy-api.exe` and `_internal/` |
| `tools/tools.json`, `tools/scrcpy/` | Manifest, and the official scrcpy release with adb |
| `LICENSE`, `THIRD_PARTY_NOTICES/` | Licenses |

The frozen sidecar finds `../tools/tools.json` by itself, so the folders must stay together.

The scrcpy archive is downloaded from the address in `descpy-api/packaging/scrcpy-win64.json` and must match the SHA-256 there. Paths in the archive that would leave the target folder are refused.

## Smoke tests

The packaging script tests the staged folder before it creates the zip:

- **Sidecar:** it starts without a manifest setting. `/health` must be healthy, `/scrcpy/version` must name the bundled binary and the pinned version, and the database must have been created.
- **App:** it is started twice, then closed once like a user would and killed once. Each time, the sidecar and the adb server must end too.
- Neither may add or remove files in the staged folder.

The app test uses a port of its own for adb, so that a developer's adb server is left alone.

The test reads `started as process` and `ready on port` from `sidecar.log`. **Changing these log texts in the app breaks the release.** Close a running descpy first, since a release build allows only one.

The smoke test cannot notice missing Visual C++ DLLs, as build computers have them. The script checks for those files by name instead.

## Try it locally

On Windows, from the repository root:

```sh
cd descpy-app && flutter build windows --release && cd ..
cd descpy-api && uv sync --frozen --group packaging
uv run --group packaging pyinstaller --noconfirm --clean packaging/descpy-api.spec && cd ..
python .github/scripts/package_windows_release.py --version 0.0.0 --output-dir <folder>
```

The complete workflow can only be tested after merging, with `draft=true`.

## When things change

**A new scrcpy version:** update `scrcpy-win64.json`, the `Dockerfile` and `SCRCPY_CLI_VERSION` together. [Scrcpy options and the Profiler](../concepts/scrcpy-profiler.md) lists the rest.

**Flutter or action versions:** `ci.yml` and `release.yml` each name them, so change both.

**A module that is imported dynamically:** add it to `hiddenimports` in `packaging/descpy-api.spec`. Migrations are collected as data files automatically.

The scripts use only the Python standard library and have tests next to them: `python -m unittest discover -s .github/scripts`.

Related: [App and sidecar lifecycle](../workflows/app-and-sidecar-lifecycle.md).
