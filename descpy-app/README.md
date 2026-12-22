# descpy-app

The Flutter desktop UI for descpy. It talks to the [descpy-api](../descpy-api/README.md) sidecar over HTTP and never starts scrcpy or adb itself.

This is a proof of concept with one screen: it shows whether descpy is ready to mirror, lists the attached Android devices, runs Mirror or Dex on one of them, and opens its apps in windows of their own. Only Windows has been tried so far.

## Run

Start the sidecar by hand from `descpy-api/`:

```sh
uv run fastapi dev src/descpy_api/main.py
```

Then, from `descpy-app/`:

```sh
flutter run -d windows
```

The app expects the sidecar at `http://127.0.0.1:8000`. To use another address:

```sh
flutter run -d windows --dart-define=DESCPY_API_URL=http://127.0.0.1:9000
```

The header shows "Ready" when mirroring can work. Otherwise the app says what is wrong, without technical details. Look in the sidecar's terminal for the cause, for example scrcpy or adb missing from `PATH`. Retry checks again; it does not start the sidecar.

The Devices section lists phones by name. A phone that can't be used yet has a hint and can't be selected. The list follows the sidecar's device events, so a phone appears, changes state or disappears within about a second. If the connection to the sidecar is lost, the list stays with a "Reconnecting…" hint while the app tries again every second. The refresh button starts over, as a fallback.

Choose Mirror or Dex and its options, then Run. The sidecar remembers the last-used settings for each mode. Run uses the selected phone, or the only ready one. Mirror can show other screens of the phone too, for example one that another app opened: refresh next to Screen loads active displays from the device again.

"Mirror was launched." next to Run means that scrcpy was started for that phone. If no window appears, for example because the phone was unplugged meanwhile, run `scrcpy` in a terminal to see why.

Choose Apps to see the apps of the selected phone, or of the only ready one. Click an app to open it in a window of its own; several can be open at once. The list shows the apps that the user installed at first; choose System or All for the others, or search by name or package. An app with a moon is asleep on the phone and shows its package: open it once, then refresh to see its name. Loading takes a few seconds on the first visit. Later visits show the last list at once and load a new one meanwhile. Use the refresh button after installing an app.

A tile shows a spinner for at least three seconds, because the window needs that long to appear and the sidecar can't tell when it does.

## Check

```sh
flutter analyze
flutter test
dart format lib test
```

## Layout

```
lib/core/              Config and the sidecar API client, shared by features
lib/core/ui/           Design tokens, theme, shared controls and their styles
lib/features/<name>/   One folder per feature: its screen, widgets and providers
test/                  Mirrors lib/; test/support/ holds the fake API client
```
