## Context

See [proposal.md](proposal.md) for the motivation and [specs/](specs/) for the required behavior.

Current state:

- `AppConfig` holds one URL, fixed at build time (`DESCPY_API_URL`, default `http://127.0.0.1:8000`). `sidecarApiProvider` builds the HTTP client from it.
- `healthProvider` checks once at startup. When the sidecar can't be reached, `HealthShell` replaces the page with `ServiceDownView`, and Retry only repeats the check.
- `devicesProvider` already keeps its list and shows "Reconnecting…" when its stream breaks, and tries again every second. It lives only while `canMirrorProvider` is true and is rebuilt when the API client changes.
- `descpy-api.exe` is a console program that accepts `--host` and `--port`, and finds `../tools/tools.json` by itself.
- `windows/runner/main.cpp` is Flutter's template.

ADR-0001 gives the sidecar process to Flutter, and lists a job object, exit on stdin EOF, and a single app instance as mitigations for orphaned processes.

Checked on this machine (Windows 11) while writing this design:

| Question | Result |
|---|---|
| Does Dart open a console window for a child of a GUI app? | No. In the pinned SDK (3.14.3), `Process.start` passes `CREATE_NO_WINDOW` in its normal mode (`runtime/bin/process_win.cc`). |
| Does a kill-on-close job that a process puts itself in cover its descendants? | Yes. After the parent was killed, its child, its grandchild and an adb server on a private port were all gone. |
| Can a new server use the port of one that was just killed with open connections? | Yes, four times in a row. |

## Goals / Non-Goals

**Goals:**

- One place decides whether the app owns a sidecar, so development and existing tests keep their behavior.
- Windows, not our code, guarantees that nothing is left running.
- A restart keeps the API client, the device list and unsaved choices.
- The lifecycle can be tested with a fake executable, without Flutter widgets or a real sidecar.

**Non-Goals:**

- A graceful sidecar shutdown. Nothing needs it: SQLite survives a kill, and descpy doesn't offer recording yet.
- The items that the proposal lists as out of scope.

## Decisions

### 1. The app puts itself in a kill-on-close job object

At startup, `windows/runner` creates a job object with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, assigns its own process to it, and never closes the handle. Child processes join the job automatically. Windows closes the handle when the app ends, however it ends, and then ends every process in the job: the sidecar, scrcpy, and an adb server that descpy started. An adb server that was already running is outside the job and stays, as ADR-0001 asks.

A sidecar crash doesn't end the job, so running mirrors survive a restart.

Alternatives:

- *The sidecar exits on stdin EOF.* Works on every platform, but it needs a watcher thread in the sidecar, fails when the sidecar hangs, and doesn't stop scrcpy.
- *Dart creates the job through FFI and adds the sidecar after starting it.* Needs an FFI dependency, and a crash between the two steps leaves an orphan.
- *The sidecar owns the job.* A sidecar crash would close running mirrors, and an app crash would still need stdin EOF.

If creating or assigning the job fails, the app continues and writes a debugger message. Windows 8 and later support nested jobs, so this isn't expected.

This is recorded as ADR-0012, together with decision 2.

### 2. One release app per Windows session

Before it creates the engine, the runner takes a named mutex in the `Local\` namespace. If the mutex exists, it finds the first app's window by class and title, restores it if minimized, brings it to the front, and exits.

Two apps with one sidecar each would share one adb server. If the first app had started that server, closing it would end the mirrors of the second. Sharing one sidecar would need the port to be discoverable, which is out of scope.

The check is compiled in only for the `Release` configuration (a CMake definition), so `flutter run` works while a released app is open.

### 3. `AppConfig` decides who owns the sidecar

`AppConfig` gets an optional description of the sidecar to start: executable, leading arguments, and log folder. `main()` resolves it before `runApp` and overrides `appConfigProvider`:

- `DESCPY_API_URL` is set, or the build isn't a release build: today's URL, nothing to start.
- Otherwise: `<folder of the app>/sidecar/descpy-api.exe`, and a URL with a free port. The app finds the port by binding `127.0.0.1:0` and closing the socket again.

**The port stays the same for the life of the app**, also across restarts. The URL therefore never changes, so the API client and the device stream aren't rebuilt, and the existing reconnecting behavior works unchanged. A new port per start would reset the device list on every restart.

`flutter run --profile` starts nothing, like debug. `flutter run --release` has no `sidecar/` folder next to it, so it needs `DESCPY_API_URL`.

### 4. `SidecarProcess` runs the state machine, and a notifier exposes it

`lib/core/sidecar/` holds a plain Dart class that starts and watches the process, and `sidecarProvider`, a `Notifier` around it that kills the process on dispose.

| State | Meaning | Leaves when |
|---|---|---|
| `SidecarStarting` | First start, or a start after Retry | ready → running; exit, error or timeout → failed |
| `SidecarRunning` | Health answered. Always the state when the app starts nothing | process exits → restarting |
| `SidecarRestarting` | Stopped by itself; starting again | ready → running; no restarts left → failed |
| `SidecarFailed(reason)` | `filesMissing`, `couldNotStart` or `keptStopping` | Retry → starting |

Limits, as named constants:

- Ready within **30 seconds**, the limit that the release smoke test uses. A first start can be slow while antivirus software scans the files. After the limit, the process is killed.
- Up to **3 restarts** in a row, **1 second** apart. A restart that fails to become ready uses one up. The count starts over after the service has run for **1 minute**.
- A failed *first* start isn't repeated automatically: it is probably permanent, and the user should see the error soon.

"Ready" means that `SidecarApi.fetchHealth()` got any HTTP answer. Only `SidecarUnreachableException` means "not yet", and the next attempt follows after 250 ms. A short TCP connection comes first, because Windows takes two seconds to refuse an HTTP request to a port where nothing listens. Whether descpy is *healthy* stays the job of `healthProvider`.

An exit that belongs to an older process must not change the state, so each start has its own identity.

### 5. Readiness follows the sidecar state

- `healthProvider` watches `sidecarProvider`. While starting or restarting it stays loading, when failed it throws `SidecarUnreachableException`, and when running it asks the API. Riverpod keeps the previous value while it loads, so a restart doesn't look like a first start, and health is checked again after every restart.
- A new `isHealthyProvider` holds today's rule: the last check was healthy. The mode section and `DevicesSection` use it to decide what to show, so the list stays during a restart.
- `canMirrorProvider` becomes "healthy, and the sidecar is running". Actions keep using it, so they are disabled during a restart.
- `HealthShell` looks at the sidecar state first: "Starting…" and "Reconnecting…" are new `HealthStatusKind` values.
- `ServiceDownView` keeps its title and adds an explanation for `SidecarFailed`:

| Reason | Text |
|---|---|
| `filesMissing` | "Some of descpy's files are missing. Extract the whole download again, and keep its folders together." |
| `couldNotStart` | "It couldn't start. Try again. If that doesn't help, restart your computer." |
| `keptStopping` | "It stopped several times. Try again. If that doesn't help, restart descpy." |

- Retry in `ServiceDownView` starts the app's own sidecar again. If the process still runs but doesn't answer, Retry replaces it. Retry in the banner only checks health, as today.

### 6. The app writes the log from the process's output

The app reads stdout and stderr and appends the raw bytes to `<data folder>/logs/sidecar.log`. It adds its own lines with a time for start, ready, exit code, restart and timeout. This also catches output from before Python's logging works, such as a broken bundle. When the app starts, the old file becomes `sidecar.previous.log`, so there are never more than two.

The data folder is `DESCPY_DATA_DIR` or `%LOCALAPPDATA%\descpy`, the same as in the sidecar's `config.py`. If the file can't be written, the app goes on without it, but keeps reading the output: a full pipe would block the sidecar.

Python buffers stdout when it goes to a pipe, but its logging flushes after every line, so a crash loses nothing. A test in `descpy-api` kills a real sidecar and checks this. The sidecar itself needs no change.

*Alternative: the sidecar writes its own log file.* It would miss failures before logging is set up, which are the ones that matter most here.

### 7. Tests

- **Lifecycle** (`flutter test`): a small Dart program, `test/support/fake_sidecar.dart`, is compiled once with `dart compile exe` from the Flutter SDK. Arguments make it answer, never answer, exit at once, or exit later. Real processes cover what a mock would hide, as AGENTS.md asks for the sidecar. Limits are constructor parameters, so tests are fast.
- **UI**: widget tests override `sidecarProvider` with a fake notifier.
- **Job object and real layout**: only a release build has them, so `package_windows_release.py` starts the staged `descpy_app.exe` with a temporary data folder and an adb server port of its own, so that it can't end the mirrors of a developer. It reads the port from the log, checks health, ends only the app process, and checks that the ports of the service and the adb server stop answering. It does this once with a forced kill and once with a normal window close.

## Risks / Trade-offs

- [Everything the app starts ends with it, so a browser or Explorer window opened from the app later could close too] → Nothing opens one today. ADR-0012 tells later changes to start such programs outside the job.
- [Ending the adb server also affects other tools that began to use it] → adb starts its server again on the next command. Only a server that descpy started is affected.
- [Another program takes the port between choosing and using it, or during a restart] → The start fails and the error suggests restarting descpy, which picks a new port. Very unlikely.
- [Another local program could answer on the port] → Accepted until the per-launch token is added.
- [The log can contain device serials, from request lines] → It stays in the user's own data folder and holds at most two runs. The README says so before users share it.
- [A sidecar kill leaves its `adb track-devices` process until that process next writes, or until the app ends] → At most a few small processes, and the job ends them.
- [The app smoke test needs a desktop on the GitHub runner] → Run it locally first, then with `draft=true` after merging, as AGENTS.md asks. A failure blocks a release, not a merge.
- [A second launch from a different folder shows the older app that is already open] → Intended: both use the same data and adb server.

## Migration Plan

No data changes. The next release contains everything, and its notes no longer tell users to start the sidecar. A user who still starts `descpy-api.exe` by hand gets an unused second sidecar on port `8000`, which does no harm. To roll back, publish the previous version.

## Open Questions

- None block the work. ADR-0012 refines the orphan mitigation in ADR-0001 (no exit on stdin EOF on Windows) and doesn't replace it. macOS and Linux have no job objects and will need another mechanism.
