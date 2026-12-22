# app-health Specification

## Purpose

Tells users and API clients whether descpy is ready to mirror and, when it isn't, what to do about it, without exposing the internal tools it depends on.

## Requirements

### Requirement: Report overall health
The API SHALL expose `GET /health`. Whenever the check completes, it SHALL respond `200` with a JSON body containing the boolean `healthy` and the fields `reason` and `hint`. descpy is healthy when the mirroring tool and the device connection tool can both be located, started and identified, and its storage can be opened and written. The check SHALL create or upgrade the storage if needed. The request SHALL NOT start mirroring, open a window, or require a connected device.

#### Scenario: Ready to mirror
- **WHEN** a client calls `GET /health` and both tools report their version and storage works
- **THEN** the API responds `200` with `{"healthy": true, "reason": null, "hint": null}`

#### Scenario: No device connected
- **WHEN** a client calls `GET /health` while no Android device is attached, both tools work and storage works
- **THEN** the API responds `200` with `healthy` set to `true`

### Requirement: Explain an unhealthy state
When descpy is unhealthy, `GET /health` SHALL still respond `200`, with `healthy` set to `false`, a non-empty `reason` that says what is wrong, and a non-empty `hint` that says what the user can do.

#### Scenario: Component missing
- **WHEN** the mirroring tool or the device connection tool can't be found or started, or the configured tools manifest is invalid
- **THEN** `reason` is "A required component is missing or damaged." and `hint` is "Reinstall descpy, then try again."

#### Scenario: Component not working
- **WHEN** the mirroring tool or the device connection tool starts but fails, exceeds its time limit, or prints unrecognized output
- **THEN** `reason` is "A required component isn't working." and `hint` is "Try again. If that doesn't help, reinstall descpy."

#### Scenario: Storage not working
- **WHEN** both tools work, but storage can't be created, opened, upgraded or written
- **THEN** `reason` is "descpy can't open its saved data." and `hint` is "Make sure that your disk isn't full, then try again. If that doesn't help, install the latest version of descpy."

#### Scenario: A tool and storage don't work
- **WHEN** a tool is missing or not working, and storage isn't working either
- **THEN** `reason` and `hint` are about the tool

### Requirement: Keep internal details out of the health response
The `GET /health` response SHALL NOT contain the names of internal tools, file paths, exit codes or tool output, in either field names or values.

#### Scenario: Failing tool prints output
- **WHEN** the mirroring tool exits with status `9` after printing `private output`
- **THEN** the response contains none of `scrcpy`, `adb`, the tool's path, the exit status or `private output`

#### Scenario: Damaged database
- **WHEN** the database file is damaged
- **THEN** the response contains none of `sqlite`, `database`, the file's path or the database error

### Requirement: Log the cause of an unhealthy state
When a health check finds a problem, the sidecar SHALL log a warning that names the failing tool, or storage, and the technical cause. A healthy check SHALL NOT log a warning.

#### Scenario: Tool missing
- **WHEN** `GET /health` reports unhealthy because the mirroring tool was not found
- **THEN** the sidecar log contains a warning that names the tool and says it was not found

#### Scenario: Storage fails
- **WHEN** `GET /health` reports unhealthy because storage can't be opened
- **THEN** the sidecar log contains a warning with the technical cause

### Requirement: Show readiness in the app header
The app SHALL check health when it starts, or as soon as a service that it starts itself answers, and show the result as a text status next to the app name. While the app starts its service, the status SHALL be "Starting…". While it restarts a service that stopped, the status SHALL be "Reconnecting…", and the page SHALL keep its content. Session actions SHALL be disabled in both cases. The status SHALL be readable without relying on color.

#### Scenario: Healthy
- **WHEN** the health check reports healthy
- **THEN** the header shows "Ready", no banner is shown, and session actions are enabled

#### Scenario: First check in progress
- **WHEN** the app has started, a service that it starts itself has answered, and the first check has not finished
- **THEN** the header shows "Checking…", no banner is shown, and session actions are disabled

#### Scenario: Service starting
- **WHEN** the app has started its service, and the service doesn't answer yet
- **THEN** the header shows "Starting…", no banner or error is shown, and session actions are disabled

#### Scenario: Service restarting
- **WHEN** the header shows "Ready", and the service that the app started stops
- **THEN** the header shows "Reconnecting…", the page keeps its devices and options, and session actions are disabled until the service is back

### Requirement: Explain problems and block session actions in the app
When descpy is unhealthy, the app SHALL show the status "Issue" and a banner with the title "Can't mirror devices", the reason, the hint and a Retry button. Session actions SHALL be disabled, and the rest of the page SHALL stay visible.

#### Scenario: Unhealthy
- **WHEN** the health check reports unhealthy with a reason and a hint
- **THEN** the header shows "Issue", the banner shows that reason and hint with a Retry button, and session actions are disabled

#### Scenario: Narrow window with large text
- **WHEN** the banner is shown in a narrow window with text at twice the normal size
- **THEN** the whole message can be read and Retry can be activated

### Requirement: Handle an unusable health answer
When the service answers the health check with an error or an unexpected body, the app SHALL treat descpy as unhealthy and show a general reason and hint. It SHALL NOT show the status code or the raw error.

#### Scenario: Service error
- **WHEN** the health check is answered with HTTP `500`
- **THEN** the banner shows "descpy couldn't check its setup." and "Try again. If that doesn't help, restart descpy.", and session actions are disabled

### Requirement: Show when the service is down
When the service can't be reached or doesn't answer in time, and the app isn't starting or restarting it, the app SHALL replace the page content with the message "descpy service isn't running" and a Retry button. The header SHALL show the app name without a status. If the app failed to start or restart its own service, it SHALL also say what happened and what the user can do. It SHALL NOT show file names, exit codes, or the names of internal tools.

#### Scenario: Service not running
- **WHEN** the app starts while the service is not running, and the app doesn't start it itself
- **THEN** the app shows "descpy service isn't running" and Retry, with no banner and no session actions

#### Scenario: Files missing
- **WHEN** the app can't find its service
- **THEN** the view also shows "Some of descpy's files are missing. Extract the whole download again, and keep its folders together."

#### Scenario: Start failed
- **WHEN** the app's service can't be started, exits during the start, or exceeds the time limit
- **THEN** the view also shows "It couldn't start. Try again. If that doesn't help, restart your computer."

#### Scenario: Service kept stopping
- **WHEN** the app gave up restarting its service
- **THEN** the view also shows "It stopped several times. Try again. If that doesn't help, restart descpy."

#### Scenario: Narrow window with large text
- **WHEN** an explanation is shown in a narrow window with text at twice the normal size
- **THEN** the whole message can be read and Retry can be activated

### Requirement: Check again on request
Activating Retry SHALL run the health check again and update the app to match the result. While the check runs, the current view SHALL stay visible and Retry SHALL be disabled. When the service is down and the app starts it itself, Retry SHALL start it again first, and the app SHALL show the page with "Starting…" until it answers.

#### Scenario: Problem fixed
- **WHEN** the user fixes the problem and activates Retry
- **THEN** the banner or service-down view disappears, the header shows "Ready", and session actions are enabled

#### Scenario: Problem remains
- **WHEN** the user activates Retry and the problem is still there
- **THEN** the same view stays or comes back, and Retry can be activated again

#### Scenario: Start the service again
- **WHEN** the app shows that its own service couldn't start, and the user activates Retry
- **THEN** the header shows "Starting…" until the service answers or fails again

### Requirement: Check again after a failed session action
When a session action fails, the app SHALL run the health check again, so that the readiness shown matches the current state. If the app is restarting its own service, the check SHALL wait until the service answers.

#### Scenario: Service stopped after startup
- **WHEN** the header shows "Ready", a service that the app doesn't start itself stops, and the user activates a session action
- **THEN** the app shows the "descpy service isn't running" view

#### Scenario: Own service stopped during an action
- **WHEN** the app's own service stops while a session action runs
- **THEN** the action fails, the header shows "Reconnecting…", and health is checked once the service is back

#### Scenario: Action fails while healthy
- **WHEN** a session action fails and the new check still reports healthy
- **THEN** the header still shows "Ready", and the error of the failed action stays visible
