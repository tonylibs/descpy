# Files

- [App and sidecar lifecycle](app-and-sidecar-lifecycle.md) - How a Windows release starts, probes, restarts and ends its own sidecar, how development differs, and how health reaches the user.
- [Live device tracking](device-tracking.md) - Traces attached-device state from adb tracking through the sidecar SSE endpoint to Flutter monitoring, target selection, reconnection, and feature readiness.
- [Launching Mirror, Dex, Camera and apps](launching-sessions.md) - How Flutter-originated launches become typed sidecar requests and scrcpy processes, including template selection, app validation, and observed startup failures.
- [Playing and following phone audio](phone-audio.md) - How Audio starts and follows phone sound through the Flutter app and sidecar, shares a hidden scrcpy player with windows, controls media playback, and reports terminal states.
