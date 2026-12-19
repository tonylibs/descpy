# Spec Delta

## MODIFIED Requirements

### Requirement: Report overall health
The API SHALL expose `GET /health`. Whenever the check completes, it SHALL respond `200` with a JSON body containing the boolean `healthy` and the fields `reason` and `hint`. descpy is healthy when the mirroring tool and the device connection tool can both be located, started and identified. The request SHALL NOT start mirroring, open a window, or require a connected device.

#### Scenario: Ready to mirror
- **WHEN** a client calls `GET /health` and both tools report their version
- **THEN** the API responds `200` with `{"healthy": true, "reason": null, "hint": null}`

#### Scenario: No device connected
- **WHEN** a client calls `GET /health` while no Android device is attached and both tools work
- **THEN** the API responds `200` with `healthy` set to `true`

### Requirement: Explain an unhealthy state
When descpy is unhealthy, `GET /health` SHALL still respond `200`, with `healthy` set to `false`, a non-empty `reason` that says what is wrong, and a non-empty `hint` that says what the user can do.

#### Scenario: Component missing
- **WHEN** the mirroring tool or the device connection tool can't be found or started, or the configured tools manifest is invalid
- **THEN** `reason` is "A required component is missing or damaged." and `hint` is "Reinstall descpy, then try again."

#### Scenario: Component not working
- **WHEN** the mirroring tool or the device connection tool starts but fails, exceeds its time limit, or prints unrecognized output
- **THEN** `reason` is "A required component isn't working." and `hint` is "Try again. If that doesn't help, reinstall descpy."
