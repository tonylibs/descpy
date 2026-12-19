## Context

The app has a Mirror button on each device row that posts to `POST /poc/mirror`, which starts scrcpy with fixed options. The layers (ADR-0006) and the SQLite foundation (ADR-0007) are in place, but no feature uses storage yet. `ScrcpyOptions` already validates every scrcpy 5.0 option, and the app already tracks a selected device that nothing uses.

The product decisions are on the DESCPY-6 page: features are defined in code, only the chosen options are stored, and a later template is a feature plus saved choices.

In-force ADRs that constrain the design: ADR-0001 (the sidecar owns scrcpy, no raw flags), ADR-0002 and ADR-0003 (worker threads, the SDL variable, exit codes), ADR-0004 (Mix and Remix), ADR-0006 and ADR-0007. None needs to change.

Facts marked "tested" were measured on 2026-12-20 with scrcpy 5.0 on Windows and an Android 16 emulator.

- `scrcpy --list-displays` takes 0.5 to 0.8 seconds, and 2.6 the first time. It exits with 1 for a serial that isn't attached (tested).
- It prints one line per display, such as `    --display-id=0    (1080x2400)`, between log lines. From scrcpy's source, the size can also be `(size unknown)`.
- Two listings at the same time, and a listing while a mirror runs, all succeed (tested). A timeout ends the call in time (tested).
- A running Mirror or Dex adds its own display to the list while it runs (tested).
- All three Dex resolutions open with the launcher on the new display (tested).

## Goals / Non-Goals

**Goals:**

- Adding a feature or an option changes the catalogue and its tests, and nothing else in the sidecar or the app.
- Clients can only send values that the catalogue knows.

**Non-Goals:**

- Sessions, stopping, live status, user templates, a limit of one session per device.
- Remembering choices per device.

## Decisions

### An option is a list of named choices

`domain/features/` holds frozen dataclasses: a `Feature` has `options` and fixed scrcpy settings, an `Option` has `choices` and a `default`, and a `Choice` has a `value`, a `name` and the `ScrcpyOptions` fields it sets. `catalogue.py` holds Mirror and Dex. Every value is a string, also on/off and display ids, so that the API, the table and the app treat all options alike.

Building the scrcpy options merges the fixed settings, the settings of each choice and the serial into `ScrcpyOptions`, which validates them. Two sources that set the same field are a catalogue mistake, and raise an error. A test builds every combination of every feature.

*Alternative*: a Pydantic model per feature with typed fields, as in the API's JSON schema. Rejected: labels, defaults and flags would be in different places, and the app would need code for each option.

### Device choices come from their own endpoint

Mirror's screen option is a `DeviceOption`: its choices come from the device's displays, and its value is checked by format (a display id) only. `GET /features` contacts no device, so it shows this option with only the main screen. `GET /features/{id}/options/{id}/choices?serial=…` lists the real choices, and returns the saved value only if the device still has it.

The app can thus show everything at once and fill in the screens later. It knows nothing about displays, only that an option `depends_on_device`.

*Alternative*: `GET /devices/{serial}/displays`. Rejected: the client would have to name the choices and replace a missing saved display itself, and each new kind of device option would need app code.

The run does not check that the display still exists. That would delay each launch, and a display can also vanish right after the check. scrcpy then exits with 1, which sessions (DESCPY-8) will report.

### Running launches first and then saves

`RunFeature` checks the values, launches, and then saves the complete set of values. A failed launch saves nothing. A failed save is logged, and the answer is still `202`: scrcpy is already open, and an error would make the user start it twice.

Left-out options use the feature's defaults and not the saved values, so that a script gets the same result every time. A run by a script also changes what the app pre-fills. This is accepted, since there is one user.

### One row per saved option

Migration `0002` adds `feature_choices` with `feature_id`, `option_id` and `value`, and the first two as primary key. Saving replaces all rows of the feature in one transaction. Reading ignores rows that the catalogue no longer knows, so renaming or removing an option needs no migration.

*Alternative*: one JSON value per feature. It works as well, but a table with plain columns needs no format of its own.

### Errors

Two domain errors, mapped to HTTP in `api/errors.py` like the others: `UnknownFeatureError` (`404`, for a feature or option in the path) and `InvalidChoiceError` (`422`). Their texts name the option but never repeat the client's input. Tool errors stay `503` and `502`.

### Displays are listed through `ProcessRunner.run`

`ScrcpyAdapter` gets `list_displays` and `launch`. Like a launch, a listing needs the SDL variable and `ADB` in its environment, or it could hang or restart another adb's server. `ProcessRunner.run` therefore gets an optional `env`. The time limit is 8 seconds, below the app's 10. Lines that aren't displays are ignored, and output without any display is a `ToolExecutionError`.

### Choice values that the task leaves open

The owner can change these in the catalogue at any time:

- **Quality**: Best is the native size at 16 Mbit/s, Balanced is 1600 pixels at 8 Mbit/s and 60 fps, and Low bandwidth is 1024 pixels at 2 Mbit/s (from DESCPY-17) and 30 fps. Balanced is the default.
- **Density**: 160, 160 and 213 dpi. 2560x1440 then has as much room as 1920x1080, but is sharper.
- **Phone screen**: both choices include `--stay-awake`. With only `--turn-screen-off`, the phone goes to sleep after its normal timeout. The flag only works while the phone is charging.
- **When the window closes**: the default moves apps to the phone, so that nothing is lost.

### The app: one section, one Run button

`features/launcher/` replaces `features/mirror/`. The page shows the features and their options first, then the devices, then Run. The two sections don't import each other: `core/devices/` gets a `targetDeviceProvider`, which is the selected device or the only ready one. Both feature folders are joined in `app.dart`, as now.

- `featuresProvider` loads the features once descpy is ready. A notifier holds the user's changes on top of the pre-filled values, per feature.
- `choicesProvider` is a family by feature, option and serial. It is loaded while the feature is shown, and again with a small refresh button, because displays come and go.
- The features are `SelectableRow`s. Options are a new `ChoiceGroup` in `core/ui/`, built on `RemixRadioGroup` in a `Wrap`. All choices are visible, long names wrap, and arrow keys work. Remix's radio doesn't use naked_ui's button, so it should not ignore long clicks; a test holds a click for two seconds.

*Alternative*: drop-down menus. Rejected: there are only two to four choices, and `RemixSelect` opens through naked_ui's button, which ignores long clicks.

*Alternative*: keep a Mirror button on each row. Rejected: it can't say which options it will use.

## Risks / Trade-offs

- [While a Mirror or Dex window is open, its own display is offered as "Screen N"] → scrcpy gives no name or owner to filter by. Choosing it is harmless, and the saved value falls back once it is gone.
- [With a single ready device, Run needs no selection, so unplugging one of two phones changes the target] → The device is named next to Run.
- [Listing displays copies scrcpy's server to the phone and starts it] → It only happens while Mirror is shown, once per device or refresh.
- [`202` doesn't mean that the window opened] → Unchanged from today, until DESCPY-8.
- [Removing `/poc/mirror` breaks unknown scripts] → The README shows the replacement.
- [`--stay-awake` changes a phone setting] → scrcpy restores it when it exits normally.

## Migration Plan

Archive `adopt-mix-remix-styling`, `restyle-device-controls` and `auto-refresh-devices` before this change. The database is upgraded on first use. An older descpy refuses the upgraded file (ADR-0007), so going back means deleting it. Only saved choices would be lost.

## Open Questions

None. The project owner accepted ADR-0008 on 2026-12-20.
