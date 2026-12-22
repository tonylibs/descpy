## Why

The Windows release already ships the sidecar next to the app, but the user has to start `sidecar\descpy-api.exe` by hand, in a console window, before the app works. Opening the app should be enough. ADR-0001 already makes Flutter the owner of the sidecar process; this change (DESCPY-14) builds that part.

## What Changes

- A release build of the app starts `sidecar/descpy-api.exe` from its own folder, on `127.0.0.1` and a free port that the app picks, without a console window.
- The app shows "Starting…" and uses the service only once `GET /health` answers.
- If the service's files are missing, it fails to start, or it isn't ready in 30 seconds, the app explains this in plain language and offers Retry, which starts the service again.
- If the service stops while the app is open, the app shows "Reconnecting…", keeps the device list, and restarts the service up to three times before it shows the error.
- When the app ends for any reason, including a crash or a kill from Task Manager, Windows ends the service and everything it started, including scrcpy windows.
- Only one release app runs per Windows session. A second launch brings the first window to the front and exits.
- The service's output goes to a log file in the app data folder. The previous run's log is kept too.
- Development doesn't change: debug and profile builds, and any build with `DESCPY_API_URL` set, start nothing and use the given or default URL.
- The release packaging also starts the staged app, and checks that its service starts and that nothing is left running afterwards.

Out of scope: the per-launch token and `Host` check, macOS and Linux, an installer or auto-update, and letting other programs discover the port.

## Capabilities

### New Capabilities
- `sidecar-lifecycle`: when and how the app starts, watches, restarts and stops its own service, where the service's output goes, and what a second launch does.

### Modified Capabilities
- `app-health`: the header also shows "Starting…" and "Reconnecting…", the service-down view explains why the app's own service isn't running, and Retry starts that service again.
- `devices`: a service that the app is restarting counts as reconnecting, not as down.
- `sidecar-bundle`: packaging also checks that the staged app starts its service and leaves nothing running.

## Impact

- **descpy-app (Dart)**: `main.dart`, `core/config/`, a new `core/sidecar/`, `core/health/`, `features/health/`, and the readiness checks in `app.dart` and `features/devices/`. No new packages.
- **descpy-app (Windows runner)**: `windows/runner/` gets the single-instance check and the job object.
- **descpy-api**: no change, only a test that its output is complete after a kill.
- **Release**: `.github/scripts/package_windows_release.py` and its tests, and the release notes text in `release.yml`.
- **Docs**: `README.md`, `descpy-app/README.md`, `AGENTS.md`, and a new ADR for tying the sidecar's life to the app.
- **Users**: the released app's service no longer listens on port `8000`. Scripts that need a fixed port can still start `descpy-api.exe` themselves.
