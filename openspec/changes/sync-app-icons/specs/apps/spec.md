## ADDED Requirements

### Requirement: Show available Android launcher icons

DESCpy SHALL display installed Android launcher icons, when available, as an
optional decoration without delaying the app list or changing app launch behavior.

#### Scenario: Icons arrive for a device

- GIVEN a ready device returns an ordinary app list and has the optional icon helper
- WHEN the grid builds a tile for an awake app
- THEN it may load a bounded PNG batch from that device's active Android user
- AND it displays the icon without changing the app's label, control or semantics

#### Scenario: No usable icon

- GIVEN the helper is absent, fails, or an app is sleeping or has no usable icon
- WHEN a tile appears
- THEN it still uses the existing letter or asleep indicator and can be opened normally

#### Scenario: Icons are refreshed safely

- GIVEN images were loaded for one device's app list
- WHEN a user refreshes the list or selects another device
- THEN icons from the superseded list or a different device are not used to decorate the new list
- AND browser image or cross-origin requests cannot retrieve the icons
