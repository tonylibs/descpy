## Why

To use one phone app on the PC today, the user has to open Mirror or Dex and find the app there. The pinned scrcpy 5.0 can already list a phone's apps and start one in its own window, but descpy doesn't offer it. The UX for an Apps screen was agreed on 2026-12-22, and user templates (DESCPY-4, 5 and 7) build on it.

This change implements [DESCPY-21](https://app.notion.com/p/43e2f73e4fd9815e8266f2379fdcdce8).

## What Changes

- Add **Apps** as a mode next to Mirror and Dex. For the chosen device it shows the apps in a grid of colored letter tiles, with a count, search by name or package, a User / System / All filter (User by default) and Refresh.
- Open an app in its own window with one click. Several apps can be open at once.
- Add the built-in **Default** template, defined in code and never stored: a new virtual display with the phone's size and density, audio on, full control, the keyboard on the phone and system decorations on.
- Add `GET /devices/{serial}/apps`, which lists the apps that can be opened, with name, package and kind (user or system). Apps that the phone has put to sleep are included and marked. They have their package as name until they are opened.
- Add `POST /apps/run`, which takes only a serial and a package, and opens only packages that are in the device's app list.
- Show the last list at once on later visits while a new one loads, and explain every other state: first load, no match, failure with Retry, and a device or service that isn't ready.

Out of scope: real app icons (DESCPY-22), user templates and options for opening an app (DESCPY-4, 5 and 7), tracking or closing open apps (DESCPY-8), and keeping the app list after descpy is closed.

## Capabilities

### New Capabilities

- `apps`: Listing a device's apps, opening one in its own window with the built-in Default template, keeping both endpoints from web pages, and the Apps screen in the app.

### Modified Capabilities

None. The `mirror` spec names Mirror and Dex as built-in modes, and that stays true. The Default template uses the Profiler's existing groups and its documented extension point.

## Impact

- **Sidecar**: new `apps` packages in `domain/`, `application/` and `infrastructure/`, the Default template in `domain/templates/`, app listing in `ScrcpyAdapter`, a new router, schemas and providers, and a new domain error, answered with `404`. No table and no migration.
- **App**: new `lib/features/apps/`, a `DeviceApp` model and two methods in the API client, a search field and a tile in `lib/core/ui/`, and a third mode in `app.dart`. `HealthShell` takes slivers, so that only visible tiles are built.
- **API**: two new endpoints that reject web pages. No breaking changes. Mirror, Dex and the list of displays wait, usually about a second, when another scrcpy has just started on the same device.
- **Dependencies**: none.
- **Docs**: the three READMEs, `descpy-api/ARCHITECTURE.md` and `AGENTS.md`.
- **Overlap**: Camera (DESCPY-20, in progress) also adds a mode card, a domain error, a router and two API client methods. The open PR [tonylibs/descpy#22](https://github.com/tonylibs/descpy/pull/22) changes `app.dart` and `health_shell.dart`. No spec requirement is changed by more than one of them, so they can merge in any order, and whoever merges later resolves small conflicts.
