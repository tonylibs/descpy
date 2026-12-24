## MODIFIED Requirements

### Requirement: Report a failed device listing
If the device connection tool can't be found or started, `GET /devices` SHALL respond `503`. If the tool or its service fails, exceeds its time limit or gives an unrecognized answer, it SHALL respond `502`. Both SHALL have a JSON `detail` message that doesn't contain raw tool output. If the service isn't running any more, the request SHALL start it again instead of failing.

#### Scenario: Tool missing
- **WHEN** a client calls `GET /devices` and the tool can't be found
- **THEN** the API responds `503` with a `detail` message that says so

#### Scenario: Tool missing while its service runs
- **WHEN** a client calls `GET /devices`, the tool can't be found, and its service is running
- **THEN** the API responds `503` with a `detail` message that says so

#### Scenario: Tool fails
- **WHEN** the service isn't running, and the tool exits with status `1` after printing `private output`
- **THEN** the API responds `502`, and the body doesn't contain `private output`

#### Scenario: Unrecognized answer
- **WHEN** the service answers with `private output` instead of a device list
- **THEN** the API responds `502`, and the body doesn't contain `private output`

#### Scenario: Service stopped between two requests
- **WHEN** a client has listed devices, the service stops, and the client calls `GET /devices` again
- **THEN** the service is started and the API responds `200` with the attached devices

### Requirement: Release device streams
When a client leaves, the sidecar SHALL stop everything it started for that client's stream. The device connection service SHALL keep running. An open stream SHALL NOT keep the sidecar from shutting down.

#### Scenario: Client leaves
- **WHEN** a client closes its connection to the stream
- **THEN** device tracking for it ends, with every process and connection that was opened for it, and the device connection service still runs

#### Scenario: Shut down with the app open
- **WHEN** the sidecar is asked to stop while a stream is open
- **THEN** the stream ends and the sidecar stops within a few seconds
