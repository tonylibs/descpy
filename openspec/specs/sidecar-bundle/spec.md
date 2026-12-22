# sidecar-bundle Specification

## Purpose

Defines how `descpy-api` is frozen into a standalone Windows PyInstaller `--onedir` executable with Alembic migrations, paired with checksum-verified pinned Windows `scrcpy`/`adb` binaries, `tools.json`, and third-party notices, and smoke-tested before release packaging.

## Requirements

### Requirement: Freeze descpy-api into a Windows PyInstaller onedir bundle
The repository SHALL provide a PyInstaller `--onedir` build configuration and top-level server entrypoint for `descpy-api` that produces a standalone Windows executable `descpy-api.exe` alongside its `_internal/` runtime directory. The frozen executable SHALL run without a system Python or `uv` installation and SHALL include all shipped Alembic migration files.

#### Scenario: Frozen sidecar starts and upgrades storage without Python installed
- **GIVEN** `descpy-api` has been built with PyInstaller `--onedir` into `sidecar/`
- **WHEN** `sidecar/descpy-api.exe` is started with `DESCPY_DATA_DIR` pointing to an empty temporary folder and a valid `tools.json`
- **THEN** it listens on localhost, creates and upgrades `descpy.db` using the bundled Alembic migrations, and serves `GET /health` with `200` and `healthy: true`

#### Scenario: Server host and port are configurable via CLI flags
- **GIVEN** the frozen `descpy-api.exe` is started from a script or launcher
- **WHEN** `--host 127.0.0.1 --port <port>` is passed (defaulting to `127.0.0.1` and `8000` when omitted)
- **THEN** the sidecar binds to the requested loopback host and port without enabling reload mode

### Requirement: Resolve bundled tools automatically in a frozen portable layout
When running from a frozen executable with `DESCPY_TOOLS_MANIFEST` unset, the sidecar entrypoint SHALL detect a sibling `../tools/tools.json` relative to the executable and use it as the authoritative tools manifest. An explicit `DESCPY_TOOLS_MANIFEST` value SHALL always take precedence, and non-frozen runs SHALL retain `PATH` fallback behavior.

#### Scenario: Frozen sidecar started directly inside the portable bundle
- **GIVEN** `sidecar/descpy-api.exe` sits beside `tools/tools.json` in an extracted portable bundle and `DESCPY_TOOLS_MANIFEST` is not set
- **WHEN** `sidecar/descpy-api.exe` starts and receives `GET /scrcpy/version`
- **THEN** it runs the bundled `tools/scrcpy/scrcpy.exe` named in `tools/tools.json` and returns its version and absolute path

#### Scenario: Explicit manifest overrides bundled default
- **GIVEN** `DESCPY_TOOLS_MANIFEST` is explicitly set to another manifest path
- **WHEN** `sidecar/descpy-api.exe` starts
- **THEN** it uses the explicit manifest path rather than `../tools/tools.json`

#### Scenario: Development run without a manifest is unchanged
- **GIVEN** `descpy-api` is run unfrozen in development with `DESCPY_TOOLS_MANIFEST` unset
- **WHEN** a client requests `GET /scrcpy/version`
- **THEN** the sidecar searches `PATH` as specified by `bundled-tools`

### Requirement: Pin and verify the Windows scrcpy release
The repository SHALL pin the official Windows `scrcpy` release archive URL and SHA-256 checksum matching `SCRCPY_CLI_VERSION`. Automated tests SHALL fail if the pinned Windows scrcpy version diverges from `SCRCPY_CLI_VERSION`, and packaging SHALL verify the downloaded archive's SHA-256 digest before extraction.

#### Scenario: Version pin drift fails tests
- **GIVEN** the pinned Windows scrcpy manifest names a different version than `SCRCPY_CLI_VERSION`
- **WHEN** `pytest` runs
- **THEN** the version-sync test fails

#### Scenario: Checksum mismatch aborts packaging
- **GIVEN** the downloaded Windows scrcpy archive does not match the pinned SHA-256 checksum
- **WHEN** the Windows bundle staging step runs
- **THEN** packaging fails immediately and no release archive is produced

### Requirement: Stage bundled tools manifest and third-party notices
During Windows release packaging, the build SHALL extract the verified Windows `scrcpy` binaries into `tools/scrcpy/`, generate `tools/tools.json` with relative paths to `scrcpy/scrcpy.exe` and `scrcpy/adb.exe`, and stage required third-party notices under `THIRD_PARTY_NOTICES/`.

#### Scenario: Staged tools manifest and notices
- **GIVEN** the downloaded Windows scrcpy archive passes SHA-256 verification
- **WHEN** the Windows bundle staging step completes
- **THEN** `tools/scrcpy/` contains `scrcpy.exe`, `adb.exe`, `scrcpy-server`, and runtime DLLs, `tools/tools.json` points to `scrcpy/scrcpy.exe` and `scrcpy/adb.exe`, and `THIRD_PARTY_NOTICES/` contains the bundled tool notices

### Requirement: Smoke-test the frozen bundle before zipping
Before creating the release zip archive, the Windows build job SHALL start the staged `sidecar/descpy-api.exe` against the staged `tools/tools.json` and an isolated temporary `DESCPY_DATA_DIR`, verify `GET /health` reports `healthy: true` and `GET /scrcpy/version` returns the pinned scrcpy version from inside the staged `tools/scrcpy/` folder, and stop the sidecar cleanly before archiving.

#### Scenario: Healthy frozen bundle passes smoke test
- **GIVEN** `sidecar/descpy-api.exe` and `tools/` are staged in the release folder
- **WHEN** the smoke test starts `sidecar/descpy-api.exe` on a test loopback port with a temporary `DESCPY_DATA_DIR`
- **THEN** `GET /health` returns `{"healthy": true, ...}`, `GET /scrcpy/version` returns the pinned version and staged `scrcpy.exe` path, and the sidecar process is terminated cleanly without polluting the staged folder

#### Scenario: Missing migration or broken tool fails release packaging
- **GIVEN** the frozen sidecar is missing Alembic migrations or `tools/tools.json` points to a missing binary
- **WHEN** the smoke test runs
- **THEN** `GET /health` returns `healthy: false` or fails, aborting the release workflow before any tag or GitHub Release is created

### Requirement: Smoke-test the staged app before zipping
Before creating the release zip archive, the Windows build job SHALL start the staged `descpy_app.exe` with an isolated temporary `DESCPY_DATA_DIR` and without starting the sidecar itself. It SHALL verify that the app's service answers `GET /health` with `healthy: true`, and that the service no longer answers after the app has ended. It SHALL check this once with the app's window closed normally and once with only the app's process killed.

#### Scenario: App starts and stops its service
- **GIVEN** the app, `sidecar/` and `tools/` are staged in the release folder
- **WHEN** the smoke test starts `descpy_app.exe`, waits until its service is healthy, and then ends the app
- **THEN** the service stops answering within ten seconds, both after a normal close and after a kill, and the staged folder is unchanged

#### Scenario: Service left running fails release packaging
- **WHEN** the service still answers ten seconds after the app has ended
- **THEN** packaging fails before any tag or GitHub Release is created, and the smoke test stops the service that was left

#### Scenario: App doesn't start its service
- **WHEN** no service is healthy within the smoke test's time limit
- **THEN** packaging fails, and its output contains the service's log if there is one
