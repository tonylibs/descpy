# descpy-app

The Flutter desktop UI for descpy. It talks to the [descpy-api](../descpy-api/README.md) sidecar over HTTP and never starts scrcpy or adb itself.

This is a proof of concept with one screen: it shows whether descpy is ready to mirror, lists the attached Android devices, runs Mirror, Dex or Camera on one of them, opens its apps in windows of their own, with templates for their size, sound and more, and plays its sound without a window. Only Windows has been tried so far.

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

Choose Apps to see the apps of the selected phone, or of the only ready one. Click an app to open it in a window of its own; several can be open at once. The window shows only the app, without the phone's taskbar: right-click in it to go back. The list shows the apps that the user installed at first; choose System or All for the others, or search by name or package. An app with a moon is asleep on the phone and shows its package: open it once, then refresh to see its name. Loading takes a few seconds on the first visit. Later visits show the last list at once and load a new one meanwhile. Use the refresh button after installing an app.

"Open with" above the search is the template that apps open with, and the app remembers it. Default starts with a window of a phone's size, which you can resize. Choose "New template" for another starting size, to move an app to the phone when its window closes, to restart it when it opens, to show the on-screen keyboard on the PC, or for other sound and quality. The pencil next to a template changes or deletes it. Open windows stay as they are. To open an app with another template just once, right-click its tile, or press the context menu key or Shift+F10 on it.

A tile shows a spinner for at least three seconds, because the window needs that long to appear and the sidecar can't tell when it does.

Choose Audio and press Start to hear the phone on the PC without a window. The phone itself is silent meanwhile. It needs Android 11 or later, and Android 11 phones have to be unlocked for the start. While the sound is on, the app shows what plays, with buttons for the previous track, play or pause, and the next track. They work like those of a headset, so they control the app that the phone chooses. The sound goes on while you use another mode or phone, and ends with Stop, when the phone is disconnected, or when descpy closes. Set the volume on the phone or in the volume mixer of Windows.

The PC plays the sound of the whole phone once, however many Mirror, Dex and app windows are open. It begins a moment after the first window opens. It ends when the last window that asked for it closes, unless Audio is on, and the phone then plays its own sound again. Audio in Mirror and Dex says whether that window asks for it, so with Audio off you still hear the phone while another window has it on. In the volume mixer of Windows, the sound belongs to an scrcpy without a window. A phone that is connected over USB and Wi-Fi at once counts as two, and can be heard twice.

## Check

```sh
flutter analyze
flutter test
dart format lib test
```

## Layout

```
lib/main.dart          Starts the app
lib/di/                Creates the dependencies, with Riverpod
lib/app_blocs.dart     Creates the blocs of the page
lib/app.dart           The page, which joins the features and switches modes
lib/core/              What features share, in layers, and the app's own sidecar
lib/core/ui/           Design tokens, theme, shared controls and their styles
lib/features/<name>/   One folder per feature: domain, data and presentation
test/                  Mirrors lib/; test/support/ holds the fakes
```

[ARCHITECTURE.md](ARCHITECTURE.md) explains the layers and blocs, and how to add a feature.
