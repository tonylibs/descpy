# descpy-app

The Flutter desktop UI for descpy. It talks to the [descpy-api](../descpy-api/README.md) sidecar over HTTP and never starts scrcpy or adb itself.

This is a proof of concept with one screen: it shows the scrcpy version and opens a mirror window. Only Windows has been tried so far.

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

"launched" means that scrcpy was started. If no mirror window appears, for example because no device is connected, run `scrcpy` in a terminal to see why.

## Check

```sh
flutter analyze
flutter test
dart format lib test
```

## Layout

```
lib/core/              Config and the sidecar API client, shared by features
lib/features/<name>/   One folder per feature: its screen, widgets and providers
test/                  Mirrors lib/; test/support/ holds the fake API client
```
