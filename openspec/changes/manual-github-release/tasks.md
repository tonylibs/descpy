Honor `docs/adr/0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md` (do not bundle a frozen sidecar or scrcpy/adb in this change; keep the portable package structure extensible for them later).

## 1. Version resolution script and tests

- [x] 1.1 Write unit tests in `.github/scripts/test_resolve_release_version.py` (stdlib `unittest`) covering: first release default (`0.1.0` with no `v*` tags), `patch`/`minor`/`major` bumps from highest numeric stable tag (`v0.9.0` vs `v0.10.0`), ignoring prerelease and non-version tags when bumping, explicit SemVer overrides (stable and prerelease), rejecting invalid version formats (leading `v`, missing patch, leading zeros, build metadata, whitespace), rejecting duplicate existing tags, computing numeric `build_name`, and setting `is_prerelease` automatically for hyphenated versions
- [x] 1.2 Implement `.github/scripts/resolve_release_version.py` (stdlib Python 3 only) that reads existing tags and inputs (`bump`, `version`, `prerelease`), validates and resolves the release version, and emits `version`, `tag`, `build_name`, and `is_prerelease` (supporting `GITHUB_OUTPUT`)
- [x] 1.3 Verify the unit tests fail before the implementation and pass cleanly with `python -m unittest discover -s .github/scripts`

## 2. Reusable CI verification

- [x] 2.1 Add `workflow_call:` to `.github/workflows/ci.yml` so `.github/workflows/release.yml` can reuse the exact `sidecar` and `app` verification jobs without duplicating checks
- [x] 2.2 Run `.github/scripts/test_resolve_release_version.py` in CI (on `ubuntu-latest`) so changes to the release script are verified on every PR and push to `main`

## 3. Manual release workflow

- [x] 3.1 Create `.github/workflows/release.yml` triggered by `workflow_dispatch` with inputs `bump` (`patch` / `minor` / `major`, default `patch`), `version` (optional string), `draft` (boolean, default `false`), and `prerelease` (boolean, default `false`), serialized via `concurrency` (`group: release-main`, `cancel-in-progress: false`) and top-level `permissions: { contents: read }`
- [x] 3.2 Add the `prepare` job (`ubuntu-latest`): fail if `github.ref != 'refs/heads/main'`, check out with `fetch-depth: 0`, `fetch-tags: true`, and `persist-credentials: false`, pass dispatch inputs via `env:`, run `.github/scripts/test_resolve_release_version.py` and `.github/scripts/resolve_release_version.py`, and export `version`, `tag`, `build_name`, `is_prerelease`, and `target_sha`
- [x] 3.3 Add the `verify` job (`needs: prepare`) calling `./.github/workflows/ci.yml`
- [x] 3.4 Add the `build-windows` job (`needs: [prepare, verify]`, `windows-latest`): check out `target_sha` with `persist-credentials: false`, set up Flutter `3.50.3` with the same SHA-pinned `subosito/flutter-action` as `ci.yml`, run `flutter pub get` and `flutter build windows --release --build-name <build_name> --build-number <github.run_number>`, stage `descpy-app/build/windows/x64/runner/Release/` and root `LICENSE` into `descpy-windows-x64-v<version>/`, assert `descpy_app.exe` and `data/` exist, create `descpy-windows-x64-v<version>.zip` and `SHA256SUMS.txt`, and upload both with a SHA-pinned `actions/upload-artifact`
- [x] 3.5 Add the `publish` job (`needs: [prepare, build-windows]`, `ubuntu-latest`, `permissions: { contents: write }`): download the artifact with a SHA-pinned `actions/download-artifact`, verify `sha256sum --check SHA256SUMS.txt`, and run `gh release create "$TAG" --target "$TARGET_SHA" --title "$TAG" --generate-notes` with portable-usage notes, `--draft` / `--prerelease` / `--latest` flags per inputs, attaching `descpy-windows-x64-v<version>.zip` and `SHA256SUMS.txt`

## 4. Documentation

- [x] 4.1 Update `README.md` with instructions for cutting a release via GitHub Actions and running the portable Windows release zip alongside the sidecar
- [x] 4.2 Update `AGENTS.md` to note that `.github/workflows/release.yml` shares the Flutter version pin and CI checks with `.github/workflows/ci.yml`

## 5. Verification

- [x] 5.1 Run local repository checks listed in `AGENTS.md` (`ruff`, `pytest`, `dart format`, `flutter analyze`, `flutter test`, `flutter build windows --release` smoke test on Windows) and verify the version-resolution unit tests
- [x] 5.2 Validate `.github/workflows/ci.yml` and `.github/workflows/release.yml` YAML syntax, action SHA pinning, permissions scoping, and env-only input handling
- [x] 5.3 Run `openspec validate manual-github-release --type change --strict`
- [ ] 5.4 After merging to `main`, trigger one manual test run of **Actions → Release** with `draft=true` to confirm end-to-end verification, portable `.zip` contents (`descpy_app.exe`, DLLs, `data/`, `LICENSE`), `SHA256SUMS.txt` verification, and generated release notes before publishing `v0.1.0`
