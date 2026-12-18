# Spec Delta

## ADDED Requirements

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
While descpy is ready, the app SHALL add, remove and update device rows as devices change, without user action. Rows that didn't change SHALL stay visible and keep their order, selection and launch result.

#### Scenario: Phone plugged in
- **WHEN** the app shows one phone and the user plugs in another
- **THEN** the second phone appears with its state, and the first row doesn't change

#### Scenario: Debugging allowed
- **WHEN** the user allows USB debugging on a listed phone
- **THEN** its row changes in place to ready and gets a Mirror button

#### Scenario: Last phone unplugged
- **WHEN** the only listed phone is unplugged
- **THEN** the app shows "Plug in an Android phone with USB debugging on"

### Requirement: Reconnect when updates stop
If device updates stop after a list was shown, the app SHALL keep that list, show "Reconnecting…" near the section title, and try to reconnect about every second. A connection that sends nothing for 45 seconds SHALL count as stopped. Once a new list arrives, the app SHALL show it and remove the hint. The hint SHALL be announced to screen readers.

#### Scenario: Service restarted
- **WHEN** the service stops and starts again while the app shows a list
- **THEN** the list stays with "Reconnecting…" next to the title, and the hint disappears once updates are back

#### Scenario: Phone unplugged in the meantime
- **WHEN** a listed phone is unplugged while the app is reconnecting
- **THEN** the phone disappears from the list once updates are back

#### Scenario: Service stays down
- **WHEN** the service doesn't come back and the user activates refresh
- **THEN** the app shows the "descpy service isn't running" view

## MODIFIED Requirements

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
- **WHEN** the service has stopped and the user activates refresh
- **THEN** the app shows the "descpy service isn't running" view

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
