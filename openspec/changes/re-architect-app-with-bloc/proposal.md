# Proposal

## Why

The app grew from one screen to four modes, and its logic now lives in about 25 small Riverpod providers that watch each other. What happens after a click or a lost connection is spread over provider rebuilds, `autoDispose` and `ref.mounted` checks, which is hard to follow and has needed several written warnings in `AGENTS.md`. The models mix three concerns as well: what a setting means, how it is written as JSON, and what its label says. The planned sessions and templates screens will add more of this, so moving to blocs in clean layers is cheapest now.

## What Changes

- **Layers**: the app gets the same inward layers as the sidecar (ADR-0006): domain, application, data and presentation. Each feature has its own domain, data and presentation. Shared code in `core/` is split in the same way.
- **State**: every piece of app state moves into a Bloc or a Cubit. A Bloc handles named events where work can overlap (health, devices, Mirror, Dex, Camera, Apps). A Cubit holds a plain choice (the mode and the app filter).
- **Shared state**: health and the device list, which several screens need, move into two application services that blocs subscribe to. Blocs never know each other.
- **Sidecar access**: the one API class for all features is split. Each feature declares the repository that it needs and implements it on a small shared HTTP client. JSON moves out of the models, and so do labels.
- **Dependency injection**: Riverpod stays, but only to create and replace dependencies. It no longer holds state, and widgets, blocs and repositories no longer use it.
- **Automated check**: a new test fails when code crosses these boundaries, as `test_architecture.py` does for the sidecar.
- **Rules for later screens**: a new ADR, and updated app sections in `AGENTS.md` and `descpy-app/README.md`.

What the user sees and can do doesn't change.

Out of scope:

- Any change to the sidecar, its API, or the requests that the app sends.
- New screens, texts, settings or styles.
- Saving app state between runs, and undo.
- Separate packages per layer. Folders and the check are enough for one app.
- A shared base class for the Mirror, Dex and Camera blocs. ADR-0009 keeps these features separate.

## Capabilities

### New Capabilities
- `app-architecture`: how the app's code separates rules, sidecar access, state, widgets and dependency injection, so that contributors can add and test a feature without a device, a sidecar or a running app. It is the counterpart of `api-architecture`.

### Modified Capabilities
<!-- None. The requirements of app-health, devices, mirror, dex, camera, apps, sidecar-lifecycle and app-appearance hold unchanged. -->

## Impact

- **App code**: nearly every file in `descpy-app/lib/` outside `core/ui/` moves or changes. `core/ui/` stays, except `launch_bar.dart`, which uses Riverpod's `AsyncValue`. `SidecarProcess` and `SidecarLog` move without a change in behavior.
- **Tests**: the four provider test files are rewritten for services and blocs, with every case kept. The API tests keep their cases and expectations, and create the class of their feature instead of `HttpSidecarApi`. The widget tests keep their expectations, and only their setup changes.
- **Dependencies**: adds `flutter_bloc`, `bloc_concurrency` and `equatable`. Keeps `flutter_riverpod` and `riverpod_lint`. No code generation.
- **CI and release**: no new steps, because the check runs in `flutter test`.
- **Work in progress**: the launcher icons of [tonylibs/descpy#29](https://github.com/tonylibs/descpy/pull/29) have landed and are part of this plan. [tonylibs/descpy#32](https://github.com/tonylibs/descpy/pull/32) plans a change to the sidecar only.
