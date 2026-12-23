## ADDED Requirements

### Requirement: Centralize the connection to adb's server

One client in `infrastructure/adb/` SHALL own connecting to adb's server, its message format, time limits, and the translation of its failures into sanitized domain tool errors. Adapters SHALL keep the parsing of what a service returns. The client SHALL start the server only through `ProcessRunner` with the resolved adb, and SHALL use the port that adb itself uses, on the local machine only. Domain, application and API code SHALL NOT know about the connection.

#### Scenario: Server isn't running
- **GIVEN** no adb server is running
- **WHEN** an adapter asks for something
- **THEN** the resolved adb is started once to start the server, and the adapter gets its answer

#### Scenario: Other server port
- **GIVEN** `ANDROID_ADB_SERVER_PORT` names another port
- **WHEN** the sidecar lists devices and starts scrcpy
- **THEN** both use the server on that port

#### Scenario: Server refuses a request
- **WHEN** the server answers with a failure whose message contains a serial
- **THEN** the adapter gets a domain error whose text contains neither the serial nor the message

#### Scenario: Shell command fails on the phone
- **GIVEN** a phone that reports exit statuses
- **WHEN** a command ends with status 7 after printing output
- **THEN** the adapter gets a domain error instead of the output
