# Design

## Context

See [proposal.md](proposal.md) for motivation and [the spec](specs/app-health/spec.md) for requirements. What shapes the approach:

- `resolve_tool()` and `get_scrcpy_version()` already cover every failure the check needs. They raise `ToolUnavailableError` or `ToolExecutionError`, whose messages name the tool, so those messages can be logged but not returned.
- Tool code must not know about HTTP, and features in the app must not import from each other (AGENTS.md).
- `MirrorScreen` currently owns the `Scaffold` and the app title. The health status and the service-down view have to wrap it.
- The app runs with Riverpod's automatic retry turned off in `main.dart`. The installed version is 3.5.0.

## Goals / Non-Goals

**Goals:**
- One place in the API that turns tool errors into user-facing text.
- One readiness signal in `core/` that later screens (devices, templates, sessions) can reuse.

**Non-Goals:**
- A list of components in the response. Clients that need tool details use `GET /scrcpy/version`.
- Localized text, caching or polling.
- The read-only `--version` diagnostics that ADR-0001 lets Flutter run while the sidecar is down. They belong with sidecar supervision (DESCPY-14).

## Decisions

### D1. An unhealthy check responds `200`
The check itself worked, and its answer is in `healthy`. The app can then keep three cases apart: an answer (healthy or not), an error from the service, and no answer.
*Alternative:* `503` when unhealthy, as load balancers expect. Rejected: nothing like that calls the sidecar, and the app would have to tell an unhealthy `503` from a failing service.

### D2. Run the real version check
`GET /health` calls `resolve_tool("scrcpy", settings)` and then `get_scrcpy_version()`. That also catches a file that exists but doesn't run, such as one that is corrupt or blocked by antivirus software.
*Alternative:* only check that the file exists. Faster, but it would report "Ready" for a broken binary.

The check takes up to the existing five-second limit. The app's ten-second request timeout already allows for that.

### D3. Map errors to text in the router
`routers/health.py` holds the `HealthResponse` model (`healthy: bool`, `reason: str | None`, `hint: str | None`) and a table from `ToolError` subclass to reason and hint, like `_STATUS_BY_ERROR` in `routers/errors.py`. The route catches `ToolError` itself, so the app-wide 502/503 handlers don't apply. Other exceptions stay a `500`, which the app handles (D6). A test goes through the `ToolError` subclasses and fails if one has no text.

The path and the version are deliberately left out of the response.

### D4. Log with the standard `logging` module
The route logs one warning with the error message, the configured manifest path and `exc_info`, so that the cause is included, for example the JSON error of a broken manifest. The `ToolError` messages already leave out raw tool output. No logging configuration is added: without one, Python prints warnings to stderr. A manual check confirms that they appear under `fastapi dev`.

### D5. App structure
```
lib/core/api/health_report.dart            # sealed: Healthy | Unhealthy(reason, hint)
lib/core/health/health_providers.dart      # healthProvider, canMirrorProvider
lib/features/health/health_shell.dart      # Scaffold, header, banner or service-down view
lib/features/health/health_status.dart     # dot and text
lib/features/health/health_banner.dart
lib/features/health/service_down_view.dart
lib/features/health/retry_button.dart      # shared by the banner and the service-down view
lib/features/health/status_colors.dart     # see D9
```
- `SidecarApi` gets `fetchHealth()`. `HttpSidecarApi` parses the body and throws `SidecarResponseException` for a malformed one, including an unhealthy body without a reason or hint.
- `healthProvider` is a `FutureProvider<HealthReport>`. `canMirrorProvider` is a `Provider<bool>` derived from it. Both are in `core/`, so the mirror feature can disable its button without importing the health feature.
- `app.dart` builds `HealthShell(child: MirrorScreen())`. `MirrorScreen` loses its `Scaffold` and title and becomes page content.

*Alternative:* put the banner and status inside `MirrorScreen`. Rejected: that needs a cross-feature import, and every later screen would repeat it.

### D6. Map health state to views

| `healthProvider` state | Header | Page |
|---|---|---|
| Loading, no earlier result | Checking… | Page, actions disabled |
| `Healthy` | Ready | Page, actions enabled |
| `Unhealthy` | Issue | Banner and page, actions disabled |
| `SidecarUnreachableException` | App name only | Service-down view |
| Any other error | Issue | Banner with general text and page, actions disabled |

- Retry calls `ref.invalidate(healthProvider)`. Riverpod keeps the earlier data or error, with `isLoading` set, until the new result arrives. The view therefore doesn't flicker, and `isLoading` disables Retry.
- An `AsyncError` can still carry the value of an earlier success. Both the shell and `canMirrorProvider` must match the error case before they read the value. Otherwise the app would stay "Ready" after the service stops.
- `healthProvider` calls the API client itself, so a `SidecarException` arrives unwrapped. Only a failure to create the client comes wrapped in a `ProviderException`, and that belongs in the "any other error" row.

### D7. Check again after a failed launch
`MirrorLaunchNotifier.launch()` invalidates `healthProvider` when the launch fails. Its `build()` watches `canMirrorProvider`, so a change in readiness also clears the last launch message. Without that, "sidecar not reachable" would still be next to the button after a successful Retry.

If readiness changes while a launch is pending, its result is outdated and must not be shown. `launch()` checks `ref.mounted` after its `await`, on the `ref` it stored at the start. Riverpod 3.5.0 reuses the notifier and gives it a new `ref` on each rebuild, so `this.ref.mounted` would always be true.

`/poc/mirror` is temporary, but this rule isn't: the sessions feature needs the same behavior.

### D8. Remove the version card
`ScrcpyStatusCard`, `scrcpyVersionProvider` and `fetchScrcpyVersion()` are deleted. The card names the tool, shows raw errors, and would repeat the health status. Keeping the client method would leave unused code.

### D9. Status colors
Material's `ColorScheme` has no success or warning color. The green and amber are defined once, in a small class with light and dark values that contrast enough with their background. The status always has text as well, and the banner is announced to screen readers when it appears.
*Alternative:* a `ThemeExtension`. Rejected: only the health feature uses these colors, and it needs more code.

## Risks / Trade-offs

- [The app says "Ready" although adb is missing or no device is connected] → Accepted for now. DESCPY-2 adds adb to the check and shows devices. The response format doesn't have to change for that.
- [A component breaks while the app is open, and "Ready" stays] → The next failed session action runs the check again (D7). Polling would start a process every few seconds.
- [A slow first start, for example during an antivirus scan, exceeds the time limit] → The hint for that case starts with "Try again", and Retry is right there.
- [A developer without scrcpy on `PATH` is told to reinstall descpy] → The sidecar log names the real cause, and the READMEs say so.
- [The Dart and Python models can drift apart, because no test compares them] → Change both in one PR and test both against the same example bodies.
