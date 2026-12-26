## Context

`POST /apps/run` opens every app with `DEFAULT_TEMPLATE`, a `Profiler` in `domain/templates/entities.py`. `app_options` compiles it (ADR-0010) and adds the package and the window title. `api/routers/templates.py` is an empty router that was reserved for this change. Mirror, Dex and Camera show the usual path for settings: typed choices, a table with one column per choice, `from_stored()` with a fallback per field, and `to_profiler()` (ADR-0009).

The project owner agreed on the options, the layout and their wording in the task on 2026-12-27. This document covers how to build them.

These facts come from the scrcpy v5.0 source and its help text. Rows marked "Spike" were tried with this project's code, without a device. Rows marked "Galaxy S25 Ultra" were tried on that phone, over Wi-Fi.

| Fact | Source |
|---|---|
| `--flex-display` needs `--new-display` and control, and refuses `--window-width`, `--window-height` and `--crop`. | `cli.c` |
| Without a size, a flexible display starts with 1280x960 at 160 dpi. | `cli.c` |
| `--max-size` limits the flexible display itself, and doesn't keep its ratio. The limits of the phone's video encoder do the same. | server |
| The first window is made smaller, with its ratio, to fit the usable area of the screen. The display keeps its size until the user resizes the window, because scrcpy ignores the resize before the window is shown. With `--flex-display`, it then cuts off what doesn't fit, unless `--render-fit=letterbox` is set. | `screen.c`, Galaxy S25 Ultra |
| `--start-app=+<package>` stops the app on the whole phone first, so also in another window. | `Controller.java` |
| `--keep-active` needs control. | `cli.c` |
| A table with `AUTOINCREMENT` doesn't reuse the id of a deleted row, and `ON DELETE SET NULL` clears the picked template. | Spike |
| `ScrcpyOptions` compiles all flags of the spec, and `sound_only` keeps none of the new ones. | Spike |

## Goals / Non-Goals

**Goals:**
- Default and user templates are the same type and take the same path to scrcpy.
- A client can only choose from named choices, never set a scrcpy flag.
- Apps still open with Default when the database is broken.

**Non-Goals:**
- Duplicating a template (DESCPY-7).
- Templates for Mirror, Dex or Camera, or templates tied to an app or a device.
- Changing windows that are already open.

## Decisions

### 1. A template is a set of named choices

`domain/templates/entities.py` gets `TemplateSettings`, a frozen dataclass with one `StrEnum` per choice and `audio: bool`, and `AppTemplate` with an `id`, a `name` and its settings. `TemplateSettings()` is the Default. `to_profiler()` turns the choices into a `Profiler`, as Mirror's settings do. The numbers behind a choice, such as 1280x800 for `tablet`, are only in this file. The API, the database and the app know the names.

Alternative considered: *store the `Profiler` as JSON*, which ADR-0010 names as a possible use. Changing what "Phone" or "Balanced" means would then not reach saved templates, the form would have to guess the choice from numbers, and a stored flag would need a policy of its own. ADR-0017 records this choice, because later kinds of templates will follow it.

### 2. Two tables, one column per choice

Migration `0004` adds:

| Table | Columns |
|---|---|
| `app_templates` | `id` (`AUTOINCREMENT`), `name`, `name_key` (unique), `starting_size`, `on_close`, `on_open`, `keyboard`, `audio`, `quality` |
| `app_template_selection` | one row; `template_id`, nullable, refers to `app_templates` with `ON DELETE SET NULL` |

Default has no row. Its `id` is `0` in the API, and `NULL` in `app_template_selection`, so deleting the picked template picks Default in the same transaction. Ids are never reused: otherwise a script that kept an old id would open an app with another template. A stored choice that this version doesn't know falls back to Default's value for this field.

Alternative considered: *a flag `selected` on each template.* It allows two picked templates, and picking takes two updates.

### 3. The picked template is kept by the sidecar

The sidecar owns app data (ADR-0001), and it alone can clear the choice when the template is deleted. `POST /apps/run` doesn't use the picked template: a script that sends no `template_id` always gets Default, whatever is picked in the app.

### 4. Names are compared by a key

The name is trimmed and has 1 to 40 code points without control characters. `name_key` is the NFC form after `casefold()`. The unique constraint on it decides, not a check before writing, so two clients at once can't both succeed. The repository turns that `IntegrityError` into `TemplateNameTakenError`. The key of "Default" is refused before the database is asked.

### 5. Endpoints

| Endpoint | Success | Errors besides `403`, `422` and `503` |
|---|---|---|
| `GET /templates` | `200`, `{templates, selected_id}` | |
| `POST /templates` | `201`, the template | `409` name taken |
| `PUT /templates/{id}` | `200`, the template | `404`, `409` |
| `DELETE /templates/{id}` | `204` | `404` |
| `PUT /templates/selected` | `204` | `404` |
| `POST /apps/run` | `202` | also `404` for an unknown template |

`/templates/selected` is declared before `/templates/{id}`. Path ids start at 1, which protects Default without a rule in the use case. Ids are strict integers that fit in 64 bits, because SQLite raises an error for larger ones. All bodies use `extra="forbid"` and a strict boolean. `PUT` needs every field, so that an old client can't reset a field that it doesn't know. `TemplateNameTakenError` and `TemplateNotFoundError` are not `ToolError`s, and are mapped in `api/errors.py`.

### 6. Opening an app looks up the template first

`RunApp.execute(serial, package, template_id)` gets the template from a `TemplateRepository` port, then does its existing checks. For `0` or no id it doesn't touch the database. An unknown id is an error, because opening with Default instead would silently ignore what the user chose.

Restart is the `+` before the package. It is added in `StartAppDecorator`, next to the package, because `Profiler` doesn't know the app. The package itself is checked as before, so a client still can't send a `+`.

### 7. Profiler: a flexible display and keep-active

`VirtualDisplayConfig` gets `flex` and `DeviceConfig` gets `keep_active`, both off by default, so Mirror, Dex and Camera compile to the same arguments as before. `flex` also sets `--render-fit=letterbox`: on a PC with a screen of 1920x1080, the windows of 1080p and 1440p start smaller than their display, and would show only a part of the app. The `Profiler` refuses `flex` together with a window size, so that the mistake shows in a test and not as a scrcpy that ends at once. It has no settings for a crop or for turning control off, the other two that scrcpy refuses.

### 8. No system decorations

With system decorations, a Samsung phone shows its taskbar and status bar in the window of every app, which takes room and squeezes the clock at the width of a phone. So every template turns them off. The keyboard still shows where the template says, because its policy is always set. Without the taskbar there is no Back button in the window, but scrcpy goes back on a right-click. Going back from the first page of an app leaves the window black until it is closed, where the phone's desktop showed before. Dex keeps the decorations, because it shows a desktop.

### 9. Quality never sets a size

Mirror's presets limit the size of the picture. With a flexible display, that would shrink the display and change the layout of the app. Templates take only the bit rate and the frame rate from them. The values are repeated and not shared, because the two may change for different reasons.

### 10. App: one bloc, inside the Apps feature

Templates stay in `features/apps/`, because features may not import each other and only this screen uses them. `TemplatesBloc` holds the list, the picked `id`, and the open editor with its draft, status and name error. `AppsBloc` doesn't know it (ADR-0016): the widget passes the template in `AppOpenRequested(app, template)`, and a failure keeps both for Retry. A `BlocListener` loads the templates again after such a failure.

`TemplatesRepository.save` returns either the saved template or "name taken", so that the bloc doesn't see status codes. For this, `SidecarResponseException` gets the status code, and `SidecarClient` gets `put` and `delete`.

Picking changes the state at once and then saves it. If saving fails, the choice stays for this run with a message, because it still works. An app that opens with Default sends no `template_id`, so it works even if templates could never be loaded.

Assumption: only saving a *new* template picks it. The task says so for "+ New template". Editing another template than the picked one shouldn't change what the next click does.

### 11. App: picker, menu and panel

- **Picker**: a `NakedPopover` with one `SelectableRow` per template and an `AppIconButton` for editing. A menu can't hold a second button per row. The summary below comes from a function on the template, so the tile menu and tests can use it too.
- **Tile menu**: the same popup as the picker's, `AppPopup` on a `NakedPopover`. `NakedMenu` and `RemixSelect` ignore a click on an item that is held for half a second or longer. It opens at the pointer on a right-click, and at the tile with the context menu key and Shift+F10. `LetterTile` gets one callback for both.
- **Panel**: a dialog route that slides in from the right, 420 wide, or the full width below 600. It is a route for its focus trap and because it has to stay open while the page behind it changes, for example when the sidecar restarts. `AppBlocs` is below the `Navigator`, so the bloc is passed on with `BlocProvider.value`. With reduced motion it doesn't slide.
- **`core/ui/`**: `AppSwitch` on its Remix control, `AppSelect` on the popup, an error text for `AppTextField`, and a `ChoiceGroup` variant with icon tiles for the starting size. All follow the rules of ADR-0004, including `ClickOfAnyLength` where a naked_ui button is used.

## Risks / Trade-offs

- [Default changes for everyone: a fixed phone size instead of the phone's own, and a display that follows the window] → Agreed in the task. The PR says so.
- [412x915 may be the wrong start size] → It is one constant. Try it on a phone before merging, and change the spec with it.
- [On a PC with scaled text, 160 dpi can look small. The PC used for development has 2880x1800 at 150%] → Try each size there. The dpi is fixed by the task, so report the result to the project owner before changing it.
- [An encoder that can't do 2560x1440 makes the display smaller] → The app still follows the window. The spec allows it.
- [Restart ends the app in other windows too] → That is how Android works. The panel warns about unsaved work.
- [If the answer to a new template gets lost, saving again says that the name is taken] → The list is loaded again after a failure, so the template is there to pick.
- [The changes `add-apps-grid` and `play-phone-sound-once` aren't archived, and this one modifies their requirements] → Archive them first, in this order.

## Results on a phone

Tried on a Galaxy S25 Ultra (SM-S938B) over Wi-Fi on 2026-12-27, with Calculator, Clock and Settings:

- Each size starts as specified, except that scrcpy rounds 412x915 to 412x914. After a resize, the display has the size of the window.
- Closing ends the app, or moves it to the phone, where it keeps running among the recent apps, behind the home screen. Resume keeps what was entered, and Restart clears it.
- The keyboard shows on the phone or in the window. Each quality and audio off start scrcpy with the specified arguments. The sound itself wasn't listened to.
- Deleting the picked template picks Default, and its open window stays.
- A display larger than the PC's screen was cut off until the window was resized. That is why `flex` sets `--render-fit=letterbox`.
- While the phone is locked, the window stays blank. That isn't new, and templates don't change it.
- On the PC with 150% scaling, 160 dpi gives text at about two thirds of the usual size, and the window of Phone is 275x610 scaled pixels. The project owner decided to keep the sizes and the dpi.

## Migration Plan

Migration `0004` only adds tables, so existing settings aren't touched. It runs when the database is first used (ADR-0007). There is no downgrade: as with every migration here, an older descpy refuses a newer database. Existing clients of `POST /apps/run` keep working without a change.

## Open Questions

- No accepted ADR has to be superseded: ADR-0010 names storing a `Profiler` as a possibility, not as its decision.
