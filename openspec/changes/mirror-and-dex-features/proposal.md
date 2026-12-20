## Why

Today the app can only mirror a device with fixed settings, through a temporary endpoint. Users need a few simple choices, such as quality or which screen to show, and a second way to use a phone: as a desktop on its own display (Dex). User templates (DESCPY-5) will be "a feature plus a saved set of choices", so features have to exist first.

This change implements [DESCPY-6](https://app.notion.com/p/4382f73e4fd9817f85d7c0a964777490).

## What Changes

- Add two built-in features, Mirror and Dex, defined in code. Each has a few options, and each option has named choices and a default.
- Add a read-only endpoint that lists the features with their options, allowed values, defaults and pre-filled values.
- Add a read-only endpoint that lists the choices of an option for one device. Mirror's screen picker uses it to offer the device's active displays.
- Add an endpoint that runs a feature on a device. The sidecar checks the chosen values and builds the scrcpy options; clients never send flags. It only launches: sessions come with DESCPY-8.
- Save the options last run for each feature in SQLite, and pre-fill them next time. A saved value that is no longer valid falls back to the default.
- Show Mirror and Dex in the app with their options, and one Run button for the chosen device.
- **BREAKING**: remove `POST /poc/mirror`, and the Mirror button on each device row. The app is the only known client.

Out of scope: user templates, tracking or stopping sessions, one session per device, and choosing apps to start.

## Capabilities

### New Capabilities

- `features`: The built-in features with their options, how a client lists and runs them, how the last choices are remembered, and how the app offers them.

### Modified Capabilities

- `devices`: The temporary mirror endpoint and the Mirror button on each row are removed. Selecting a device now decides where a feature runs.
- `app-appearance`: The keyboard scenario for rows no longer uses the Mirror button.

## Impact

- **Sidecar**: new `features` package in each layer, the first repository and the first feature table (migration `0002`), display listing in the scrcpy adapter, and two new domain errors. `api/routers/poc.py` and its schema are removed.
- **App**: new feature and option models, three new calls in `SidecarApi`, a new section, a radio group control in `core/ui/`, and no more `features/mirror/`.
- **API**: three new endpoints, one removed. All three reject web pages.
- **Docs**: both READMEs, `ARCHITECTURE.md`, `AGENTS.md` and ADR-0008.
- **Depends on**: `adopt-mix-remix-styling`, `restyle-device-controls` and `auto-refresh-devices`. They are merged but not archived, and this change edits requirements that they add. Archive them first, in this order.
