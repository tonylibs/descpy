# descpy-app

The Flutter desktop UI for descpy. It talks to the [descpy-api](../descpy-api/README.md) sidecar over HTTP and never starts scrcpy or adb itself.

This is a proof of concept with one screen: it shows whether descpy is ready to mirror, lists the attached Android devices, and runs Mirror, Dex or Camera on one of them. Only Windows has been tried so far.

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

Only a Windows release build without `DESCPY_API_URL` starts the sidecar itself, from `sidecar\descpy-api.exe` in its own folder and on a free port. Debug and profile builds never do. `flutter run --release` has no such folder, so give it `DESCPY_API_URL`.

The header shows "Ready" when mirroring can work. Otherwise the app says what is wrong, without technical details. Look in the sidecar's terminal for the cause, for example scrcpy or adb missing from `PATH`, or in `%LOCALAPPDATA%\descpy\logs\sidecar.log` if the app started the sidecar. Retry checks again. If the app starts the sidecar itself and it isn't running, Retry starts it again.

While its own sidecar starts, the app shows "Starting…". If that sidecar stops, the app shows "Reconnecting…" and starts it again up to three times in a row. Open mirrors stay.

The Devices section lists phones by name. A phone that can't be used yet has a hint and can't be selected. The list follows the sidecar's device events, so a phone appears, changes state or disappears within about a second. If the connection to the sidecar is lost, the list stays with a "Reconnecting…" hint while the app tries again every second. The refresh button starts over, as a fallback.

Choose Mirror, Dex or Camera and its options, then Run, or Open camera. The sidecar remembers the last-used settings for each mode. Run uses the selected phone, or the only ready one. Mirror can show other screens of the phone too, for example one that another app opened: refresh next to Screen loads active displays from the device again.

"Mirror was launched." next to Run means that scrcpy was started for that phone. If no window appears, for example because the phone was unplugged meanwhile, run `scrcpy` in a terminal to see why.

Camera shows what a camera of the phone sees, and needs Android 12 or later. The app waits about 10 seconds before it says "Camera was opened.", because a camera that can't be opened fails only after some seconds. The window may already be open by then. Zoom and flashlight work with the shortcuts listed under the options. Windows doesn't list the phone as a webcam: for video calls, capture the window in OBS and start OBS's virtual camera.

## Check

```sh
flutter analyze
flutter test
dart format lib test
```

## Layout

```
lib/core/              Config and the sidecar API client, shared by features
lib/core/sidecar/      Starts and watches the app's own sidecar in a release
lib/core/ui/           Design tokens, theme, shared controls and their styles
lib/features/<name>/   One folder per feature: its screen, widgets and providers
test/                  Mirrors lib/; test/support/ holds the fake API client
```
