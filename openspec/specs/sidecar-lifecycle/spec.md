# sidecar-lifecycle Specification

## Purpose

Lets users open the released Windows app without starting anything else: the app starts its own service, restarts it if it stops, and leaves nothing running when it ends.

## Requirements

### Requirement: Start the bundled service with the app
When a release build of the app opens on Windows, it SHALL start `sidecar/descpy-api.exe` from its own install folder, listening on `127.0.0.1` and a free port that the app chooses. No console window SHALL appear. The app SHALL send all its requests to that address.

#### Scenario: Open the released app
- **GIVEN** an extracted release, and no service running
- **WHEN** the user opens `descpy_app.exe`
- **THEN** the app becomes ready without further action, and no other window appears

#### Scenario: Default port in use
- **GIVEN** another program listens on port `8000`
- **WHEN** the user opens the app
- **THEN** the app's service uses another port, and the app becomes ready

#### Scenario: Started from another folder
- **WHEN** the app is started while the working directory is not its install folder
- **THEN** it still starts the service from its install folder

### Requirement: Wait until the service answers
The app SHALL treat the service as started once `GET /health` gets an HTTP answer, whatever its content. Until a start or a start after Retry succeeds, it SHALL NOT send any other request. During a restart, only the device list MAY also try to reconnect.

#### Scenario: Slow start
- **WHEN** the service needs ten seconds before it answers `GET /health`
- **THEN** the app sends no other request during that time, and loads its data afterwards

#### Scenario: Started but unhealthy
- **WHEN** the service answers `GET /health` with `healthy` set to `false`
- **THEN** the service counts as started, and the app shows the reason and hint from the answer

### Requirement: Report a failed start
If the service's executable is missing, can't be started, exits before it answers, or doesn't answer within 30 seconds, the app SHALL treat the start as failed and SHALL NOT repeat it by itself. After the time limit, the app SHALL stop the process.

#### Scenario: Executable missing
- **WHEN** the app opens and `sidecar/descpy-api.exe` doesn't exist
- **THEN** the start fails at once, because files are missing

#### Scenario: Exits at once
- **WHEN** the service exits before it answers `GET /health`
- **THEN** the start fails without waiting for the time limit

#### Scenario: Never answers
- **WHEN** the service runs but doesn't answer within 30 seconds
- **THEN** the start fails, and the process is no longer running

### Requirement: Restart a service that stops
If the service stops after it was started, the app SHALL start it again at the same address, up to three times in a row and one second apart. A restart that fails SHALL count as one of the three. After the third, the app SHALL give up. The count SHALL start over once the service has run for one minute.

#### Scenario: Service killed once
- **WHEN** the running service is killed
- **THEN** the app starts it again at the same address and becomes ready without user action

#### Scenario: Service keeps stopping
- **WHEN** the service stops again right after each of three restarts
- **THEN** the app doesn't start it a fourth time, and reports that it kept stopping

#### Scenario: Occasional stops
- **WHEN** the service has been restarted three times, then runs for more than one minute and stops
- **THEN** the app starts it again

#### Scenario: Mirror running
- **WHEN** the service is killed while a mirror is open
- **THEN** the mirror stays open while the service is restarted

### Requirement: Start again on request
After a failed start, or after the app gave up restarting, Retry SHALL start the service again with a full set of restarts. If the service's process still runs but doesn't answer, Retry SHALL stop it and start a new one.

#### Scenario: Retry after a failure
- **WHEN** a start failed, the cause is fixed, and the user activates Retry
- **THEN** the service starts, and the app becomes ready

#### Scenario: Service hangs
- **WHEN** the service's process runs without answering, the app shows the service as down, and the user activates Retry
- **THEN** the old process is stopped, and a new one is started

### Requirement: Leave nothing running
When the app ends for any reason, the service and every process it started, including scrcpy windows, SHALL end too. A program that was running before the app started, such as the user's own adb server, SHALL NOT be stopped.

#### Scenario: Window closed
- **WHEN** the user closes the app while a mirror is open
- **THEN** the mirror closes, and neither `descpy-api.exe` nor a scrcpy that it started is running

#### Scenario: Killed or crashed
- **WHEN** the app is ended from Task Manager or crashes
- **THEN** neither `descpy-api.exe` nor a scrcpy that it started is running

#### Scenario: App closed during the start
- **WHEN** the user closes the app before the service answers
- **THEN** `descpy-api.exe` is not running afterwards

#### Scenario: Own adb server
- **GIVEN** an adb server of the version that descpy uses was running before the app started
- **WHEN** the app is closed
- **THEN** that adb server is still running

### Requirement: Run one app at a time
A release build SHALL run at most once per Windows session. Another launch SHALL bring the open window to the front, restoring it if it is minimized, and exit without starting a service.

#### Scenario: Second launch
- **WHEN** the app is open and minimized with a mirror running, and the user opens it again
- **THEN** the open window is restored and gets the focus, no second window or service appears, and the mirror keeps running

#### Scenario: Launch after closing
- **WHEN** the user closes the app and opens it again
- **THEN** it starts normally

### Requirement: Keep a log of the service
The app SHALL write the service's output to `logs/sidecar.log` in the app data folder, together with the time of each start, successful start, stop with its exit code, and restart. When the app opens, it SHALL keep the previous log as `logs/sidecar.previous.log` and replace an older one. If the log can't be written, the app SHALL work without it.

#### Scenario: Service crashes
- **WHEN** the service prints an error and exits
- **THEN** `sidecar.log` contains that error and the exit code

#### Scenario: Next launch
- **WHEN** the service failed, and the user closes and opens the app
- **THEN** the output of the failed run is in `sidecar.previous.log`

#### Scenario: Log folder not writable
- **WHEN** the log file can't be created
- **THEN** the service still starts, and the app becomes ready

### Requirement: Start nothing during development
A debug or profile build, and any build with `DESCPY_API_URL` set, SHALL NOT start, restart or stop a service, or write its log. It SHALL use `DESCPY_API_URL`, or `http://127.0.0.1:8000` when that isn't set.

#### Scenario: Debug build
- **WHEN** a developer runs `flutter run -d windows`
- **THEN** the app uses `http://127.0.0.1:8000` and starts no service

#### Scenario: Release build with an address
- **WHEN** a release build was made with `--dart-define=DESCPY_API_URL=http://127.0.0.1:9000`
- **THEN** the app uses that address and starts no service

#### Scenario: Released app open during development
- **WHEN** a released app is open and a developer starts a debug build
- **THEN** the debug build opens normally
