## MODIFIED Requirements

### Requirement: Update the app's device list by itself
While descpy is ready, the app SHALL add, remove and update device rows as devices change, without user action. Rows that didn't change SHALL stay visible and keep their order and selection.

#### Scenario: Phone plugged in
- **WHEN** the app shows one phone and the user plugs in another
- **THEN** the second phone appears with its state, and the first row doesn't change

#### Scenario: Debugging allowed
- **WHEN** the user allows USB debugging on a listed phone
- **THEN** its row changes in place to ready and can be selected

#### Scenario: Last phone unplugged
- **WHEN** the only listed phone is unplugged
- **THEN** the app shows "Plug in an Android phone with USB debugging on"

## REMOVED Requirements

### Requirement: Mirror a given device
**Reason**: `POST /poc/mirror` was temporary. Features with checked options replace it.

**Migration**: Use `POST /features/mirror/run` with the device's `serial`. The serial is now required.

### Requirement: Mirror a device from the list
**Reason**: Mirroring is now one of several features with options, so a button on each row no longer fits.

**Migration**: Select the device and use Run. With a single ready device, no selection is needed.
