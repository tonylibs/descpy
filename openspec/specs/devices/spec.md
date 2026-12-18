# devices Specification

## Purpose

Lets users and API clients see which Android devices are attached, whether each one can be mirrored and what to do when it can't, and choose the device to mirror.

## Requirements

### Requirement: List attached devices
The API SHALL expose `GET /devices`. On success it SHALL respond `200` with a JSON object whose `devices` array has one entry per attached device, each with a non-empty `name`, the `serial` and a `state`. The request SHALL NOT start mirroring or change anything on a device.

#### Scenario: One ready device
- **WHEN** a client calls `GET /devices` while one authorized phone named "Pixel 8" with serial `1A2B3C4D` is attached
- **THEN** the API responds `200` with `{"devices": [{"name": "Pixel 8", "serial": "1A2B3C4D", "state": "ready"}]}`

#### Scenario: No devices
- **WHEN** a client calls `GET /devices` while no device is attached
- **THEN** the API responds `200` with `{"devices": []}`

#### Scenario: First request after startup
- **WHEN** the device connection service is not running yet and a client calls `GET /devices`
- **THEN** the service is started and the API responds `200` with the attached devices

### Requirement: Report a simple device state
Each device's `state` SHALL be `ready` when it can be mirrored, `unauthorized` when the user still has to allow debugging on it, and `offline` in every other case.

#### Scenario: Debugging not allowed yet
- **WHEN** a phone is attached and is still waiting for the user to allow USB debugging
- **THEN** its `state` is `unauthorized`

#### Scenario: Not responding
- **WHEN** a device is known but doesn't respond
- **THEN** its `state` is `offline`

#### Scenario: Other mode
- **WHEN** a device is attached in a mode that can't be mirrored, such as recovery
- **THEN** its `state` is `offline`

### Requirement: Give each device a friendly name
A ready device's `name` SHALL be the name set on the device. When that can't be read in a short time, it SHALL be the model, and when the model isn't known either, the serial. A device that isn't ready SHALL be named by its model or serial. A name that can't be read SHALL NOT fail the request.

#### Scenario: Name set on the device
- **WHEN** a ready device has the model `SM_S911B` and is named "Galaxy S23" in its settings
- **THEN** its `name` is "Galaxy S23"

#### Scenario: No name available
- **WHEN** a ready device has the model `Pixel_8` and its own name is unset, can't be read or takes too long
- **THEN** its `name` is "Pixel 8"

#### Scenario: Unauthorized device
- **WHEN** an unauthorized device with serial `R5CT1234` reports no model
- **THEN** its `name` is `R5CT1234`

### Requirement: Report a failed device listing
If the device connection tool can't be found or started, `GET /devices` SHALL respond `503`. If it fails, exceeds its time limit or prints unrecognized output, it SHALL respond `502`. Both SHALL have a JSON `detail` message that doesn't contain raw tool output.

#### Scenario: Tool missing
- **WHEN** a client calls `GET /devices` and the tool can't be found
- **THEN** the API responds `503` with a `detail` message that says so

#### Scenario: Tool fails
- **WHEN** the tool exits with status `1` after printing `private output`
- **THEN** the API responds `502`, and the body doesn't contain `private output`

### Requirement: Keep device details from web pages
`GET /devices` SHALL respond `403` to a request that comes from a web page of another origin or that uses a host name other than `127.0.0.1` or `localhost`.

#### Scenario: Rebound host name
- **WHEN** a web page calls `GET /devices` through a host name that points to the local machine
- **THEN** the API responds `403`, and no device information is returned

### Requirement: Mirror a given device
`POST /poc/mirror` SHALL accept an optional JSON body with a device `serial`, and SHALL then mirror that device only. Without a body it SHALL behave as before. An empty serial, a serial with a NUL character or an unknown field SHALL be rejected with `422`, and nothing SHALL be started.

#### Scenario: Two devices attached
- **WHEN** two ready devices are attached and a client posts `{"serial": "1A2B3C4D"}`
- **THEN** the API responds `202`, and mirroring starts for the device with that serial

#### Scenario: Serial that looks like an option
- **WHEN** a client posts `{"serial": "--record=x.mp4"}`
- **THEN** the value is treated as a serial only, and nothing is recorded

### Requirement: Show devices in the app
When descpy is ready, the app SHALL list the devices by name with a state indicator. A ready device SHALL show its serial. An unauthorized device SHALL show "Allow USB debugging on your phone", and an offline one "Disconnected, reconnect the cable". The state SHALL be available to screen readers and SHALL NOT depend on color alone.

#### Scenario: Devices in each state
- **WHEN** a ready, an unauthorized and an offline device are attached
- **THEN** the app lists all three, with the serial under the ready one and the matching hint under each of the others

#### Scenario: Narrow window with large text
- **WHEN** devices with long names and serials are shown in a narrow window with text at twice the normal size
- **THEN** nothing overflows, and every action can still be activated

### Requirement: Show an empty state
When no device is attached, the app SHALL show "Plug in an Android phone with USB debugging on". It SHALL NOT show this text before the first list has loaded.

#### Scenario: No devices
- **WHEN** descpy is ready and no device is attached
- **THEN** the Devices section shows "Plug in an Android phone with USB debugging on"

### Requirement: Refresh devices on request
The Devices section SHALL have a refresh button that loads the list again. While loading, the current list SHALL stay visible and the button SHALL be disabled.

#### Scenario: Phone plugged in
- **WHEN** the app shows the empty state, and the user plugs in a phone and activates refresh
- **THEN** the phone appears in the list

### Requirement: Explain a failed device list in the app
When the list can't be loaded, the app SHALL show "Couldn't load devices. Refresh to try again." instead of the list, without raw error text, and SHALL check health again.

#### Scenario: Listing fails while healthy
- **WHEN** a refresh fails and the new health check still reports healthy
- **THEN** the message replaces the old list, and refresh can be activated again

#### Scenario: Service stopped
- **WHEN** the service has stopped and the user activates refresh
- **THEN** the app shows the "descpy service isn't running" view

### Requirement: Wait for readiness before listing
While descpy isn't ready, the app SHALL keep the Devices section visible with refresh disabled, and SHALL NOT list devices. Once descpy becomes ready, it SHALL load the devices without further action.

#### Scenario: Problem fixed
- **WHEN** descpy is unhealthy, and the user fixes the problem and activates Retry
- **THEN** the devices are loaded and listed

### Requirement: Select a ready device
The user SHALL be able to select one ready device at a time, by pointer or keyboard. The selection SHALL be visible and available to screen readers. Devices that aren't ready SHALL NOT be selectable.

#### Scenario: Select another device
- **WHEN** one ready device is selected and the user selects another
- **THEN** only the second device is selected

#### Scenario: Not ready
- **WHEN** the user activates the row of an unauthorized or offline device
- **THEN** the selection doesn't change

#### Scenario: Selected device unplugged
- **WHEN** the selected device is missing or not ready after a refresh
- **THEN** no device is selected

### Requirement: Mirror a device from the list
Each ready device SHALL have a Mirror button that mirrors that device, and other devices SHALL have none. The result of the launch SHALL be shown with the device it belongs to, and that button SHALL be disabled while the launch is in progress.

#### Scenario: Mirror one of two devices
- **WHEN** two ready devices are listed and the user activates Mirror on the second
- **THEN** mirroring starts for the second device, and only its row shows the result
