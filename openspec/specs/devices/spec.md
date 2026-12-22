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
The Devices section SHALL have a refresh button that loads the list again, as a fallback to the automatic updates. While loading, the current list SHALL stay visible and the button SHALL be disabled. The button SHALL stay available while the app is reconnecting.

#### Scenario: Phone plugged in
- **WHEN** the app shows an outdated list and the user activates refresh
- **THEN** the current devices are shown

#### Scenario: Updates continue after a refresh
- **WHEN** the user activates refresh and later plugs in a phone
- **THEN** the phone appears without another refresh

### Requirement: Explain a failed device list in the app
When the service can't list the devices, the app SHALL show "Couldn't load devices. Refresh to try again." instead of the list, without raw error text, and SHALL check health again. While descpy stays ready, the app SHALL also keep trying by itself.

#### Scenario: Listing fails while healthy
- **WHEN** listing fails and the new health check still reports healthy
- **THEN** the message replaces the old list, and refresh can be activated

#### Scenario: Listing works again
- **WHEN** the message is shown and listing starts to work again
- **THEN** the devices are listed without user action

#### Scenario: Service stopped
- **WHEN** the service has stopped, the app isn't restarting it, and the user activates refresh
- **THEN** the app shows the "descpy service isn't running" view

#### Scenario: Refresh during a restart
- **WHEN** the app is restarting its service and the user activates refresh
- **THEN** the devices are listed without further action once the service is back

### Requirement: Wait for readiness before listing
While descpy isn't ready, the app SHALL keep the Devices section visible with refresh disabled, and SHALL NOT list devices. Once descpy becomes ready, it SHALL load the devices without further action.

#### Scenario: Problem fixed
- **WHEN** descpy is unhealthy, and the user fixes the problem and activates Retry
- **THEN** the devices are loaded and listed

### Requirement: Select a ready device
The user SHALL be able to select one ready device at a time, by pointer or keyboard. The selection SHALL be visible and available to screen readers. Devices that aren't ready SHALL NOT be selectable. When the selected device is no longer listed as ready, the selection SHALL be cleared, and it SHALL NOT return with the device.

#### Scenario: Select another device
- **WHEN** one ready device is selected and the user selects another
- **THEN** only the second device is selected

#### Scenario: Not ready
- **WHEN** the user activates the row of an unauthorized or offline device
- **THEN** the selection doesn't change

#### Scenario: Selected device unplugged
- **WHEN** the selected device is unplugged or is no longer ready
- **THEN** no device is selected

#### Scenario: Selected device plugged in again
- **WHEN** the selected device is unplugged and then plugged in again
- **THEN** it is listed, but not selected

#### Scenario: Reconnecting
- **WHEN** updates stop and the selected device is still ready once they are back
- **THEN** it stays selected the whole time

### Requirement: Stream device changes
The API SHALL expose `GET /devices/events` as a stream of server-sent events. The first event SHALL be the current device list, and another event SHALL follow within about a second whenever the list changes. The data of each event SHALL be the complete list, in the format of `GET /devices`. An event SHALL NOT repeat the list of the event before it.

#### Scenario: Open the stream
- **WHEN** a client opens the stream while one ready phone is attached
- **THEN** it receives one event with that phone, and no other event while nothing changes

#### Scenario: Phone plugged in and unplugged
- **WHEN** the stream is open, and a phone is plugged in and later unplugged
- **THEN** the client receives an event that contains the phone, and later one that doesn't

#### Scenario: Debugging allowed
- **WHEN** the stream is open and the user allows USB debugging on an unauthorized phone
- **THEN** the client receives an event in which that phone's `state` is `ready`

#### Scenario: Very short state
- **WHEN** a phone is reported as offline for a few hundredths of a second while it connects
- **THEN** the client receives no event with that state

### Requirement: Keep idle streams recognizable
While nothing changes, the stream SHALL still send a comment at least every 20 seconds, so that a client can tell an idle stream from a dead one.

#### Scenario: Nothing changes for a minute
- **WHEN** a stream is open for a minute and no device changes
- **THEN** the client receives comments, but no further event

### Requirement: Report a failed device stream
If the devices can't be listed when the stream is opened, `GET /devices/events` SHALL respond `503` or `502` by the same rules as `GET /devices`, and not start a stream. If device tracking fails later, the stream SHALL end, and a new request SHALL start tracking again.

#### Scenario: Tool missing
- **WHEN** a client opens the stream and the device connection tool can't be found
- **THEN** the API responds `503` with a `detail` message that says so

#### Scenario: Device connection service restarted
- **WHEN** the device connection service stops while a stream is open
- **THEN** the stream ends, and a client that opens a new one receives the current list

### Requirement: Keep the device stream from web pages
`GET /devices/events` SHALL reject requests from web pages with `403`, by the same rules as `GET /devices`.

#### Scenario: Rebound host name
- **WHEN** a web page opens the stream through a host name that points to the local machine
- **THEN** the API responds `403`, and no device information is returned

### Requirement: Release device streams
When a client leaves, the sidecar SHALL stop everything it started for that client's stream. An open stream SHALL NOT keep the sidecar from shutting down.

#### Scenario: Client leaves
- **WHEN** a client closes its connection to the stream
- **THEN** the process that tracks devices for it ends

#### Scenario: Shut down with the app open
- **WHEN** the sidecar is asked to stop while a stream is open
- **THEN** the stream ends and the sidecar stops within a few seconds

### Requirement: List devices in a fixed order
`GET /devices` and `GET /devices/events` SHALL list devices by serial, so that a device keeps its place relative to the others when its name or state changes.

#### Scenario: Device becomes ready
- **WHEN** the second of three devices changes from `unauthorized` to `ready`
- **THEN** it is still the second in the list

### Requirement: Update the app's device list by itself
While descpy is ready, the app SHALL add, remove and update device rows as devices change, without user action. Rows that didn't change SHALL stay visible and keep their order and selection.

#### Scenario: Phone plugged in
- **WHEN** the app shows one phone and the user plugs in another
- **THEN** the second phone appears with its state, and the first row doesn't change

#### Scenario: Debugging allowed
- **WHEN** the user allows USB debugging on a listed phone
- **THEN** its row changes in place to ready and can be selected

#### Scenario: Last phone unplugged
- **WHEN** the only listed phone is unplugged
- **THEN** the app shows "Plug in an Android phone with USB debugging on"

### Requirement: Reconnect when updates stop
If device updates stop after a list was shown, the app SHALL keep that list, show "Reconnecting…" near the section title, and try to reconnect about every second. This SHALL also apply while the app restarts its own service. A connection that sends nothing for 45 seconds SHALL count as stopped. Once a new list arrives, the app SHALL show it and remove the hint. The hint SHALL be announced to screen readers.

#### Scenario: Service restarted
- **WHEN** the service stops and starts again while the app shows a list
- **THEN** the list stays with "Reconnecting…" next to the title, and the hint disappears once updates are back

#### Scenario: Selection during a restart
- **WHEN** a device is selected, and the app's own service stops and is restarted while the device stays attached
- **THEN** the device stays selected the whole time

#### Scenario: Phone unplugged in the meantime
- **WHEN** a listed phone is unplugged while the app is reconnecting
- **THEN** the phone disappears from the list once updates are back

#### Scenario: Service stays down
- **WHEN** the service doesn't come back, the app isn't restarting it, and the user activates refresh
- **THEN** the app shows the "descpy service isn't running" view

#### Scenario: App gives up restarting
- **WHEN** the app gives up restarting its own service
- **THEN** the "descpy service isn't running" view replaces the list without user action

### Requirement: List active displays of a device
The API SHALL expose `GET /devices/{serial}/displays`, protected from web pages (`403`). On success it SHALL respond `200` with `displays` sorted by ascending `id` (main screen `0` first), each having an integer `id` and a nullable `size` string, without opening a window. It SHALL respond `503` if scrcpy or adb is unavailable, or `502` on listing failure, timeout, or empty output, without raw tool output in `detail`.

#### Scenario: Two displays
- **GIVEN** a device has its main screen (`id: 0`, `size: "1080x2400"`) and a second display (`id: 2`, `size: "1280x720"`)
- **WHEN** a client calls `GET /devices/1A2B3C4D/displays`
- **THEN** the API responds `200` with `{"displays": [{"id": 0, "size": "1080x2400"}, {"id": 2, "size": "1280x720"}]}`

#### Scenario: Unknown display size
- **GIVEN** a device reports display `0` with unknown size
- **WHEN** a client calls `GET /devices/1A2B3C4D/displays`
- **THEN** the API responds `200` with `{"displays": [{"id": 0, "size": null}]}`

#### Scenario: Device not attached
- **WHEN** a client calls `GET /devices/MISSING/displays`
- **THEN** the API responds `502` with a `detail` message containing no tool output

#### Scenario: Tool missing
- **WHEN** a client calls `GET /devices/1A2B3C4D/displays` and scrcpy or adb cannot be found
- **THEN** the API responds `503` with a `detail` message that says so

#### Scenario: Web page requests displays
- **WHEN** a web page from another origin calls `GET /devices/1A2B3C4D/displays`
- **THEN** the API responds `403`
