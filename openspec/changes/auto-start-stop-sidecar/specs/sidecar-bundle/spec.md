## ADDED Requirements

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
