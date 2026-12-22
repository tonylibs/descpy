## MODIFIED Requirements

### Requirement: Explain a failed device list in the app
When the service can't list the devices, the app SHALL show "Couldn't load devices. Refresh to try again." instead of the list, without raw error text, and SHALL check health again. While descpy stays ready, the app SHALL also keep trying by itself.

#### Scenario: Listing fails while healthy
- **WHEN** listing fails and the new health check still reports healthy
- **THEN** the message replaces the old list, and refresh can be activated

#### Scenario: Listing works again
- **WHEN** the message is shown and listing starts to work again
- **THEN** the devices are listed without user action

#### Scenario: Service stopped
- **WHEN** the service has stopped, the app isn't restarting it, and the user activates refresh
- **THEN** the app shows the "descpy service isn't running" view

#### Scenario: Refresh during a restart
- **WHEN** the app is restarting its service and the user activates refresh
- **THEN** the devices are listed without further action once the service is back

### Requirement: Reconnect when updates stop
If device updates stop after a list was shown, the app SHALL keep that list, show "Reconnecting…" near the section title, and try to reconnect about every second. This SHALL also apply while the app restarts its own service. A connection that sends nothing for 45 seconds SHALL count as stopped. Once a new list arrives, the app SHALL show it and remove the hint. The hint SHALL be announced to screen readers.

#### Scenario: Service restarted
- **WHEN** the service stops and starts again while the app shows a list
- **THEN** the list stays with "Reconnecting…" next to the title, and the hint disappears once updates are back

#### Scenario: Selection during a restart
- **WHEN** a device is selected, and the app's own service stops and is restarted while the device stays attached
- **THEN** the device stays selected the whole time

#### Scenario: Phone unplugged in the meantime
- **WHEN** a listed phone is unplugged while the app is reconnecting
- **THEN** the phone disappears from the list once updates are back

#### Scenario: Service stays down
- **WHEN** the service doesn't come back, the app isn't restarting it, and the user activates refresh
- **THEN** the app shows the "descpy service isn't running" view

#### Scenario: App gives up restarting
- **WHEN** the app gives up restarting its own service
- **THEN** the "descpy service isn't running" view replaces the list without user action
