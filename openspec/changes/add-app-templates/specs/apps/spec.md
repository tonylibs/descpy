## MODIFIED Requirements

### Requirement: Open an app on a device
The API SHALL expose `POST /apps/run`, taking a JSON body with a `serial`, a `package` and optionally a `template_id`, and nothing else. It SHALL start scrcpy for that device and app only, with the settings of that template, or of Default without a `template_id`. It SHALL respond `202` without waiting for scrcpy; `202` means started, not running. It SHALL respond `422` to a missing, empty or malformed value and to any other field, `404` if there is no such template, and `503` if scrcpy or adb can't be found or started. Opening an app with Default SHALL NOT need the database. Each request SHALL open a window of its own. It SHALL NOT affect windows that are already open, except that a template which restarts the app also ends that app in its other windows.

#### Scenario: Open an app
- **GIVEN** `com.android.chrome` is in the app list of `1A2B3C4D`
- **WHEN** a client posts `{"serial": "1A2B3C4D", "package": "com.android.chrome"}` to `/apps/run`
- **THEN** the API responds `202`, and scrcpy starts for `1A2B3C4D` with `com.android.chrome` and the Default template

#### Scenario: Open an app with a template
- **GIVEN** the user template `3` has the starting size `tablet`
- **WHEN** a client adds `"template_id": 3` to the request
- **THEN** the API responds `202`, and scrcpy starts with `--new-display=1280x800/160`

#### Scenario: Template that doesn't exist
- **WHEN** a client opens an app with the `template_id` of a deleted template
- **THEN** the API responds `404`, and nothing is started, also not with Default

#### Scenario: Database can't be used
- **WHEN** the database can't be used, and a client opens an app without a `template_id`
- **THEN** the API responds `202`

#### Scenario: Two apps at once
- **WHEN** a client opens one app and then another on the same device
- **THEN** two scrcpy processes run, each with its own virtual display

#### Scenario: Raw flags
- **WHEN** a client posts a `package` such as `+com.android.chrome`, `?chrome` or `--record=x.mp4`, or adds a field such as `new_display`
- **THEN** the API responds `422` and nothing is started

### Requirement: Use the built-in Default template
An app SHALL open with the Default template unless another one is given. Default is defined in code and never stored, has the settings that `app-templates` lists, and wants sound. The window's scrcpy SHALL get `--no-audio`, because the sound of the phone is played as `phone-sound` specifies. It SHALL NOT get `--max-size`, `--no-control`, `--no-vd-destroy-content` or a window flag other than `--window-title`.

#### Scenario: Exact arguments
- **WHEN** `com.android.chrome` is opened on `1A2B3C4D` without a template
- **THEN** the arguments of the window's scrcpy are exactly `--serial=1A2B3C4D`, `--new-display=412x915/160`, `--flex-display`, `--render-fit=letterbox`, `--no-vd-system-decorations`, `--display-ime-policy=fallback`, `--keep-active`, `--video-bit-rate=16M`, `--start-app=com.android.chrome`, `--window-title=Chrome` and `--no-audio`, in any order

### Requirement: Open an app from the grid
Activating a tile once SHALL open that app on the shown device with the picked template, through `POST /apps/run`. The tile SHALL show a spinner, and ignore further activation, until the request has ended and at least three seconds have passed. Other tiles SHALL stay usable. If opening fails, the app SHALL show "Couldn't open <name>." with a Retry action for that app and the template it was opened with, and check health again, without showing technical details. It SHALL also load the templates again, because the template may have been deleted.

#### Scenario: Open two apps
- **WHEN** the user clicks Chrome, and then Gmail while Chrome's spinner is shown
- **THEN** both apps are opened, once each, and each tile shows its own spinner

#### Scenario: Impatient clicks
- **WHEN** the user clicks the same tile three times within a second
- **THEN** the app is opened once

#### Scenario: Open again
- **WHEN** the user clicks a tile whose spinner has ended
- **THEN** the app is opened again

#### Scenario: Opening fails
- **WHEN** opening Chrome fails while descpy stays healthy
- **THEN** the spinner ends, "Couldn't open Chrome." is shown with Retry, and Retry opens Chrome on the same device with the same template

#### Scenario: Pick another template after a failure
- **GIVEN** opening Chrome with "Big browser" failed
- **WHEN** the user picks Default and then activates Retry
- **THEN** Chrome is opened with "Big browser"

#### Scenario: Device changes while an app is opening
- **WHEN** the target device changes while an app is opening
- **THEN** spinners and messages of the first device disappear, and don't return when its request ends
