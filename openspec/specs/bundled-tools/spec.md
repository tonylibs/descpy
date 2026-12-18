# bundled-tools Specification

## Purpose

Lets API clients find out which external binaries the sidecar runs (scrcpy now, adb later), where they were found, and which version they are, so clients can check the sidecar's tooling before using it.

## Requirements

### Requirement: Report scrcpy version
The API SHALL expose `GET /scrcpy/version`. On success it SHALL respond `200` with a JSON body containing `version` (the version string scrcpy reports for itself, e.g. `"5.0"`) and `path` (the absolute path of the scrcpy binary that was run). The request SHALL NOT start mirroring, open a window, or require a connected device.

#### Scenario: scrcpy available
- **WHEN** a client calls `GET /scrcpy/version` and the resolved scrcpy binary reports `scrcpy 5.0 <https://github.com/Genymobile/scrcpy>` as the first line of its version output
- **THEN** the API responds `200` with `{"version": "5.0", "path": "<absolute path of that binary>"}`

#### Scenario: No device connected
- **WHEN** a client calls `GET /scrcpy/version` while no Android device is attached
- **THEN** the API still responds `200` with the version, and no scrcpy window opens

### Requirement: Resolve the scrcpy binary from the tools manifest
When a tools manifest is configured, the sidecar SHALL run the scrcpy binary that the manifest names. A relative path in the manifest SHALL be resolved against the manifest file's directory.

#### Scenario: Manifest configured
- **WHEN** a tools manifest is configured and names a scrcpy binary that exists
- **THEN** `GET /scrcpy/version` runs that binary and returns its absolute path in `path`, even if a different scrcpy is on the `PATH`

#### Scenario: Relative manifest path
- **WHEN** the manifest names scrcpy as `scrcpy/scrcpy.exe` and the manifest file is in `C:/app/tools/`
- **THEN** the binary run is `C:/app/tools/scrcpy/scrcpy.exe`

### Requirement: Fall back to the PATH when no manifest is configured
When no tools manifest is configured, the sidecar SHALL resolve scrcpy by searching the `PATH`.

#### Scenario: Development machine without a manifest
- **WHEN** no tools manifest is configured and `scrcpy` is on the `PATH`
- **THEN** `GET /scrcpy/version` runs the `PATH` scrcpy and returns its absolute path in `path`

### Requirement: Report a missing scrcpy binary as unavailable
If the scrcpy binary cannot be found or cannot be started, the API SHALL respond `503` with a JSON `detail` message that says scrcpy is unavailable. A configured but unreadable or invalid manifest SHALL also produce `503`.

#### Scenario: scrcpy not installed
- **WHEN** no manifest is configured and `scrcpy` is not on the `PATH`
- **THEN** the API responds `503` with a `detail` message stating the scrcpy binary was not found

#### Scenario: Manifest points to a missing file
- **WHEN** the manifest names a scrcpy path that does not exist
- **THEN** the API responds `503` and does not fall back to the `PATH`

#### Scenario: Manifest is invalid
- **WHEN** the configured manifest file is missing, is not valid JSON, or has no scrcpy entry
- **THEN** the API responds `503` with a `detail` message that names the manifest problem

### Requirement: Report a failing scrcpy run as a bad upstream response
If scrcpy starts but exits with a non-zero status, does not finish within a time limit, or prints output whose first line does not match `scrcpy <version>`, the API SHALL respond `502` with a JSON `detail` message. The sidecar SHALL NOT leave the scrcpy process running after a timeout.

#### Scenario: Non-zero exit
- **WHEN** the scrcpy binary exits with status `1` for `--version`
- **THEN** the API responds `502` with a `detail` message that includes the exit status

#### Scenario: Unrecognized output
- **WHEN** the binary exits `0` but its first output line is `hello`
- **THEN** the API responds `502` with a `detail` message stating the version output could not be parsed

#### Scenario: Hung binary
- **WHEN** the binary does not exit within the time limit
- **THEN** the API responds `502`, and the process is killed

### Requirement: Resolve adb from the same source as scrcpy
The sidecar SHALL locate adb by the same rules as scrcpy: from the tools manifest when one is configured, without falling back to the `PATH`, and from the `PATH` otherwise.

#### Scenario: Manifest configured
- **WHEN** the manifest names adb as `scrcpy/adb.exe` and the manifest file is in `C:/app/tools/`
- **THEN** the sidecar runs `C:/app/tools/scrcpy/adb.exe`, even if a different adb is on the `PATH`

#### Scenario: Manifest without adb
- **WHEN** the configured manifest names scrcpy but not adb
- **THEN** adb is reported as unavailable, even if an adb is on the `PATH`

### Requirement: Use one adb for all tools
When the sidecar starts scrcpy, it SHALL make scrcpy use the same adb binary as the sidecar, so that listing devices doesn't interrupt a running mirror.

#### Scenario: Different adb versions installed
- **WHEN** the manifest's adb and the one scrcpy would find by itself are different versions, and a device is being mirrored
- **THEN** scrcpy runs with the manifest's adb, and listing devices doesn't end the mirror
