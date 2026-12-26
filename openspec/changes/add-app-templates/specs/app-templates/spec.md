## ADDED Requirements

### Requirement: Describe a template by named choices
A template SHALL have a `name` and these settings, and nothing else:

| Setting | Choices | Default |
|---|---|---|
| `starting_size` | `phone`, `tablet`, `1080p`, `1440p` | `phone` |
| `on_close` | `close`, `move` | `close` |
| `on_open` | `resume`, `restart` | `resume` |
| `keyboard` | `phone`, `window` | `phone` |
| `audio` | `true`, `false` | `true` |
| `quality` | `best`, `balanced`, `low` | `best` |

#### Scenario: Settings of Default
- **WHEN** a client lists the templates
- **THEN** Default has exactly the settings and values of the table

### Requirement: Keep scrcpy flags out of templates
A template SHALL NOT name an app or a device, and no endpoint SHALL accept or return scrcpy flags.

#### Scenario: Raw flags
- **WHEN** a client creates a template with a field such as `max_size`, `record` or `start_app`
- **THEN** the API responds `422` and stores nothing

### Requirement: Translate the window of a template to scrcpy
The settings of the window SHALL give exactly these arguments:

| Setting | Choice | Arguments |
|---|---|---|
| `starting_size` | `phone` | `--new-display=412x915/160` |
| | `tablet` | `--new-display=1280x800/160` |
| | `1080p` | `--new-display=1920x1080/160` |
| | `1440p` | `--new-display=2560x1440/160` |
| `on_close` | `close` | none |
| | `move` | `--no-vd-destroy-content` |

#### Scenario: Move to the phone
- **GIVEN** an app was opened with a template with `on_close` `move`
- **WHEN** its window is closed
- **THEN** the app keeps running on the phone, where the user finds it among the recent apps

#### Scenario: Larger than the PC's screen
- **GIVEN** the PC's screen has 1920x1080 pixels
- **WHEN** an app is opened with `1440p`
- **THEN** the whole window fits on the screen and shows the whole app, made smaller, and the app follows the size of the window once the user resizes it

### Requirement: Translate the app settings of a template to scrcpy
The settings of the app SHALL give exactly these arguments:

| Setting | Choice | Arguments |
|---|---|---|
| `on_open` | `resume` | `--start-app=<package>` |
| | `restart` | `--start-app=+<package>` |
| `keyboard` | `phone` | `--display-ime-policy=fallback` |
| | `window` | `--display-ime-policy=local` |

#### Scenario: Restart an app that is open
- **GIVEN** an app is open in a window
- **WHEN** it is opened with a template that restarts it
- **THEN** the app is stopped first and starts again in the new window

### Requirement: Translate the sound and picture of a template to scrcpy
The quality SHALL give exactly these arguments, and never a size:

| Setting | Choice | Arguments |
|---|---|---|
| `quality` | `best` | `--video-bit-rate=16M` |
| | `balanced` | `--video-bit-rate=8M`, `--max-fps=60.0` |
| | `low` | `--video-bit-rate=2M`, `--max-fps=30.0` |

With `audio` on, the sound of the phone SHALL be played as `phone-sound` specifies, and with `audio` off the window SHALL NOT ask for it.

#### Scenario: Quality keeps the size
- **WHEN** an app is opened with `1440p` and each quality in turn
- **THEN** its display starts with 2560x1440 each time, unless the phone's video encoder is too small for that

### Requirement: Open every template in a resizable window
Every template, Default included, SHALL add `--flex-display`, `--render-fit=letterbox`, `--no-vd-system-decorations` and `--keep-active`, and SHALL NOT add `--max-size`, `--no-control` or a window flag other than `--window-title`.

#### Scenario: Every choice changed
- **GIVEN** a template with `1080p`, `move`, `restart`, `window`, audio off and `low`
- **WHEN** a client opens `com.android.chrome` with it on `1A2B3C4D`
- **THEN** the arguments of scrcpy are exactly `--serial=1A2B3C4D`, `--new-display=1920x1080/160`, `--flex-display`, `--render-fit=letterbox`, `--no-vd-destroy-content`, `--no-vd-system-decorations`, `--display-ime-policy=local`, `--keep-active`, `--video-bit-rate=2M`, `--max-fps=30.0`, `--start-app=+com.android.chrome`, `--window-title=Chrome` and `--no-audio`, in any order, and no sound is played

#### Scenario: Only the app in the window
- **WHEN** an app is opened with any template
- **THEN** its window shows the app without the taskbar or status bar of the phone

#### Scenario: Resize the window
- **GIVEN** an app was opened with any template
- **WHEN** the user makes its window wider
- **THEN** the app gets more room and lays itself out again, without black bars

### Requirement: Store user templates
The sidecar SHALL store user templates in its database, so that they survive a restart. Each SHALL get an `id`, a positive integer that is never given to another template, also after the first is deleted. The built-in Default template SHALL have the `id` `0`, be defined in code and never be stored.

#### Scenario: Restart
- **GIVEN** a user template was created
- **WHEN** the sidecar is stopped and started again
- **THEN** the template is listed with the same `id` and values

#### Scenario: Deleted id
- **GIVEN** the newest template was deleted
- **WHEN** a client creates a template
- **THEN** it gets another `id` than the deleted one

#### Scenario: Stored value that is no longer valid
- **GIVEN** a stored template has a choice that this version doesn't know
- **WHEN** a client lists the templates
- **THEN** that setting has the value of the Default template, and the others are unchanged

### Requirement: List templates
`GET /templates` SHALL respond `200` with `templates`, Default first and then user templates in the order of their creation, and `selected_id`, the `id` of the picked template. Each entry SHALL have the `id`, the `name`, `built_in` and every setting.

#### Scenario: First use
- **WHEN** a client calls `GET /templates` before any template was created
- **THEN** the API responds `200` with only Default, which has `built_in` `true`, and `selected_id` `0`

### Requirement: Create and update user templates
`POST /templates` SHALL store a new template and respond `201` with it. A setting that isn't given SHALL have the value of Default. `PUT /templates/{id}` SHALL replace the name and every setting, require all of them, and respond `200` with the result. A missing, unknown or malformed value SHALL be answered with `422`, and an unknown `id` with `404`. The Default template SHALL NOT be changed: `PUT /templates/0` SHALL respond `422`. Changing a template SHALL NOT affect windows that are open.

#### Scenario: Only a name
- **WHEN** a client posts `{"name": "Work chat"}` to `/templates`
- **THEN** the API responds `201`, and the template has Default's settings

#### Scenario: Unknown choice
- **WHEN** a client sends `"quality": "ultra"` or `"audio": "yes"`
- **THEN** the API responds `422` and changes nothing

#### Scenario: Edit while a window is open
- **GIVEN** an app is open with a template
- **WHEN** the template is changed
- **THEN** the open window stays as it is, and the next one uses the new settings

### Requirement: Give each template a unique name
A name SHALL have 1 to 40 characters, counted as Unicode code points after spaces around it are removed, and no control characters or line breaks. Two names SHALL count as the same if they differ only in case or in how Unicode composes their characters. "Default" SHALL count as taken. A name that is taken SHALL be answered with `409`, and nothing SHALL be stored. A template SHALL be able to keep its own name when it is updated.

#### Scenario: Same name in another case
- **GIVEN** a template is named "Work chat"
- **WHEN** a client creates one named " work CHAT "
- **THEN** the API responds `409`

#### Scenario: Name of the built-in template
- **WHEN** a client creates a template named "default"
- **THEN** the API responds `409`

#### Scenario: Two clients at once
- **WHEN** two clients create a template with the same name at the same time
- **THEN** one gets `201`, the other gets `409`, and one template is stored

#### Scenario: Empty or too long
- **WHEN** a client sends a name of only spaces, or one with 41 characters
- **THEN** the API responds `422`

### Requirement: Remember the picked template
`PUT /templates/selected` SHALL take an `id`, remember that template as the picked one and respond `204`. An unknown `id` SHALL be answered with `404` and change nothing. Opening an app SHALL NOT change the picked template.

#### Scenario: Restart
- **GIVEN** a user template was picked
- **WHEN** the sidecar is stopped and started again
- **THEN** `selected_id` is still its `id`

#### Scenario: Open with another template once
- **GIVEN** Default is picked
- **WHEN** a client opens an app with another template
- **THEN** `selected_id` is still `0`

### Requirement: Delete user templates
`DELETE /templates/{id}` SHALL delete a user template and respond `204`. An unknown `id` SHALL be answered with `404`, and `0` with `422`. If the deleted template was the picked one, Default SHALL be picked from then on.

#### Scenario: Delete the picked template
- **GIVEN** a user template is picked
- **WHEN** it is deleted
- **THEN** `GET /templates` no longer lists it, and `selected_id` is `0`

### Requirement: Keep templates from web pages, and report failed storage
Every `/templates` endpoint SHALL respond `403` to a request that comes from a web page of another origin or that uses a host name other than `127.0.0.1` or `localhost`. If the database can't be used, it SHALL respond `503` with the `detail` "storage unavailable".

#### Scenario: Web page deletes a template
- **WHEN** a web page sends `DELETE /templates/1`
- **THEN** the API responds `403`, and the template still exists

### Requirement: Pick the template for the grid
The Apps screen SHALL show "Open with" and the name of the picked template above the search, with a summary of its size, audio and quality below, such as "Phone size · Audio on · Best quality". Activating it SHALL show all templates with the picked one marked, Default first, an edit button on each user template, and "New template". Picking one SHALL take effect at once and be remembered across restarts of the app.

#### Scenario: Pick a template
- **GIVEN** the templates Default and "Big browser" exist, and Default is picked
- **WHEN** the user picks "Big browser" and clicks Chrome
- **THEN** the summary describes "Big browser", and Chrome opens with it

#### Scenario: Restart descpy
- **GIVEN** the user picked "Big browser"
- **WHEN** descpy is closed and started again
- **THEN** "Big browser" is picked

#### Scenario: Choice can't be remembered
- **WHEN** picking a template works but remembering it fails
- **THEN** the template stays picked while the app runs, and the app says that the choice couldn't be saved

#### Scenario: Templates can't be loaded
- **WHEN** loading the templates fails, and none were loaded before
- **THEN** the app says "Couldn't load your templates. Apps open with Default." with a Retry action, and apps can be opened

### Requirement: Open an app with another template once
A right-click on a tile SHALL show "Open with…" and all templates. Choosing one SHALL open that app with it and leave the picker as it is. With the keyboard, the context menu key and Shift+F10 on a focused tile SHALL show the same menu. A tile that can't be activated SHALL NOT show it.

#### Scenario: One-off
- **GIVEN** Default is picked
- **WHEN** the user right-clicks Chrome and chooses "Big browser"
- **THEN** Chrome opens with "Big browser", the picker still shows Default, and the next click on Chrome uses Default

#### Scenario: Retry
- **GIVEN** opening Chrome once with "Big browser" failed
- **WHEN** the user activates Retry
- **THEN** Chrome is opened with "Big browser"

### Requirement: Create and edit templates in a panel
"New template" and the edit buttons SHALL open a panel from the right, which takes the full width in a narrow window. Its groups SHALL be Window (starting size, when closed), App (on open, on-screen keyboard), and Sound and picture (audio, quality). A new template SHALL start with Default's settings and an empty name.

#### Scenario: Start a new template
- **WHEN** the user activates "New template"
- **THEN** the panel shows an empty name and Default's settings

#### Scenario: Restart is chosen
- **WHEN** the user chooses Restart
- **THEN** the panel says "Unsaved work in the app will be lost."

### Requirement: Save or leave the template panel
Saving SHALL close the panel, and saving a new template SHALL also pick it. Cancel, the close button and Escape SHALL close it without saving. A click outside SHALL NOT close it, so that no input is lost by accident.

#### Scenario: Save a new template
- **WHEN** the user names a new template "Work chat", turns audio off and activates Save
- **THEN** the panel closes, "Work chat" is picked, and the summary says that audio is off

#### Scenario: Save an edited template
- **GIVEN** Default is picked
- **WHEN** the user edits "Work chat" and saves
- **THEN** Default is still picked

#### Scenario: Saving fails
- **WHEN** saving fails for another reason than the name
- **THEN** the panel stays open with everything the user entered, says that the template couldn't be saved, and Save can be used again

#### Scenario: Impatient clicks
- **WHEN** the user clicks Save three times within a second
- **THEN** one template is created

#### Scenario: Service stops while editing
- **WHEN** descpy's service stops while the panel is open
- **THEN** what the user entered stays, and it can be saved once the service is back

### Requirement: Explain name errors at the field
An empty, too long or taken name SHALL be explained at the name field when the user saves. The panel SHALL stay open with everything the user entered, the field SHALL get the focus, and screen readers SHALL announce the message. The message SHALL disappear when the name is changed.

#### Scenario: Taken name
- **GIVEN** a template named "Work chat" exists
- **WHEN** the user saves another one with this name
- **THEN** the field says that a template with this name exists, and the other settings are unchanged

#### Scenario: Empty name
- **WHEN** the user saves without a name
- **THEN** the field asks for a name, and nothing is sent

### Requirement: Delete a template in the panel
The panel SHALL offer Delete only for a saved template, and ask for confirmation with the template's name. After deleting the picked template, the picker SHALL show Default.

#### Scenario: Delete the picked template
- **GIVEN** "Work chat" is picked
- **WHEN** the user deletes it and confirms
- **THEN** the panel closes, "Work chat" is no longer offered, and Default is picked

#### Scenario: Change of mind
- **WHEN** the user cancels the confirmation
- **THEN** the panel is still open with everything the user entered

### Requirement: Make templates accessible
The picker, the menus and the panel SHALL be usable with only the keyboard, and their controls SHALL meet the button requirements of the `app-appearance` capability. Focus SHALL stay in the panel while it is open and return to where it was when it closes.

#### Scenario: Narrow window with large text
- **WHEN** the picker, the menu, the panel and the confirmation are shown in a narrow window with text at twice the normal size and a name of 40 characters
- **THEN** nothing overflows, and every control can be reached and activated

#### Scenario: Close with Escape
- **WHEN** the user opens the panel with the keyboard and presses Escape
- **THEN** the panel closes, and the focus is back on the picker
