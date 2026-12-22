## Context

Every scrcpy start goes through `ScrcpyAdapter`. `launch` starts Mirror, Dex and app windows and forgets them. scrcpy captures the output of the whole phone (`--audio-source=output`), which also silences the phone. Its help lists no way to turn sound on or off in a running window.

ADRs that apply: 0001 (only the bundled CLI, the sidecar owns scrcpy), 0002 (blocking process calls in threads), 0003 (exit codes, no log parsing), 0006 (layers) and 0012 (the app's job object ends everything with the app).

Tried on an Android 16 emulator with scrcpy 5.0: a window with `--no-audio` and a second scrcpy with `--no-video --no-window --no-control` run side by side, and the second one records `REMOTE_SUBMIX`. After their parent was killed, the job object ended the second one, its server on the device ended too, and the window stayed open.

## Goals / Non-Goals

**Goals:**
- The sound of a phone plays once, whichever windows are opened and closed.
- No sound without a window to close.

**Non-Goals:**
- A sessions API, or restarting the sound by itself when it fails.
- Recognizing one phone behind two serials, or windows that descpy didn't open.

## Decisions

### 1. One hidden scrcpy per device plays the sound

All windows are silent, so none of them matters more than the others. This was the project owner's choice, recorded in ADR-0013.

Alternatives considered:
- *The first window keeps the sound.* Smaller, but closing that window moves the sound to the phone, and the app has to explain silent windows. Windows from before a restart of the sidecar would still echo.
- *Start the remaining windows again with sound.* Their apps would close.

### 2. The adapter splits a launch, and features don't know about it

Mirror, Dex and templates keep saying whether they want sound (`AudioConfig.enabled`). `ScrcpyAdapter.launch` checks the compiled `ScrcpyOptions`: `wants_phone_sound` is true if neither `no_audio` nor `no_audio_playback` is set and the audio source is the phone's output. Without `audio_source`, scrcpy uses the output, or the microphone for `video_source=camera`.

It then starts the window with its audio options replaced by `no_audio`. The hidden scrcpy gets those audio options, so that a later template can set a codec or a buffer. If two windows ask for different ones, those of the window that started the sound apply until it ends.

`launch_watched` stays as it is. Only Camera uses it, and Camera plays the microphone.

### 3. `PhoneSound` counts windows and holds the player

`infrastructure/scrcpy/phone_sound.py` keeps, per serial, the number of open windows that want sound, the player and whether one is starting. `api/deps.py` holds one object per process, like `StartQueue`.

- A window counts from just before its process starts, so that its end can't be reported first. If the process can't start, it is taken back.
- `ProcessRunner.launch` gets the `on_exit` callback that `launch_watched` uses internally. The callback runs in the thread that waits for the process, so a `threading.Lock` guards the state. Ending the player is a single `kill`, which doesn't block, so the event loop isn't needed.
- Whether the player still runs is asked of its process when the next window opens. A callback for its end isn't needed.

### 4. The sound starts after the window, in the background

The hidden scrcpy needs its own turn in `StartQueue`, at least a second after the window's start. The request doesn't wait for it, because the app gives up on Mirror and Dex after 10 seconds. The task looks again whether a window is open once it is its turn: a window that failed is usually gone by then.

The sound therefore begins a second or more after the window. Starting it first would delay every first window by that time instead.

### 5. The player ends with the sidecar

If it survived a crash of the sidecar, the sound would go on without a window, and the next sidecar would add a second player. On Windows, `infrastructure/core/ending_with_sidecar.py` therefore puts it into a job object of the sidecar with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`. The sidecar keeps the only handle, so Windows ends the player with it in every case. Windows (the ones on screen) aren't in this job.

`JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK` leaves the children of the player out of it. Otherwise an adb server that the player happened to start would end with the sidecar, and with it every open window. They stay in the app's job (ADR-0012), which doesn't allow breaking away.

The process is put into the job just after it was started. A crash in between leaves it running, which is unlikely enough to accept. If the job can't be made, a warning is logged and the sound plays anyway.

On every platform, the lifespan of the API also ends all players when the sidecar stops normally. It waits up to a second for a player that is just starting, because cancelling the start would lose the process.

## Risks / Trade-offs

- **The sound begins later than the picture**, by a second or more for the first window. → Accepted. Later windows find it playing already.
- **The first window takes two turns in `StartQueue`**, so a second window opened right after it also waits for the start of the sound. On the emulator, the two windows requested right after the first one were answered after 3.1 and 3.7 seconds. It can take longer on a slow phone. The app gives up on Mirror and Dex after 10 seconds, although they may still start. → Accepted: it takes several quick starts. The test by hand opens windows quickly on a real phone.
- **A window that hangs instead of ending keeps the sound playing.** → `SCRCPY_ENV` prevents the known case (ADR-0003).
- **If the hidden scrcpy ends early**, for example on a bad connection, the sound moves to the phone until the next window is opened. → Accepted. Restarting it could loop on phones that can't share sound, such as those with Android 10 or older.
- **A restart of the sidecar stops the sound** until the next window is opened. The windows stay. → Better than an echo or a sound that can't be stopped.
- **With Mirror's audio off, the sound of the phone still plays on the PC if another window wants it.** → The setting says whether this window asks for it. The README explains it.
- **One phone attached twice**, over USB and Wi-Fi, has two serials and two players. → Known limit.
- **Recording a window with sound** would record none. → Nothing offers recording. A feature that does has to keep `no_audio` off and use `no_audio_playback`.

## Migration Plan

Nothing is stored, and the API stays the same. Going back to an older version needs no steps. Archive `add-apps-grid` before this change, because its capability `apps` is modified here.

## Open Questions

None.
