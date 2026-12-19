## MODIFIED Requirements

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
