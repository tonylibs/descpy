## Why

scrcpy captures the sound of the whole phone, so every window with sound plays all of it. With two app windows open, the project owner heard an echo until one was closed. The change `add-apps-grid` accepted this as a known limit, to be fixed later.

## What Changes

- The sidecar plays a phone's sound with one hidden scrcpy per device. Every Mirror, Dex and app window opens without sound of its own.
- The hidden scrcpy starts after the first window that wants sound, and ends when the last of these windows closes. Closing any other window doesn't interrupt the sound.
- It never outlives the sidecar on Windows, not even after a crash, because no window is left to close it with.
- Camera stays as it is: its microphone is not the phone's sound.
- The app needs no new texts or controls. Its README loses the note about hearing the sound more than once.

The project owner chose this on 2026-12-23. The alternative was to give the sound to the first window only. The sound would then have moved to the phone when that window was closed, and the app would have had to explain silent windows.

Out of scope: tracking or listing sessions in the API, a volume control, choosing which app is heard, windows opened outside descpy, and one phone that is attached over USB and Wi-Fi at the same time.

## Capabilities

### New Capabilities

- `phone-sound`: Play the sound of each phone once on the PC while windows that want it are open.

### Modified Capabilities

- `mirror`: Mirror's window always gets `--no-audio`. Its audio setting decides whether the phone's sound is wanted.
- `dex`: The same for Dex.
- `apps`: The same for the Default template. This capability comes from `add-apps-grid`, so archive that change first.

## Impact

- **Sidecar**: a new `PhoneSound` in `infrastructure/scrcpy/`, held once per process by `api/deps.py` like `StartQueue`. `ScrcpyAdapter.launch` splits sound from the window. `ProcessRunner` reports when a launched process ends, and starts processes that end with the sidecar.
- **API**: no change to requests, responses or saved settings.
- **App**: no code change.
- **Dependencies**: none.
- **Docs**: ADR-0013, `AGENTS.md`, `descpy-api/ARCHITECTURE.md` and the READMEs of both projects.
