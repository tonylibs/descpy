## Context

Mirror and Dex are dedicated features (ADR-0009). Their settings build a grouped `Profiler`, which compiles to `ScrcpyOptions` for a serial (ADR-0010), and `ScrcpyLauncher` starts scrcpy without waiting for it. `GET /devices/{serial}/displays` shows how to run and parse a scrcpy listing. `ScrcpyOptions` already has `start_app`, but the Profiler doesn't.

These facts come from the scrcpy v5.0 source and from tests on 2026-12-22 on an Android 16 emulator with 22 apps, all of them system apps. Rows marked "Phone" come from a Samsung phone with Android 17 over Wi-Fi on 2026-12-23, with 172 listed apps.

| Fact | Source |
|---|---|
| `--list-apps` lists only enabled apps that can be launched. | `Device.java` |
| An app is printed as ` * ` (system) or ` - ` (user), the name padded to 30 characters, a space and the package. From 30 characters on, the package is on the next line. Java counts UTF-16 units. | `LogUtils.java` |
| Log lines come before the list. Lines end with CRLF on Windows. | Test |
| Listing took 5.9 to 7.9 seconds just after the emulator started (3 runs), and 1.8 and 2.3 seconds later. | Test |
| `--start-app` treats a leading `+` as "stop the app first" and `?` as "search by name". | `Controller.java` |
| scrcpy waits one second for the new display before it starts the app. If that isn't enough, it logs an error, starts no app and keeps running. The window then shows the phone's launcher. It happened in 1 of 2 runs just after the emulator started, and in none of 5 later. | `Controller.java`, test |
| Two apps can be open at once, each on its own display. | Test |
| Every scrcpy that connects, also to list something, copies its server to `/data/local/tmp/scrcpy-server.jar` and deletes that file once the server runs. Another scrcpy that starts in between fails with exit code 1. A listing deletes it before it starts to list. | `server.c`, `Server.java`, `CleanUp.java` |
| Of 10 pairs started 0 to 0.8 seconds apart, 3 lost the second window. None of 8 pairs did with `--no-cleanup`, which keeps the file. | Test |
| The file appears within 0.3 seconds of a start. It is gone after 0.4 to 1.4 seconds, and after up to 3.1 seconds when the emulator has just started. | Test |
| Listing took 1.0 to 3.2 seconds (4 runs, not just after a restart). A window appeared 1.1 to 1.6 seconds after the request. | Phone |
| The file appeared within 0.5 seconds and was gone after 0.7 to 1.2 seconds. Ten apps opened 0.4 seconds apart gave ten windows, each with its app. The last request was answered after 7.2 seconds. | Phone |
| scrcpy leaves out apps that Android has disabled, also those that are only "disabled until used". That state applied to 65 apps with a launcher entry, 64 of them installed by the user. The phone's own `auto_disabler` had set it, and the phone still showed the apps. | `Device.java`, phone |
| `--start-app` opened one of the 65 by its package. That woke it, and scrcpy then listed it with its name. | Phone |
| On stock Android 15, an app in the same state has no launcher entry for adb, and `--start-app` can't open it ("Cannot create launch intent"). | Emulator |
| `cmd package query-activities` returns the launcher entries. It gives the name of an app only as a resource number. Together with two `pm list packages`, it took 0.2 to 0.3 seconds. | Phone |
| By default, an app ends when its virtual display closes. | `virtual-display.md` |

## Goals / Non-Goals

**Goals:**
- List and open apps through use cases and ports (ADR-0006), with only a serial and a package from the client.
- A Default template that later user templates can sit next to.
- A grid that stays usable while a slow listing runs.

**Non-Goals:**
- Knowing whether an app really opened, or listing and closing open apps (DESCPY-8).
- Deciding whether a user template is tied to one app (open in DESCPY-4).
- Icons, and storing the app list on disk.

## Decisions

### 1. Endpoints: `GET /devices/{serial}/apps` and `POST /apps/run`

The list belongs to a device, like its displays. Running follows `/mirror/run` and `/dex/run`: the serial is in the body, and `202` means started. Both routes are in a new `api/routers/apps.py` behind `reject_web_pages`, so `devices.py` doesn't change.

A package has to match `^[A-Za-z0-9_.]+$` and have at most 255 characters. This keeps out `+` and `?`, which are valid in `--start-app` and mean something else. The parser uses the same pattern, so every listed app can be opened.

### 2. Parse by entries, not by columns

`parse_apps` in `ScrcpyAdapter` looks for the line that ends with `List of apps:`. After it, each line that starts with ` * ` or ` - ` begins an entry, which reaches to the next such line. The last word of an entry is the package, and everything before it is the name, with runs of whitespace joined to one space. This covers short names, wrapped names and names with a line break by one rule.

A log line that starts with `[server] `, `INFO: `, `WARN: ` or `ERROR: ` ends the list. An entry without a valid package is skipped and logged without its text. A blank name becomes the package. A repeated package is dropped. No header is an error, but an empty list isn't.

Alternative considered: *cutting at column 30.* It is wrong for names with emoji, which Java counts as two characters and Python as one.

### 3. Allow 30 seconds for a list

Displays have eight seconds. A listing came within 0.1 seconds of that with only 22 apps, and a real phone has many more. The sidecar's limit is therefore 30 seconds, and the API client gets its own limit of 35 for both new calls, because opening may list first.

### 4. Remember each device's apps in memory

Listing before every click would add seconds to it. The use cases share a port, `KnownApps`, that remembers the last list per serial. `ListApps` updates it, and `RunApp` lists only when the package isn't in it. It keeps the names too, for the window title (decision 11). An in-memory adapter in `infrastructure/apps/` implements it. `api/deps.py` keeps one object for the process, as it does for `SqliteBase`.

- An app that was uninstalled since the last list passes the check. scrcpy then opens a window without it. This is harmless, and Refresh corrects the list.
- After a restart of the sidecar, the first click lists again and takes longer. The spinner covers this.

Alternatives considered:
- *Ask the phone for one package through `adb shell pm`.* It is a second source for what an app is, and doesn't tell whether the app can be launched.
- *Trust the client's list.* The task asks for the check, and scripts use the API too.
- *Store the list in SQLite.* It would need a migration for data that is outdated on the next start.

### 5. The Default template is a Profiler, and the package is bound at launch

`domain/templates/entities.py` defines `DEFAULT_TEMPLATE`, a `Profiler` with a virtual display of the default size, the IME policy `fallback` and audio on. `RunApp` binds the serial and the package when it compiles. The package goes through a small `OptionsDecorator` around `build_options_compiler()`, which is the extension point that ADR-0010 and `ARCHITECTURE.md` describe.

The Profiler gets no `start_app` field. DESCPY-4 has yet to decide whether a template is tied to an app, and a field in the stored format would decide it here.

The task doesn't say what happens to the app when its window closes. The Default template lists no flag for it, so scrcpy's default applies and the app ends. Dex moves apps to the phone by default instead.

### 6. Errors

A package that isn't on the device raises the new `AppNotFoundError` in `domain/errors.py`, mapped to `404` in `_STATUS_BY_ERROR`. It isn't a `ToolError`, because no tool failed. The others are mapped already.

The app shows its own sentences instead of `detail`, as it does for device lists and saved settings, because `detail` names internal tools.

### 7. App state

- `deviceAppsProvider` is an auto-disposed `FutureProvider.family` by serial, like `deviceDisplaysProvider`. It loads on every visit, and saves the list in a second provider that lives as long as the app. The screen shows the new list, or else the saved one. It is watched only while the device and descpy are ready.
- The shown device is the target device, or else the one shown last. That keeps the tiles visible when the phone is unplugged.
- The launch notifier holds the packages that are opening and the app that failed last. It starts empty again when the serial or readiness changes. It follows the notifier rules in `AGENTS.md`, because several launches can be awaiting at once.
- **The spinner lasts at least three seconds.** `202` usually comes within a fraction of a second, but the window needs longer. Without the minimum, the spinner would flash, and users would click again and get two windows. The sidecar can't report when the window is there (ADR-0003), so this is an estimate.
- The filter is kept in a provider. The search text belongs to the screen, and starts empty on each visit.

### 8. App layout

- Apps is a third `AppMode`. It has no options, so its section takes the place of the Run section, below the devices.
- **Mode cards**: as many equal columns as fit without leaving one card alone in the last row. Three cards are side by side or stacked, and four are in one row, two rows or stacked. This also works with Camera's card.
- **Only visible tiles are built.** `HealthShell` takes slivers instead of one child, and the grid is a `SliverGrid`. A phone can have hundreds of apps, and the list is rebuilt with every letter typed. A scrolling grid inside the scrolling page would be the alternative, but it is awkward to use.
- The grid's tile height grows with the text scale. Names take at most two lines.
- **Filter**: `ChoiceGroup`, as for all other choices. The sketch in the task shows a drop-down, but the app has none, and three values fit.
- `core/ui/` gets `AppTextField`, a styled `RemixTextField`, and `LetterTile`, built on `NakedButton` with `ClickOfAnyLength`. The spinner is a `RemixSpinner`.
- **Tile colors** are new tokens in `AppTheme`, as pairs of background and letter color for each brightness. The pair is chosen by a sum over the package's characters, because `hashCode` isn't guaranteed to stay the same between runs.

### 9. Start scrcpy on a device only when the start before it is over

The first try on the emulator showed that opening two apps quickly can lose the second one, although the API answers `202`. In the same way, the list of screens and the list of apps can disturb each other just after the app starts.

`StartQueue` in `infrastructure/scrcpy/` therefore gives each start on a device its turn. If the last start was less than six seconds ago, the next one waits until one second after it, so that the file has been copied, and then until the file is gone. `ScrcpyAdapter` looks for the file with one `adb shell` command, which ends after about five seconds at the latest. A server that crashed may leave the file there. If adb fails, scrcpy starts anyway.

`ScrcpyAdapter` waits before every listing and launch, so this covers Mirror, Dex and Camera too. Because Camera may have to wait for up to nine seconds before it is watched for ten, `runCamera` gives up after 30 seconds instead of 20. `api/deps.py` keeps one queue for the process. Nothing waits for a whole listing, because a listing deletes the file before it starts to list. The wait doesn't count towards the limit of a listing. Starts on different devices don't wait for each other, and a missing tool is reported at once.

Alternatives considered:
- *A fixed gap.* This was tried first, with 1.5 seconds. Just after the emulator started, a listing still failed, and one of three windows was missing after five quick requests. The file was there for up to 3.1 seconds, so a safe gap would slow down every second start.
- *Start again after exit code 1.* The sidecar would have to watch each process, and a real failure would be known later.
- *`--no-cleanup`.* scrcpy would also stop restoring the phone's settings, such as staying awake.
- *Waiting only in the app.* Scripts use the API too.

### 10. Ask adb for the apps that are asleep

On the project owner's phone, more than a quarter of the apps were missing, because scrcpy lists only enabled apps. After scrcpy's list, `ScrcpyAdapter` therefore asks adb for the launcher entries and the disabled packages, in one command. A package in both is asleep. `infrastructure/adb/sleeping_apps.py` has the command and its parser.

Asking for launcher entries also gives the right answer where a disabled app can't be opened: stock Android leaves it out. If adb fails or takes more than four seconds, the other apps are listed without them, and a warning is logged.

The list marks them with `asleep`, and puts them last, because dozens of packages that start with `com.` would otherwise stand between the names.

Alternatives considered:
- *Only a hint to open such apps on the phone.* The user would have to pick up the phone for each one.
- *Take the whole list from adb.* No app would have a name.
- *Enable the apps with `pm enable`.* It isn't needed, and would change the phone without being asked.

### 11. The window title is the app's name

scrcpy's default title is the phone's model, so the windows of several apps look the same in the taskbar. `app_options` therefore sets the `title` of the Profiler's `window` group to the app's name. It isn't part of the Default template, because a template doesn't know the app.

- **The name comes from `KnownApps`,** not from the request, which still has only a serial and a package.
- **A sleeping app shows its package,** which is its name in the list. Listing again after it woke would add seconds to opening it. After a Refresh, the next window has the name.
- **The name can hold anything,** because the maker of the app chose it. It is one argument, `--window-title=<name>`, started without a shell, so it can't add a flag. NUL would fail the validation and an extremely long name would exceed the longest command that Windows allows, so NUL is removed and the title is cut at 200 characters. Otherwise a name could keep an app from opening that could be opened before.
- **A batch file is an exception.** Releases start `scrcpy.exe`, but on a developer's `PATH`, scrcpy can be a `.cmd` or `.bat` wrapper. Windows runs that with cmd.exe, where a name such as `x" & calc & rem` would start a program. `ScrcpyAdapter` therefore replaces the characters that are special to cmd.exe by spaces, only for a batch file.

Alternative considered: *take the name from the client.* Another field would have to be checked, and scripts would have to send it.

## Risks / Trade-offs

- **The path of the file is internal to scrcpy.** If a later version changes it, the wait ends at once and quick starts can fail again. → scrcpy is pinned, and the path is one constant next to its source. Check it on an upgrade.
- **A copy that takes longer than a second**, for example over a slow Wi-Fi connection, isn't noticed, and neither is a scrcpy that was started outside descpy. → The test by hand on a real phone opens apps quickly one after another.
- **Many quick starts add up.** Each waits for the one before it, usually about a second. The app gives up on Mirror and Dex after 10 seconds, although they may still start. → Rare: it takes several starts at once on a slow phone.
- **scrcpy may open the window without starting the app** when the phone is slow to create the display. The sidecar can't see it: scrcpy keeps running, and ADR-0003 rules out reading its log. → The window shows the launcher, and clicking the tile again usually works. The test by hand counts how often it happens on a real phone. If it is common, take it up with the sessions API.
- **Sleeping apps have no name** until they were opened once, and search finds them only by package. → The moon and the note explain it. A program of our own on the phone could read the names, but ADR-0001 rules that out.
- **Opening a sleeping app wakes it on the phone**, as tapping it there does. The phone may put it back to sleep later. → Accepted: it is what the user asks for.
- **Sound with several apps open plays more than once.** scrcpy captures the sound of the whole phone, so every window plays it. On the phone, two app windows gave an echo, which stopped when one was closed. → Known limit, accepted by the project owner for this change. A later change should let only one window per device play sound.
- **Opening the same app twice** moves it to the new window, and the first window stays open without it. The phone did this with its calculator. → The project owner decides if it is a problem.
- **Phones differ in their support for virtual displays**, and some apps refuse to run there. → The same holds for Dex. The user sees an empty window.
- **Stopping the sidecar during a listing takes up to 30 seconds**, because uvicorn waits for the open request. → Accepted: it is rare and bounded.

## Migration Plan

Nothing is stored, so there is no migration, and going back to an older version needs no steps. The sidecar and the app ship together.

## Open Questions

None that block the work. The two assumptions to confirm in review are that an app ends when its window closes (decision 5), and that the spinner lasts at least three seconds (decision 7).

No in-force ADR needs to be revisited.
