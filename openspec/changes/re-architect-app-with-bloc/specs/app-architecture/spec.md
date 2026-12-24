## ADDED Requirements

### Requirement: Organize code into layers

The app SHALL divide `core/` and each feature into `domain` (entities, rules, failures and repository interfaces), `application` (rules that combine repositories or that several blocs need), `data` (sidecar access and processes) and `presentation` (blocs, cubits and widgets). A layer with nothing in it SHALL be left out. An action that only forwards one call SHALL NOT need a class in the application layer.

#### Scenario: Rules are tested alone
- **GIVEN** no widgets, HTTP client or running sidecar
- **WHEN** a test creates an application service with a fake repository
- **THEN** its rules, such as reconnecting after a lost connection, can be tested completely

### Requirement: Keep dependencies between layers inward

Domain SHALL import only domain code, `equatable`, and Dart core libraries that do no input or output. Application SHALL import only domain in addition. Data and presentation SHALL NOT import each other. Domain and application SHALL NOT import Flutter. Only the dependency definitions and the files directly in `lib/` SHALL know every layer.

#### Scenario: An outward import is added
- **WHEN** a developer imports the HTTP client into a domain file, or a data class into a widget
- **THEN** the automated architecture check fails and names the file and the import

### Requirement: Keep entities free of JSON and labels

Domain entities SHALL NOT parse or produce JSON, and SHALL NOT hold text for controls. The data layer SHALL translate between entities and the sidecar's JSON, and SHALL turn an unreadable answer into a `SidecarException`. The presentation layer SHALL provide labels.

#### Scenario: Settings are sent and read
- **GIVEN** Mirror settings with every field changed from its default
- **WHEN** the data layer sends them, and reads the same values from the sidecar's answer
- **THEN** the request has the same JSON as before the migration, and the read settings equal the sent ones

#### Scenario: The sidecar answers with an unknown value
- **WHEN** the sidecar's answer names a quality that the app doesn't know
- **THEN** the repository fails with a `SidecarResponseException`, as before the migration

### Requirement: Let each feature declare the data it needs

Each feature SHALL declare a repository interface with only the calls that it makes, and implement it in its own data layer on the shared HTTP client. Features SHALL NOT import each other, and `core/` SHALL NOT import a feature.

#### Scenario: A feature gets a new call
- **WHEN** a contributor adds a sidecar call to one feature
- **THEN** only that feature, the wiring and the fake used in tests change

#### Scenario: A feature imports another
- **WHEN** a developer imports a file of the Mirror feature into the Dex feature
- **THEN** the automated architecture check fails and names the file and the import

### Requirement: Keep app state in blocs and cubits

The app SHALL hold state that outlives one widget in a Bloc or a Cubit. Widgets SHALL read that state and send events or call cubit methods, and SHALL NOT call a repository or an application service. State that only one widget needs, such as the text of a search field, MAY stay in that widget. Blocs and cubits SHALL NOT import widgets.

#### Scenario: A bloc is tested without widgets
- **GIVEN** a fake repository and no running app
- **WHEN** a test creates a feature's bloc and sends it an event
- **THEN** the test can observe every resulting state without building a widget

#### Scenario: A widget calls a repository
- **WHEN** a developer imports a repository interface into a widget
- **THEN** the automated architecture check fails and names the file and the import

### Requirement: Keep blocs independent of each other

A bloc or cubit SHALL NOT import, receive or subscribe to another bloc or cubit. State that several of them need SHALL come from an application service that offers the current value and every later change.

#### Scenario: Several features follow the same devices
- **GIVEN** Mirror is open and one device is ready
- **WHEN** the user selects another ready device
- **THEN** the Mirror bloc learns the new target device from the shared service, without a reference to the bloc of the device list

#### Scenario: A subscriber arrives late
- **GIVEN** a service already holds a device list
- **WHEN** a bloc subscribes to it
- **THEN** the bloc receives the current list first and then every later change, without a gap

#### Scenario: One bloc imports another
- **WHEN** a developer imports a bloc into another bloc
- **THEN** the automated architecture check fails and names the file and the import

### Requirement: Limit Riverpod to dependency injection

Riverpod SHALL only create, replace and dispose long-lived dependencies: the configuration, the HTTP client, the sidecar, the repositories and the application services. It SHALL NOT hold app state or load data. Only the dependency definitions, the place that creates the blocs and `main.dart` SHALL import it. All other classes SHALL receive their dependencies through their constructors.

#### Scenario: A test replaces the sidecar
- **GIVEN** a widget test that replaces the repositories with one fake
- **WHEN** the whole app runs in that test
- **THEN** every service and bloc uses the fake, and no network request is made

#### Scenario: A provider holds state
- **WHEN** a developer adds a Riverpod notifier, or a future or stream provider
- **THEN** the automated architecture check fails and names the file

### Requirement: Ignore outdated results

The app SHALL drop the result of a load or launch when it no longer belongs to what is shown: after the user left the mode, chose another device, or started the same load again, and after descpy stopped being ready. A dropped result SHALL NOT change the shown state or trigger a health check.

#### Scenario: The device changes during a launch
- **GIVEN** a launch on the first device hasn't finished
- **WHEN** the user selects a second device and the first launch then fails
- **THEN** no failure is shown for the second device, and it can be launched on at once

#### Scenario: A list is refreshed twice
- **GIVEN** a refresh of a list hasn't finished
- **WHEN** a newer refresh finishes first and the older one finishes later
- **THEN** the result of the newer refresh stays shown

#### Scenario: The app closes during a load
- **GIVEN** a load hasn't finished
- **WHEN** its bloc is closed and the load then finishes
- **THEN** no error is raised

### Requirement: Surface unexpected failures

A bloc SHALL turn every failed call into a state that the user can see and retry, also when the failure isn't a `SidecarException`. It SHALL also report a failure that isn't a `SidecarException` to one app-wide observer, which logs it with its stack trace.

#### Scenario: A launch fails with a programming error
- **GIVEN** a repository throws an error that isn't a `SidecarException`
- **WHEN** the user runs Mirror
- **THEN** the failure is shown next to the button, the button can be used again, and the error and its stack trace are logged

### Requirement: Retain app behavior during the migration

Moving to layers and blocs SHALL preserve texts, control states, keyboard focus, screen reader announcements, requests to the sidecar and their timing. Edits to a mode's settings, the last app list of each device and the app filter SHALL still be kept while the app runs. Launch results SHALL still be reset when the mode, the target device or readiness changes.

#### Scenario: Existing widget tests run against the new structure
- **WHEN** the widget tests from before the migration run with only their setup code adapted
- **THEN** all of them pass with unchanged expectations

#### Scenario: Mode is changed with the keyboard
- **GIVEN** the keyboard focus is on the Dex card
- **WHEN** the user activates it and the page changes to Dex
- **THEN** the focus stays on the Dex card

#### Scenario: User returns to a mode
- **GIVEN** the user changed Mirror's quality and ran Mirror
- **WHEN** they switch to Dex and back
- **THEN** the changed quality is still chosen, the saved settings are requested again, and no earlier launch result is shown

#### Scenario: Service restarts
- **GIVEN** a device is selected and the app's own service stops by itself
- **WHEN** the app starts it again
- **THEN** the page keeps the device, its selection and the loaded settings, and actions are disabled until descpy is ready again

### Requirement: Check and document the app's boundaries

An automated check SHALL verify the import rules above on every run of the app's tests, and SHALL itself be tested with invalid examples. `descpy-app/ARCHITECTURE.md` SHALL describe the layers, when to use a Bloc or a Cubit, when a rule needs an application service, how blocs share state, what Riverpod is for, and how to test each layer.

#### Scenario: Contributor adds a feature
- **WHEN** a contributor follows `descpy-app/ARCHITECTURE.md` to add a feature
- **THEN** they can tell where its entities, repository, JSON, bloc, widgets, wiring and tests belong
