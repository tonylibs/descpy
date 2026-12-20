## MODIFIED Requirements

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
