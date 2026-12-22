## MODIFIED Requirements

### Requirement: Show dedicated Mirror controls in the app
The app SHALL present Mirror, Dex and Camera as built-in modes selectable by pointer or keyboard, in this order, with Mirror selected at first. When Mirror is selected and descpy is ready, the app SHALL load Mirror's saved settings from `GET /mirror/settings` and render dedicated controls for Screen, Quality, Audio, Phone screen, and Window. Unsaved edits SHALL be preserved while the app runs, including after switching to another mode and back.

#### Scenario: Mirror selected at startup
- **GIVEN** descpy is ready
- **WHEN** the app opens
- **THEN** Mirror is selected and shows Screen, Quality, Audio, Phone screen, and Window pre-filled with the saved settings

#### Scenario: Mirror settings fail to load
- **WHEN** descpy is ready and `GET /mirror/settings` fails
- **THEN** the app shows a general error message with a Retry action and checks health again

#### Scenario: Narrow window with large text
- **WHEN** the Mirror controls and Run action are shown in a narrow window with text at twice the normal size
- **THEN** nothing overflows, and every option and Run can be activated
