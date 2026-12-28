## Why

descpy plays the phone's sound on the PC only while a window with sound is open. To hear music, a podcast or a call on the PC speakers, the user has to open a window that they don't want to see. The sidecar already plays each phone's sound with one hidden scrcpy (ADR-0013), so it can do this without a window.

## What Changes

- A new mode, **Audio**, next to Mirror, Dex, Camera and Apps. It has Start and Stop, and no options.
- **Media buttons** (Previous, Play/Pause, Next) while the sound is on. They act like the buttons of a headset on the chosen phone.
- **Now playing** above the buttons: the track, the app, and whether it plays or is paused.
- The sidecar owns the state of Audio for each phone and pushes it to clients, including why the sound ended.
- Audio shares the one hidden player with the windows. It is one more reason to keep the player running, and never a second player.
- The hidden player now ends when the phone refuses to share its sound. Until now it kept running in silence.
- Phones older than Android 11 can't share their sound, so Audio is unavailable there, with the reason.

Not included: playing the sound on the phone and the PC at the same time, the microphone, recording, a volume control in descpy, reconnecting without the user, and a progress bar, seeking or a cover.

## Capabilities

### New Capabilities

- `audio`: Turn the sound of a phone on and off without a window, follow its state, control the app that plays, and show what plays.

### Modified Capabilities

- `phone-sound`: The hidden player also runs while Audio is on, notices when it ends or the phone refuses its sound, and reports both. This capability comes from the change `play-phone-sound-once`, which isn't archived yet.

## Impact

- **Sidecar**: new `domain/audio/`, `application/audio/`, `api/routers/audio.py` and `api/schemas/audio.py`, adb readers for the media session and for recordings, and changes to `PhoneSound`, `ScrcpyAdapter` and `ProcessRunner.launch_owned`.
- **API**: `POST /audio/start`, `POST /audio/stop`, `POST /audio/button` and `GET /devices/{serial}/audio/events`. Nothing breaks.
- **App**: new `features/audio/`, a fifth `AppMode`, and one shared reader for event streams.
- **Decisions**: ADR-0018 changes the rule of ADR-0013 that sound plays only while a window is open.
- **Privacy**: track titles pass through the sidecar and the app. They are never logged or saved.
