## MODIFIED Requirements

### Requirement: List attached devices
The API SHALL expose `GET /devices`. On success it SHALL respond `200` with a JSON object whose `devices` array has one entry per attached device, each with a non-empty `name`, the `serial`, a `state`, and a nullable `android_version` and `api_level`. The request SHALL NOT start mirroring or change anything on a device.

#### Scenario: One ready device
- **WHEN** a client calls `GET /devices` while one authorized phone named "Pixel 8" with serial `1A2B3C4D` and Android 14 is attached
- **THEN** the API responds `200` with `{"devices": [{"name": "Pixel 8", "serial": "1A2B3C4D", "state": "ready", "android_version": "14", "api_level": 34}]}`

#### Scenario: No devices
- **WHEN** a client calls `GET /devices` while no device is attached
- **THEN** the API responds `200` with `{"devices": []}`

#### Scenario: First request after startup
- **WHEN** the device connection service is not running yet and a client calls `GET /devices`
- **THEN** the service is started and the API responds `200` with the attached devices

## ADDED Requirements

### Requirement: Report the Android version of each device
For a ready device, `GET /devices` and `GET /devices/events` SHALL report the Android version as the device writes it in `android_version`, such as `"14"`, and its API level as an integer in `api_level`. Both SHALL be `null` for a device that isn't ready, and when they can't be read within two seconds. A version that can't be read SHALL NOT fail the request or change the device's `name` or `state`.

#### Scenario: Unauthorized device
- **WHEN** an unauthorized phone is attached
- **THEN** its `android_version` and `api_level` are `null`

#### Scenario: Version can't be read
- **WHEN** a ready phone named "Pixel 8" doesn't report its version in time
- **THEN** the API still responds `200` and lists it as "Pixel 8" and `ready`, with `null` for both values

#### Scenario: Device becomes ready
- **WHEN** a stream of device changes is open and the user allows USB debugging on a phone with Android 11
- **THEN** the client receives an event in which that phone is `ready` with `"android_version": "11"` and `"api_level": 30`
