# Spec Delta

## ADDED Requirements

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

#### Scenario: Move to the Mirror button with the keyboard
- **WHEN** the row has the focus and the user presses Tab
- **THEN** the Mirror button shows the focus outline and keeps the focus, and the row no longer shows it

### Requirement: Describe selectable rows to screen readers
A selectable row SHALL be exposed to screen readers as one node with its text and whether it is selected. It SHALL be a button only when it can be selected, and buttons inside it SHALL keep their own nodes.

#### Scenario: Device that is not ready
- **WHEN** an unauthorized device is listed
- **THEN** screen readers find its name and hint in a node that is not a button
