## 1. Sidecar: the shared player

- [x] 1.1 `launch_owned` reports the end of the process, and `OwnedProcess` its exit code
- [x] 1.2 Start the hidden scrcpy with `--require-audio`
- [x] 1.3 Add the entities and ports of `domain/audio/`
- [x] 1.4 `PhoneSound` keeps the state of Audio next to the windows, and tells followers about changes (ADR-0018)
- [x] 1.5 `ScrcpyAdapter` turns Audio on, and recognizes that the sound plays from `dumpsys audio` or after 10 seconds

## 2. Sidecar: media buttons and what plays

- [x] 2.1 Parse `dumpsys media_session`, and send the three buttons without repeating them
- [x] 2.2 Add the use cases `StartAudio`, `StopAudio`, `PressMediaButton` and `FollowAudio`
- [x] 2.3 Add the endpoints with typed bodies, web page protection, error mapping and the event stream
- [x] 2.4 Test sharing with windows, a failed start, a disconnect, Stop while connecting, missing and unreadable track info, and that no title is logged

## 3. App

- [x] 3.1 Move the reader for event streams to `core/data/` and use it for devices
- [x] 3.2 Add domain, data and bloc of `features/audio/`, with tests
- [x] 3.3 Add the Audio screen and the mode, disabled for phones that are too old
- [x] 3.4 Test the screen in every state, and in a narrow window with 2x text

## 4. Documentation and checks

- [x] 4.1 Update `AGENTS.md`, both `ARCHITECTURE.md` files and the READMEs
- [x] 4.2 Run `openspec validate add-audio-only --type change --strict` and every check in `AGENTS.md`
- [x] 4.3 Try Audio with an Android device and without one
