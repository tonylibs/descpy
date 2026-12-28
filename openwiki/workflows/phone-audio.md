---
type: workflow
title: Playing and following phone audio
description: How Audio starts and follows phone sound through the Flutter app and sidecar, shares a hidden scrcpy player with windows, controls media playback, and reports terminal states.
tags: [audio, flutter, sidecar, scrcpy, adb, sse]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T18:33:44.769Z
sources:
  - id: openwiki-source-b3477679e7e1b8711d9a91b2
    resource: repo://descpy-api/src/descpy_api/api/routers/audio.py
  - id: openwiki-source-d9c85343e0769308c7f394d8
    resource: repo://descpy-api/src/descpy_api/api/schemas/audio.py
  - id: openwiki-source-8c95f09476614d130464f8df
    resource: repo://descpy-api/src/descpy_api/application/audio/follow_audio.py
  - id: openwiki-source-c996b5571ade4551121d5e37
    resource: repo://descpy-api/src/descpy_api/application/audio/press_media_button.py
  - id: openwiki-source-20eba0f7ae0db1817f737537
    resource: repo://descpy-api/src/descpy_api/application/audio/start_audio.py
  - id: openwiki-source-6114e7ddbb40754e8b7d18ec
    resource: repo://descpy-api/src/descpy_api/domain/audio/entities.py
  - id: openwiki-source-a6b27cebdb1793d7adb894ed
    resource: repo://descpy-api/src/descpy_api/infrastructure/adb/media_session.py
  - id: openwiki-source-3f761bf07abbad8e749d3bad
    resource: repo://descpy-api/src/descpy_api/infrastructure/adb/recordings.py
  - id: openwiki-source-2319b5cdb197fef1df8b0063
    resource: repo://descpy-api/src/descpy_api/infrastructure/scrcpy/phone_sound.py
  - id: openwiki-source-c3abb583e700f2938b9fa572
    resource: repo://descpy-app/lib/features/audio/domain/sound_status.dart
  - id: openwiki-source-25cde7b8e5a43e3d18440375
    resource: repo://descpy-app/lib/features/audio/presentation/bloc/audio_bloc.dart
  - id: openwiki-source-e941014acd9a93664cc985de
    resource: repo://descpy-app/test/features/audio/presentation/bloc/audio_bloc_test.dart
  - id: openwiki-source-01b60757a303203ef891634a
    resource: repo://docs/adr/0018-play-phone-sound-without-a-window.md
generated: { by: "openwiki/0.11.0", at: "2026-12-28T18:33:44.769Z" }
---

# Playing and following phone audio

Audio plays a selected phone’s output on the computer without opening a phone window. It is a sidecar capability, not a UI-owned session: closing the Audio mode stops its visible follow but does **not** send a stop request, so sound can continue until the user stops it, the last sound-consuming window closes, or the player ends. This complements [launching sessions](launching-sessions.md) and the sidecar model in [the Flutter app](../architecture/flutter-app.md) and [the sidecar](../architecture/sidecar.md).

## Ownership and the one-player rule

`PhoneSound` owns both Audio state and the hidden player for each device. Mirror, Dex, and app windows are deliberately silent; Audio and every sound-enabled window share one hidden, no-video, no-window, no-control scrcpy player. Sharing avoids the echo that would result if multiple scrcpy processes each captured the device’s complete output.

A window counts as a reason to keep that player alive independently of Audio. Therefore stopping Audio changes Audio to `off`, but does not stop playback when a window is still using it; status then says `window_plays: true`. Conversely, Audio can keep the player alive with no window. The player ends only when neither Audio nor any window wants it, or when it exits. This boundary means the Flutter client must follow sidecar state rather than infer it from the mode lifecycle.

The sidecar makes windows silent and constructs its audio-only player with `--no-video`, `--no-window`, `--no-control`, and `--require-audio`. `--require-audio` prevents a process from continuing silently when the phone refuses audio. See [the shared player implementation](../../descpy-api/src/descpy_api/infrastructure/scrcpy/phone_sound.py) and [ADR-0013](../../docs/adr/0013-play-phone-sound-with-one-hidden-scrcpy.md) / [ADR-0018](../../docs/adr/0018-play-phone-sound-without-a-window.md).

## Start, follow, control, and stop

```mermaid
sequenceDiagram
    participant Flutter
    participant Api as Sidecar API
    participant Sound as PhoneSound
    participant Scrcpy
    participant Adb as adb

    Flutter->>Api: POST audio start
    Api->>Sound: turn sound on
    Sound->>Scrcpy: start hidden player
    Api-->>Flutter: 202 accepted
    Flutter->>Api: GET audio events
    Api->>Sound: follow status
    Sound->>Adb: check audio capture
    Sound-->>Api: connecting or playing update
    Api-->>Flutter: SSE status and now playing
    Sound->>Adb: poll media session while playing
    Flutter->>Api: POST audio button
    Api->>Adb: dispatch one media button
    Adb-->>Api: result or failure
    Flutter->>Api: POST audio stop
    Api->>Sound: turn off Audio
    Sound->>Scrcpy: stop only if no window needs it
    Sound-->>Api: off or window plays update
    Api-->>Flutter: SSE status
```

This sequence shows the normal control path and the asynchronous status path.

A start acceptance is not proof that sound is playing; the SSE feed supplies the outcome.

### Target and follow lifecycle in Flutter

`HttpAudioRepository` maps the typed repository operations to `POST /audio/start`, `POST /audio/stop`, and `POST /audio/button`, and follows `GET /devices/{serial}/audio/events` as a sidecar-event stream. `AudioBloc` follows sound only for the current healthy target while Audio is open. It keeps target monitoring beyond visibility, but only moves the visible state while open; it switches to the selected device and cancels the sound follow when closed without calling `stopAudio`.

Start is locally shown as connecting until an event arrives. A stop requested while a start is outstanding waits for that start to settle before posting stop, preventing a late start from leaving sound on. Button events are processed in click order. The UI exposes controls only when the sidecar reports `playing`; it renders `connecting`, terminal explanations, and the note that sound continues for an open window.

When the event stream errors or ends, the bloc keeps its last displayed state and reconnects after one second. It asks the health monitor for one check per interruption, not on every retry; a successful event clears a prior interruption error. A sidecar-unreachable error is not shown as a user-facing stream error, while other sidecar failures are rendered through the standard launch-error message.

### Sidecar HTTP and SSE semantics

The sidecar accepts a device serial in each command. `POST /audio/start` returns **202 Accepted**, which means the start was requested rather than that playback has begun. It rejects Android releases below Android 11 / API 30 with 409, reports an unresponsive device as 502, and reports unavailable scrcpy or adb as 503. Repeating start while Audio is already on is harmless.

`GET /devices/{serial}/audio/events` sends the current status first and then sends a new update only after the observable update changes. It remains open until the client disconnects or the sidecar stops; closing it removes the sound follow and stops media-session polling. While state is `playing`, the sidecar polls now-playing information about once per second. It does not poll while audio is off or connecting.

`POST /audio/stop` returns 204 and is harmless when already off. `POST /audio/button` accepts only `previous`, `play_pause`, or `next`, and only while sound state is `playing`; otherwise it returns 409. The sidecar dispatches a headset-style `cmd media_session` command through adb. A failed dispatch is deliberately **not retried**, because the phone may have received it and a repeat could skip another track; the response instead says that the press may not have reached the phone.

## State, evidence, and terminal outcomes

```mermaid
stateDiagram-v2
    [*] --> off
    off --> connecting: Audio start
    connecting --> playing: capture evidence or timeout
    connecting --> off: Audio stop
    playing --> off: Audio stop
    connecting --> ended: start failure or disconnect
    playing --> ended: player exits
    ended --> connecting: Audio start
```

This state diagram shows the Audio state, separately from whether a window still wants the shared player.

The state machine is the Audio state held by `PhoneSound`; an open window can keep the shared process alive even while this state is `off`.

The sidecar reports four states: `off`, `connecting`, `playing`, and `ended`. `ended` has one of these terminal reasons:

- `could_not_start` when startup fails on supported Android versions;
- `unlock_phone` when an Android 11 device fails to start, because capture on that release requires the phone to be unlocked at startup;
- `disconnected` when scrcpy exits with its disconnected exit code; or
- `stopped` when an already-playing player exits for another reason.

`playing` is not asserted merely because a process was launched. The sidecar repeatedly checks `dumpsys audio` for an active shell (`uid:2000`) `REMOTE_SUBMIX` capture; once that is observed, it is proof of playback. If the check cannot be read or parsed as expected, the player is treated as playing after ten seconds provided it is still running. If the player exits while connecting, the configured start-failure reason wins. A player that ends is forgotten and is **not** automatically restarted; a later window start can try again.

## Now-playing data and privacy

While playback is confirmed, adb reads `dumpsys media_session` to identify the app that receives headset media buttons, its playback state, supported controls, and a normalized track description. No media session—or an active phone call—produces no now-playing item. The app name is resolved from known apps; while the app list is being refreshed, the update may temporarily lack the name, and if resolution fails it falls back to the package identifier.

Track metadata is sensitive. The parser limits it to the display value and marks the track field non-representable in Python object logging; parsing failures use generic errors rather than phone output, and follow failures log only those generic errors. It is not persisted by this workflow or included in error messages. UI state stringification also excludes the track. Treat any new logging, persistence, diagnostic, or error formatting around `NowPlaying` as a privacy-sensitive change.

## Operational implications

- Audio needs source-supported Android 11 or later. Android 11 has the additional unlock-at-start constraint described above; do not infer unsupported checks for later Android releases.
- Device and tool readiness should be understood through [device tracking](device-tracking.md), [adb-server integration](../integrations/adb-server.md), and [scrcpy processes](../integrations/scrcpy-processes.md). A 202 start still requires following SSE to learn whether the player reached `playing` or `ended`.
- Audio mode closure is not a cleanup signal for sound. The UI may stop watching, but only an explicit stop, removal of every window demand, player exit, or sidecar shutdown changes the process lifecycle.
- Because media-button delivery is non-idempotent, neither the sidecar nor a caller should automatically retry a failed control request.
