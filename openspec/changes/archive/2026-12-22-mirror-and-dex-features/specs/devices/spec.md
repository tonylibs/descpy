## ADDED Requirements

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

## MODIFIED Requirements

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

## REMOVED Requirements

### Requirement: Mirror a given device
**Reason**: `POST /poc/mirror` was temporary. Dedicated Mirror and Dex endpoints with typed settings replace it.

**Migration**: Use `POST /mirror/run` with the device's `serial` and optional Mirror settings. The serial is now required.

### Requirement: Mirror a device from the list
**Reason**: Mirror and Dex are separate built-in modes with their own options, so a Mirror button on each device row no longer fits.

**Migration**: Select the device and use Run. With a single ready device, no selection is needed.
