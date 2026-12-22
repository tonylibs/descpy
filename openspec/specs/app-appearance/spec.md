# app-appearance Specification

## Purpose

Keeps the app readable and usable in light and dark mode, with a mouse, a keyboard or a screen reader, whichever screen the user is on.

## Requirements

### Requirement: Follow the system's light or dark mode
The app SHALL use light colors when the system is in light mode and dark colors when it is in dark mode, for all of its content.

#### Scenario: Started in dark mode
- **WHEN** the app starts while the system is in dark mode
- **THEN** the background, texts, buttons, status and banner all use the dark colors

#### Scenario: System mode changes while the app is open
- **WHEN** the system switches between light and dark mode while the app is open
- **THEN** all content changes to the matching colors without a restart

### Requirement: Keep text readable
Text SHALL have a contrast ratio of at least 4.5:1 against its background in both light and dark mode. Disabled controls are exempt.

#### Scenario: Banner and buttons
- **WHEN** the unhealthy banner and its Retry button are shown in light or dark mode
- **THEN** the banner's title, reason and hint and the button's label each have a contrast ratio of at least 4.5:1

### Requirement: Show the state of buttons
A button SHALL look different when it is disabled, when the pointer is over it, and while it is pressed.

#### Scenario: Disabled button
- **WHEN** descpy is not ready to mirror
- **THEN** the Run button looks different from its enabled state and does not react to the pointer

#### Scenario: Pointer over an enabled button
- **WHEN** the pointer moves over an enabled button
- **THEN** the button's appearance changes, and it changes back when the pointer leaves

### Requirement: Activate buttons with a click of any length
An enabled button SHALL be activated once when the primary mouse button is pressed and released over it, however long it is held. It SHALL NOT be activated when released elsewhere.

#### Scenario: Slow click
- **WHEN** Mirror is selected, Run is enabled and the user holds the mouse button on Run for two seconds, then releases it there
- **THEN** the app launches one mirror

#### Scenario: Released elsewhere
- **WHEN** Mirror is selected, Run is enabled and the user presses the mouse button on Run, moves away and releases it
- **THEN** the app does not launch a mirror

### Requirement: Operate buttons with the keyboard
Every enabled button SHALL be reachable with Tab and activated with Enter or Space. A disabled button SHALL NOT be activated.

#### Scenario: Open a mirror with the keyboard
- **WHEN** Mirror is selected, Run is enabled and the user moves to Run with Tab and presses Enter
- **THEN** the app launches a mirror, as it does for a click

### Requirement: Show keyboard focus
A button reached with the keyboard SHALL show an outline with a contrast ratio of at least 3:1 against the surface around it.

#### Scenario: Focus by keyboard
- **WHEN** the user moves to a button with Tab
- **THEN** the button shows the focus outline, and loses it when focus moves on

### Requirement: Describe buttons to screen readers
Every button SHALL be exposed to screen readers as a button with its label and whether it is enabled.

#### Scenario: Retry while checking
- **WHEN** the health check is running after the user activated Retry
- **THEN** screen readers find a button named "Retry" that is disabled

### Requirement: Show the state of selectable rows
A row the user picks from a list SHALL look different when the pointer is over it, while it is pressed, and when it is selected. A row that can't be selected SHALL look different from one that can, and not react to the pointer.

#### Scenario: Pointer over a ready device
- **WHEN** the pointer moves over the row of a ready device
- **THEN** the row's appearance changes, and it changes back when the pointer leaves

#### Scenario: Selected device
- **WHEN** the user selects a ready device
- **THEN** its row looks different from the other rows, also while the pointer is over it

### Requirement: Select rows with a click of any length or the keyboard
A selectable row SHALL be selected once when the primary mouse button is pressed and released over it, however long it is held, and not when released elsewhere. It SHALL be reachable with Tab, show the focus outline, and be selected with Enter or Space. While a button inside the row has the focus, the row SHALL NOT show the focus outline, and the focus SHALL stay on that button. A click on a button inside the row SHALL NOT select it.

#### Scenario: Slow click on a device
- **WHEN** the user holds the mouse button on a ready device's row for two seconds, then releases it there
- **THEN** that device is selected

#### Scenario: Select with the keyboard
- **WHEN** the user moves to a ready device's row with Tab and presses Enter
- **THEN** the row shows the focus outline, and the device is selected

#### Scenario: Move to a button in a row with the keyboard
- **WHEN** a row that contains a button has the focus and the user presses Tab
- **THEN** the button shows the focus outline and keeps the focus, and the row no longer shows it

### Requirement: Describe selectable rows to screen readers
A selectable row SHALL be exposed to screen readers as one node with its text and whether it is selected. It SHALL be a button only when it can be selected, and buttons inside it SHALL keep their own nodes.

#### Scenario: Device that is not ready
- **WHEN** an unauthorized device is listed
- **THEN** screen readers find its name and hint in a node that is not a button
