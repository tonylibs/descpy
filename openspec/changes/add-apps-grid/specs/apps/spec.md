## ADDED Requirements

### Requirement: List the apps of a device
The API SHALL expose `GET /devices/{serial}/apps`. On success it SHALL respond `200` with an `apps` array that has one entry per app that can be opened on the device, each with a non-empty `name`, the `package`, a `kind`, which is `"user"` or `"system"`, and `asleep`, which is `true` or `false`. Each package SHALL appear once. Apps SHALL be sorted by name without regard to case, then by package, with sleeping apps last. The request SHALL NOT open a window.

#### Scenario: User and system apps
- **GIVEN** a device has the user app "Zalo" (`com.zing.zalo`) and the system app "Chrome" (`com.android.chrome`)
- **WHEN** a client calls `GET /devices/1A2B3C4D/apps`
- **THEN** the API responds `200` with `{"apps": [{"name": "Chrome", "package": "com.android.chrome", "kind": "system", "asleep": false}, {"name": "Zalo", "package": "com.zing.zalo", "kind": "user", "asleep": false}]}`

#### Scenario: Long name
- **GIVEN** an app's name has 30 characters or more, so that scrcpy prints its package on the next line
- **WHEN** a client lists the apps
- **THEN** the app has its full name and its own package, and the apps before and after it are correct

#### Scenario: Unusual names
- **GIVEN** apps have names with several words, digits, dashes, emoji, non-Latin letters or a line break
- **WHEN** a client lists the apps
- **THEN** each app has its own package, and a line break in a name is replaced by a space

#### Scenario: No apps
- **WHEN** scrcpy reports an empty app list
- **THEN** the API responds `200` with `{"apps": []}`

### Requirement: List sleeping apps
Some phones disable apps that weren't used for a while until they are opened again, and still show them in their launcher. The app list SHALL include such apps with `asleep` set to `true`. Their `name` SHALL be their package, because the phone doesn't tell their name. A disabled app without a launcher entry can't be opened, and SHALL NOT be listed. A sleeping app SHALL be opened like any other. If the sleeping apps can't be found out, the list SHALL have the other apps.

#### Scenario: Sleeping app
- **GIVEN** the phone has put the user app `com.example.music` to sleep, and its launcher still shows it
- **WHEN** a client lists the apps
- **THEN** the last entry is `{"name": "com.example.music", "package": "com.example.music", "kind": "user", "asleep": true}`

#### Scenario: Open a sleeping app
- **GIVEN** `com.example.music` is asleep and was listed
- **WHEN** a client opens it
- **THEN** the API responds `202`, and scrcpy starts with `com.example.music`

#### Scenario: App disabled by the user
- **GIVEN** the user disabled an app, so that the launcher doesn't show it any more
- **WHEN** a client lists the apps
- **THEN** that app isn't in the list

#### Scenario: Sleeping apps unknown
- **WHEN** scrcpy lists the apps, and the question for sleeping apps fails or takes more than four seconds
- **THEN** the API responds `200` with the apps that scrcpy listed

### Requirement: Report a failed app listing
`GET /devices/{serial}/apps` SHALL respond `503` if scrcpy or adb can't be found or started. It SHALL respond `502` if listing fails, takes more than 30 seconds or prints no app list. The `detail` message SHALL NOT contain raw tool output.

#### Scenario: Device not attached
- **WHEN** a client calls `GET /devices/MISSING/apps`
- **THEN** the API responds `502` with a `detail` message that contains no tool output

#### Scenario: Slow device
- **WHEN** listing takes 12 seconds
- **THEN** the API responds `200` with the apps

#### Scenario: Tool missing
- **WHEN** a client lists the apps and scrcpy or adb can't be found
- **THEN** the API responds `503` with a `detail` message that says so

### Requirement: Open an app on a device
The API SHALL expose `POST /apps/run`, taking a JSON body with exactly a `serial` and a `package`. It SHALL start scrcpy for that device and app only, and respond `202` without waiting for scrcpy; `202` means started, not running. It SHALL respond `422` to a missing, empty or malformed value and to any other field, and `503` if scrcpy or adb can't be found or started. Each request SHALL open a window of its own and SHALL NOT affect windows that are already open.

#### Scenario: Open an app
- **GIVEN** `com.android.chrome` is in the app list of `1A2B3C4D`
- **WHEN** a client posts `{"serial": "1A2B3C4D", "package": "com.android.chrome"}` to `/apps/run`
- **THEN** the API responds `202`, and scrcpy starts for `1A2B3C4D` with `com.android.chrome`

#### Scenario: Two apps at once
- **WHEN** a client opens one app and then another on the same device
- **THEN** two scrcpy processes run, each with its own virtual display

#### Scenario: Raw flags
- **WHEN** a client posts a `package` such as `+com.android.chrome`, `?chrome` or `--record=x.mp4`, or adds a field such as `new_display`
- **THEN** the API responds `422` and nothing is started

### Requirement: Keep scrcpy starts on one device apart
While scrcpy starts on a device, another scrcpy that starts there can fail. The sidecar SHALL start scrcpy on a device only when the last start there is over, or was more than about six seconds ago, whether it opens an app, runs Mirror, Dex or Camera, or lists apps or displays. Other requests SHALL wait for their turn in order, and the wait SHALL NOT count towards the time limit of a listing. Starts on different devices SHALL NOT wait for each other.

#### Scenario: Two apps opened quickly
- **WHEN** a client opens two apps on one device within half a second
- **THEN** the API responds `202` to both, and both windows open

#### Scenario: Two lists at once
- **WHEN** a client asks for the apps and the displays of a device at the same time
- **THEN** the API responds `200` to both

#### Scenario: Open an app during a listing
- **GIVEN** a listing on the device started 10 seconds ago and is still running
- **WHEN** a client opens an app that is in the last list
- **THEN** scrcpy starts without waiting for the listing to end

#### Scenario: Two devices
- **WHEN** a client opens an app on each of two devices at the same time
- **THEN** both start at once

#### Scenario: Tool missing after another start
- **GIVEN** scrcpy was just started on the device, and can't be found any more
- **WHEN** a client opens an app
- **THEN** the API responds `503` without waiting

### Requirement: Open only apps that the device has
Before starting scrcpy, the sidecar SHALL check that the package is in the device's app list. It MAY use the last list that it read from that device, and SHALL read a new list when it has none or when the package isn't in it. If the package isn't in the new list either, it SHALL respond `404` and start nothing. A list from one device SHALL NOT allow a package on another. If reading the list fails, it SHALL respond as `GET /devices/{serial}/apps` does and start nothing.

#### Scenario: Listed before
- **GIVEN** the apps of `1A2B3C4D` were listed and include `com.android.chrome`
- **WHEN** a client opens `com.android.chrome` on it
- **THEN** scrcpy starts without listing the apps again

#### Scenario: Never listed
- **GIVEN** the apps of the device were never listed since the sidecar started
- **WHEN** a client opens an app that the device has
- **THEN** the sidecar reads the list first, then starts the app and responds `202`

#### Scenario: Installed after the last list
- **GIVEN** an app was installed after the apps were listed
- **WHEN** a client opens it
- **THEN** the sidecar reads the list again, then starts the app and responds `202`

#### Scenario: Not on the device
- **WHEN** a client opens a package that the device doesn't have, even if another device has it
- **THEN** the API responds `404` and nothing is started

### Requirement: Use the built-in Default template
Every app SHALL open with the Default template, which is defined in code and never stored. scrcpy SHALL start with `--new-display` without a size, `--display-ime-policy=fallback` and `--start-app=<package>`. It SHALL NOT get `--no-audio`, `--no-control`, `--no-vd-system-decorations`, `--no-vd-destroy-content` or a window flag other than `--window-title`.

#### Scenario: Exact arguments
- **WHEN** `com.android.chrome` is opened on `1A2B3C4D`
- **THEN** the arguments of scrcpy are exactly `--serial=1A2B3C4D`, `--new-display`, `--display-ime-policy=fallback`, `--start-app=com.android.chrome` and `--window-title=Chrome`, in any order

### Requirement: Title the window with the app's name
The window of an app SHALL have the app's name as its title, taken from the sidecar's last list of that device and never from the request. A sleeping app SHALL have its package as the title.

#### Scenario: Two apps in the taskbar
- **GIVEN** the apps "Calculator" and "Chrome" are in the list of a device
- **WHEN** a client opens both
- **THEN** one window has the title "Calculator" and the other "Chrome"

#### Scenario: Title of a sleeping app
- **GIVEN** `com.example.music` is asleep and was listed
- **WHEN** a client opens it
- **THEN** the title of its window is `com.example.music`

#### Scenario: Sleeping app that woke up
- **GIVEN** a sleeping app was opened, and the apps were listed again after it woke
- **WHEN** a client opens it again
- **THEN** the title of the new window is the app's name

### Requirement: Treat an app's name as untrusted
An app's name SHALL reach scrcpy only as the value of one `--window-title` argument. NUL characters SHALL be removed, a title SHALL have at most 200 characters, and a name of which nothing is left SHALL be replaced by the package. If scrcpy is a Windows batch file, characters that the command interpreter would act on SHALL be replaced by spaces.

#### Scenario: Name with unusual characters
- **GIVEN** an app's name has emoji, quotes or non-Latin letters, or is `--record=x.mp4`
- **WHEN** a client opens it with the bundled scrcpy
- **THEN** scrcpy gets the unchanged name in one `--window-title=<name>` argument, and no other argument changes

#### Scenario: Name that no argument can carry
- **GIVEN** an app's name has a NUL character or 40,000 characters
- **WHEN** a client opens it
- **THEN** the API responds `202`, and the title is the name without NUL, cut at 200 characters

#### Scenario: scrcpy is a batch file
- **GIVEN** scrcpy is a `.cmd` file on Windows, and an app's name is `x" & calc & rem`
- **WHEN** a client opens the app
- **THEN** scrcpy starts, and no other program does

### Requirement: Keep the app endpoints from web pages
`GET /devices/{serial}/apps` and `POST /apps/run` SHALL respond `403` to a request that comes from a web page of another origin or that uses a host name other than `127.0.0.1` or `localhost`.

#### Scenario: Web page opens an app
- **WHEN** a web page posts to `/apps/run`
- **THEN** the API responds `403` and nothing is started

#### Scenario: Web page reads the app list
- **WHEN** a web page calls `GET /devices/1A2B3C4D/apps`
- **THEN** the API responds `403`, and no app is returned

### Requirement: Show the apps of the chosen device
The app SHALL offer Apps as a mode next to the other modes. When Apps is selected and descpy is ready, it SHALL list the apps of the target device (the selected ready device, or the only ready one) under a title that names the device. Each app SHALL be a tile with the first character of its name, or a moon while it is asleep, on a color, and the name below it. An app SHALL keep its color. Without a target device, the app SHALL say that a ready device is needed, or that one has to be selected.

#### Scenario: Choose Apps
- **GIVEN** one ready device named "Pixel 8" is attached
- **WHEN** the user chooses Apps
- **THEN** the title "Apps · Pixel 8" and a tile for each user app are shown

#### Scenario: Several ready devices with none selected
- **WHEN** Apps is chosen while two ready devices are attached and none is selected
- **THEN** no apps are listed, and the app asks the user to select a device

#### Scenario: Select another device
- **WHEN** the user selects another ready device
- **THEN** the title and the tiles change to that device, and no app of the first device can be opened on it

### Requirement: Mark sleeping apps
The tile of a sleeping app SHALL show a moon instead of a letter, and screen readers SHALL call the app asleep. While such a tile is among the shown apps, the app SHALL explain the moon, that opening an app wakes it, and that Refresh then shows its name.

#### Scenario: Open a sleeping app
- **GIVEN** the tile of `com.example.music` shows a moon
- **WHEN** the user opens it, and activates Refresh once it is open
- **THEN** the tile shows the app's name and its first letter

#### Scenario: No sleeping app shown
- **WHEN** none of the shown apps is asleep
- **THEN** there is no explanation

### Requirement: Filter and search apps
The app SHALL show user apps at first, and system apps or all apps on request. A search field SHALL limit the tiles as the user types to apps whose name or package contains the text, without regard to case or surrounding spaces. A label SHALL name the filter and give the number of apps shown. The filter SHALL be kept while the app runs.

#### Scenario: Search by package
- **GIVEN** the filter is All
- **WHEN** the user types `android.chr`
- **THEN** only "Chrome" (`com.android.chrome`) is shown, with the label "All apps (1)"

#### Scenario: Filter system apps
- **GIVEN** a device has 62 user apps and 22 system apps
- **WHEN** the user changes the filter from User to System
- **THEN** the label changes from "User apps (62)" to "System apps (22)", and only system apps are shown

#### Scenario: No match
- **WHEN** no app matches the search
- **THEN** the app shows "No apps match"

#### Scenario: Filter without apps
- **GIVEN** a device has only system apps, and the search is empty
- **WHEN** the filter is User
- **THEN** the app says that the phone has no user apps

### Requirement: Load and refresh the app list
On the first visit to a device's apps, the app SHALL show placeholder tiles until the list has loaded. On later visits while the app runs, and when the device is ready again after it was unplugged, it SHALL show the last list at once and load a new one in the background. Refresh SHALL load the list again. While loading, Refresh SHALL be disabled, and tiles that are already shown SHALL stay usable. The app SHALL wait up to 35 seconds for a list.

#### Scenario: First visit
- **WHEN** the user opens the apps of a device for the first time and the list takes eight seconds
- **THEN** placeholder tiles are shown for that time, then the apps

#### Scenario: Later visit
- **GIVEN** the apps of a device were shown before
- **WHEN** the user switches to Mirror and back to Apps
- **THEN** the last list is shown at once and can be used, and it is replaced when the new one arrives

#### Scenario: App installed on the phone
- **WHEN** an app is installed on the phone and the user activates Refresh
- **THEN** the new app is shown

### Requirement: Explain a failed app list
When the list can't be loaded, the app SHALL show "Couldn't load the apps." with a Retry action and check health again, without showing technical details. If a list was shown before, it SHALL stay visible and usable.

#### Scenario: First load fails
- **WHEN** the first load fails while descpy stays healthy
- **THEN** the message and Retry replace the placeholder tiles, and Retry loads the list again

#### Scenario: Refresh fails
- **WHEN** a refresh fails after a list was shown
- **THEN** the message and Retry are shown above the last list, whose apps can still be opened

### Requirement: Open an app from the grid
Activating a tile once SHALL open that app on the shown device through `POST /apps/run`. The tile SHALL show a spinner, and ignore further activation, until the request has ended and at least three seconds have passed. Other tiles SHALL stay usable. If opening fails, the app SHALL show "Couldn't open <name>." with a Retry action for that app and check health again, without showing technical details.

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
- **THEN** the spinner ends, "Couldn't open Chrome." is shown with Retry, and Retry opens Chrome on the same device

#### Scenario: Device changes while an app is opening
- **WHEN** the target device changes while an app is opening
- **THEN** spinners and messages of the first device disappear, and don't return when its request ends

### Requirement: Disable the grid when apps can't be opened
While the shown device isn't ready and no other device takes its place, or while descpy isn't ready, the last list SHALL stay visible with its tiles, Retry and Refresh disabled and the reason next to it. Search and filter SHALL stay usable. Tiles SHALL be usable again without user action once the device and descpy are ready.

#### Scenario: Phone unplugged
- **WHEN** the only phone is unplugged while its apps are shown
- **THEN** the tiles stay but can't be activated by pointer or keyboard, and the app says that the phone isn't connected

#### Scenario: Phone plugged in again
- **WHEN** that phone is plugged in again
- **THEN** its tiles can be used at once, and a new list loads in the background

#### Scenario: Can't mirror
- **WHEN** descpy becomes unhealthy while apps are shown
- **THEN** the tiles are disabled, and the app says that descpy has to be ready first

### Requirement: Make the Apps screen accessible
Tiles SHALL meet the button requirements of the `app-appearance` capability, and be exposed to screen readers as one button with the app's full name. The search field SHALL have an accessible name, a visible focus state and a disabled state. A letter SHALL have a contrast ratio of at least 4.5:1 against its tile in light and dark mode. Loading, opening, failures and the number of matches SHALL be announced to screen readers.

#### Scenario: Open an app with the keyboard
- **WHEN** the user moves to a tile with Tab and presses Enter
- **THEN** the tile shows the focus outline, and the app is opened

#### Scenario: Slow click
- **WHEN** the user holds the mouse button on a tile for two seconds, then releases it there
- **THEN** the app is opened once

#### Scenario: Narrow window with large text
- **WHEN** apps with long names are shown in a narrow window with text at twice the normal size
- **THEN** nothing overflows, long names are shortened, and search, filter, Refresh and every tile can be activated
