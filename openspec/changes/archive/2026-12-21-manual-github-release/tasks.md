Follow `docs/adr/0001`, `0002`, `0006`, `0007`, and `0008`. Keep Flutter-managed sidecar auto-launch and supervision out of scope for this change.

## 1. Version resolution script and tests

- [x] 1.1 Write unit tests in `.github/scripts/test_resolve_release_version.py` (stdlib `unittest`) covering: first release default (`0.1.0` with no `v*` tags), `patch`/`minor`/`major` bumps from highest numeric stable tag (`v0.9.0` vs `v0.10.0`), ignoring prerelease and non-version tags when bumping, explicit SemVer overrides (stable and prerelease), rejecting invalid formats (leading `v`, missing patch, leading zeros, build metadata, whitespace), rejecting duplicate existing tags, computing numeric `build_name`, and setting `is_prerelease` automatically for hyphenated versions
- [x] 1.2 Implement `.github/scripts/resolve_release_version.py` (stdlib Python 3 only) to resolve and validate release versions from git tags and inputs (`bump`, `version`, `prerelease`), emitting `version`, `tag`, `build_name`, and `is_prerelease` (supporting `GITHUB_OUTPUT`)
- [x] 1.3 Verify the unit tests fail before implementation and pass with `python -m unittest discover -s .github/scripts`

## 2. PyInstaller sidecar packaging and Windows tool pin

- [x] 2.1 Add a `packaging` dependency group with `pyinstaller` to `descpy-api/pyproject.toml` and update `descpy-api/uv.lock`
- [x] 2.2 Write unit tests for `descpy_api/entrypoint.py` covering CLI `--host`/`--port` parsing, automatic `../tools/tools.json` discovery when `sys.frozen` is true and `DESCPY_TOOLS_MANIFEST` is unset, explicit `DESCPY_TOOLS_MANIFEST` precedence, and preserving `PATH` fallback when not frozen
- [x] 2.3 Implement `descpy-api/src/descpy_api/entrypoint.py` calling `uvicorn.run(app, ..., reload=False)` without violating `tests/test_architecture.py` (ADR-0006)
- [x] 2.4 Create `descpy-api/packaging/descpy-api.spec` configuring a PyInstaller `--onedir` build (`descpy-api.exe` + `_internal/`, `console=True`) that bundles `src/descpy_api/infrastructure/migrations/` and required hidden imports (ADR-0007, ADR-0008)
- [x] 2.5 Create `descpy-api/packaging/scrcpy-win64.json` pinning the official Windows `scrcpy` release URL and verified upstream SHA-256 matching `SCRCPY_CLI_VERSION`, and add a unit test in `descpy-api/tests/` asserting its `version == SCRCPY_CLI_VERSION`
- [x] 2.6 Add a Windows bundle assembly and frozen smoke-test script (e.g. `.github/scripts/package_windows_release.py` or `descpy-api/packaging/`) that downloads and SHA-256-verifies Windows `scrcpy`, stages `descpy_app.exe` + Flutter runtime + `sidecar/` + `tools/` (`tools.json` + `scrcpy/`) + `LICENSE` + `THIRD_PARTY_NOTICES/`, starts `sidecar/descpy-api.exe` with `DESCPY_TOOLS_MANIFEST` unset and an isolated `DESCPY_DATA_DIR`, asserts `GET /health` is `healthy: true` and `GET /scrcpy/version` returns the pinned version from the staged folder, stops the sidecar cleanly, zips `descpy-windows-x64-v<version>.zip`, and writes `SHA256SUMS.txt`

## 3. Reusable CI verification

- [x] 3.1 Add `workflow_call:` to `.github/workflows/ci.yml` so `.github/workflows/release.yml` reuses the exact `sidecar` and `app` verification jobs without duplicating checks
- [x] 3.2 Run `.github/scripts/test_resolve_release_version.py` in CI so release script changes are verified on every PR and push to `main`

## 4. Manual release workflow

- [x] 4.1 Create `.github/workflows/release.yml` triggered by `workflow_dispatch` with inputs `bump` (`patch` / `minor` / `major`, default `patch`), `version` (optional string), `draft` (boolean, default `false`), and `prerelease` (boolean, default `false`), serialized via `concurrency` (`group: release-main`, `cancel-in-progress: false`) and top-level `permissions: { contents: read }`
- [x] 4.2 Add the `prepare` job (`ubuntu-latest`): fail if `github.ref != 'refs/heads/main'`, check out with `fetch-depth: 0`, `fetch-tags: true`, and `persist-credentials: false`, pass dispatch inputs via `env:`, run `.github/scripts/test_resolve_release_version.py` and `.github/scripts/resolve_release_version.py`, and export `version`, `tag`, `build_name`, `is_prerelease`, and `target_sha`
- [x] 4.3 Add the `verify` job (`needs: prepare`) calling `./.github/workflows/ci.yml`
- [x] 4.4 Add the `build-windows` job (`needs: [prepare, verify]`, `windows-latest`): check out `target_sha` (`persist-credentials: false`), set up `uv` and Flutter `3.50.3` with the same SHA-pinned actions as `ci.yml`, run `flutter build windows --release --build-name <build_name> --build-number <github.run_number>`, build the PyInstaller `--onedir` sidecar (`uv sync --frozen --group packaging` + `uv run --group packaging pyinstaller --noconfirm --clean packaging/descpy-api.spec`), run the staging + frozen smoke-test + zip + `SHA256SUMS.txt` script, and upload the release zip and checksums with a SHA-pinned `actions/upload-artifact`
- [x] 4.5 Add the `publish` job (`needs: [prepare, build-windows]`, `ubuntu-latest`, `permissions: { contents: write }`): download the artifact with a SHA-pinned `actions/download-artifact`, verify `sha256sum --check SHA256SUMS.txt`, and run `gh release create "$TAG" --target "$TARGET_SHA" --title "$TAG" --generate-notes` with portable usage notes, `--draft` / `--prerelease` / `--latest` flags per inputs, attaching `descpy-windows-x64-v<version>.zip` and `SHA256SUMS.txt`

## 5. Documentation

- [x] 5.1 Update `README.md` with instructions for cutting a release via GitHub Actions and running the portable Windows bundle (`sidecar\descpy-api.exe` + `descpy_app.exe`, noting no Python/`uv`/`scrcpy` install is needed)
- [x] 5.2 Update `descpy-api/README.md` and `AGENTS.md` to document the PyInstaller `--onedir` build (`packaging` group), `scrcpy-win64.json` version pin, and keeping `.github/workflows/release.yml` in sync with `.github/workflows/ci.yml`

## 6. Verification

- [x] 6.1 Run all local CI checks from `AGENTS.md` (`ruff check`, `ruff format --check`, `pytest` including architecture & version-pin tests, `python -m unittest discover -s .github/scripts`, `dart format`, `flutter analyze`, `flutter test`, `flutter build windows --release`)
- [x] 6.2 Build the PyInstaller `--onedir` sidecar locally on Windows and run the full staging + frozen smoke test (`GET /health` healthy, `GET /scrcpy/version` returning pinned bundled `scrcpy.exe`, Alembic migrations creating `descpy.db` in temp folder) and test once with a real Android device attached and once without one (verified 2026-12-21: frozen smoke test passed, 49.07 MB zip packaged and extracted, manual test passed without device and with a real Android device mirroring)
- [x] 6.3 Validate `.github/workflows/ci.yml` and `.github/workflows/release.yml` YAML syntax, action SHA pinning, permissions scoping, and env-only input handling
- [x] 6.4 Run `openspec validate manual-github-release --type change --strict`
- [x] 6.5 After merging to `main`, trigger one manual test run of **Actions → Release** with `draft=true` to verify end-to-end CI, PyInstaller freezing, scrcpy bundling, frozen smoke test, `.zip` layout, `SHA256SUMS.txt`, and release notes before publishing `v0.1.0` (verified 2026-12-21: run #50833617496 succeeded in 8m46s and created Draft `v0.1.0` on `36f56139` with `descpy-windows-x64-v0.1.0.zip` and `SHA256SUMS.txt`)
