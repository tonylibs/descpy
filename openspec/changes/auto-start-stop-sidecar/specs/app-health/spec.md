## MODIFIED Requirements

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
