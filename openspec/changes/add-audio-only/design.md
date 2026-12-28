## Context

`PhoneSound` (ADR-0013) keeps one scrcpy without a window per phone while a window that wants sound is open. It only logs a start that fails, and it doesn't notice when its player ends. Audio needs the same player without a window, and a state that the app can trust.

Measured on 2026-12-28 with scrcpy 5.0 on Windows 11 and an Android 16 emulator:

| Question | Result |
|---|---|
| When does the phone show the capture? | About 3 seconds after the start, `dumpsys audio` has an active recorder (`riid 111; active? true`), and its log has `rec update riid:111 uid:2000 … src:REMOTE_SUBMIX … pack:com.android.shell`. Android 11 prints the same fields (read in its source). |
| What if the connection is lost? | scrcpy ends with exit code 2. |
| What if the phone refuses its sound? | Read in scrcpy's source: without `--require-audio` it keeps running in silence. With it, it ends with exit code 1. |
| What does the phone say about the track? | `dumpsys media_session` names the session that gets media buttons, and its package, state, supported actions and description. It takes about 0.15 seconds. |
| How to press a button? | `cmd media_session dispatch play-pause` paused and resumed a video in Chrome. It ends with status 0 also if no app listens. |

## Goals / Non-Goals

**Goals:**
- One owner of the hidden player, whatever keeps it running.
- "Sound is on" only when it is.
- No track title in a log, a file or an error.

**Non-Goals:**
- Changing how windows open, or reconnecting without the user.
- A general way to follow scrcpy sessions.

## Decisions

### Audio is one more reason in `PhoneSound`
The player is wanted while a window wants sound or Audio is on. `PhoneSound` holds the state of Audio next to the count of windows, under the same lock, because the end of a window or a player is reported from another thread. *Alternative:* a separate owner for Audio. It would need to agree with `PhoneSound` on who starts and stops the player, which is where an echo or a break would come from.

If a start was given up because nobody wanted the sound, and it is wanted again by then, `PhoneSound` starts once more. Otherwise Stop and Start in quick succession would leave Audio connecting forever.

### The player reports its end
`launch_owned` gets `on_exit`, as `launch` has. `PhoneSound` then checks whether its player still runs, and does the same right after a start, because the player can end before it is stored. Exit code 2 means `disconnected`. Another code means `could_not_start` (or `unlock_phone`) before the sound played, and `stopped` after. No other player starts by itself.

### `--require-audio` for the hidden player
It has nothing to do without sound. This also makes a running player good evidence.

### Two kinds of evidence for `playing`
While Audio is connecting, the sidecar reads `dumpsys audio` twice a second, and looks for an active recorder that the shell uses for the phone's output. If a phone prints something else, a player that still runs after 10 seconds counts as playing. *Alternatives:* a fixed delay alone makes every start slow or wrong. scrcpy's output would add a second log line that state depends on, against ADR-0003.

### Media buttons through `cmd media_session dispatch`
Three constant commands, chosen by an enum. *Alternative:* `input keyevent`. The app in the foreground gets the key first and can keep it. The request uses `repeat=False`, so a press that may have arrived is never sent again.

### An open stream means an open screen
`GET /devices/{serial}/audio/events` asks the phone what plays about once a second, only while the state is `playing`. The app opens the stream only while its Audio screen is open, so no other signal is needed, and a script gets the same. Each stream asks for itself; there is normally one.

The name of the app comes from `KnownApps`. If it isn't known, the stream lists the apps once in the background, as the Apps screen does, and uses the package if that fails.

### Titles stay out of logs
`NowPlaying.track` is left out of `repr`. Reading errors name the kind of problem only.

### Endpoints
`start`, `stop` and `button` are `POST` with typed bodies. A press while the sound isn't on is an `AudioOffError`, mapped to `409`. The Android version is read before the start, as Camera does.

### App
`features/audio/` follows the layers of ADR-0016. The bloc shows only what the stream says. A failed request adds a message, but never changes the state. It keeps following the last device after that is gone, so that the reason stays visible. The private stream reader of the devices repository moves to `core/data/` and is used by both. Clicks on media buttons are handled one after another.

## Risks / Trade-offs

- [A phone's maker changes the output of `dumpsys`] → What plays is hidden, all buttons stay enabled, and `playing` comes after 10 seconds.
- [The phone shows a recorder of another program that uses adb] → `playing` could come a moment early. If the start then fails, the state still becomes `ended`.
- [A press times out after it arrived] → The user sees a message and decides. Repeating it could skip two tracks.
- [Phones with several users print several sessions] → The first one is used, which is the main user's.
- [More polling over adb] → One short command a second, and only while someone looks.
- [`--require-audio` also affects windows] → If the phone refuses its sound, the window stays open without sound, as before.

## Migration Plan

Nothing is stored, so there is nothing to migrate. To roll back, revert the change.

## Open Questions

None. ADR-0018 records that sound may now play without a window, which changes one rule of ADR-0013. The rest of ADR-0013 stays in force.
