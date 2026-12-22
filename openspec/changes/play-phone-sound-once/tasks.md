Follow the in-force ADRs in `docs/adr/`, above all `0002` (threads), `0003` (exit codes, `SCRCPY_ENV`), `0006` (layers), `0012` (the app's job object) and `0013` (this change). Write or update each test first and see it fail.

## 1. Processes

- [x] 1.1 Test and add `on_exit` for `ProcessRunner.launch`: it gets the exit code once the process has ended, and isn't called if the process can't start
- [x] 1.2 Test and add `ProcessRunner.launch_owned`, which returns a process that can be stopped and asked whether it runs
- [x] 1.3 Test on Windows that an owned process ends when its parent is killed, while its own child and a normally launched process stay, and add the job object

## 2. Sound

- [x] 2.1 Test and add `wants_phone_sound`, `silent_window` and `sound_only` for `ScrcpyOptions`: output by default, `no_audio`, `no_audio_playback`, the microphone, Camera's default source, and audio options that move to the hidden scrcpy
- [x] 2.2 Test and add `PhoneSound`: the first window, more windows, two at once, two devices, the last one closing, a window that ends before the sound starts or while it starts, a failed start, a player that ended by itself, and ending all
- [x] 2.3 Use it in `ScrcpyAdapter.launch`, with one object per process in `api/deps.py`. Test the exact arguments, the turn in `StartQueue`, a window that can't start, and that Camera isn't touched
- [x] 2.4 End all players in the lifespan, and test it with a real server
- [x] 2.5 Update the expected arguments of Mirror, Dex and apps in the existing tests

## 3. Documentation

- [x] 3.1 Update both project READMEs, `descpy-api/ARCHITECTURE.md` and `AGENTS.md`, and add ADR-0013 to the index

## 4. Verification

- [x] 4.1 Run all checks that `AGENTS.md` lists
- [x] 4.2 On an emulator, open two apps and Mirror through the API, close them one after another, and kill the sidecar while a window is open
- [x] 4.3 On a real phone, with the project owner's permission: two apps opened quickly one after another, Mirror next to an app, closing the window that was opened first, and closing all. Listen for an echo and for where the sound plays. Done on 2026-12-23 with a Galaxy S25 Ultra over Wi-Fi: one sound on the PC and no echo in every step, and only on the phone after the last window closed
