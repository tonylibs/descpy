# Spec Delta

## Purpose

Keeps the app readable and usable in light and dark mode, with a mouse, a keyboard or a screen reader, whichever screen the user is on.

## ADDED Requirements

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
- **THEN** "Open mirror" looks different from its enabled state and does not react to the pointer

#### Scenario: Pointer over an enabled button
- **WHEN** the pointer moves over an enabled button
- **THEN** the button's appearance changes, and it changes back when the pointer leaves

### Requirement: Activate buttons with a click of any length
An enabled button SHALL be activated once when the primary mouse button is pressed and released over it, however long it is held. It SHALL NOT be activated when released elsewhere.

#### Scenario: Slow click
- **WHEN** descpy is ready and the user holds the mouse button on "Open mirror" for two seconds, then releases it there
- **THEN** the app launches one mirror

#### Scenario: Released elsewhere
- **WHEN** the user presses the mouse button on "Open mirror", moves away and releases it
- **THEN** the app does not launch a mirror

### Requirement: Operate buttons with the keyboard
Every enabled button SHALL be reachable with Tab and activated with Enter or Space. A disabled button SHALL NOT be activated.

#### Scenario: Open a mirror with the keyboard
- **WHEN** descpy is ready and the user moves to "Open mirror" with Tab and presses Enter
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
