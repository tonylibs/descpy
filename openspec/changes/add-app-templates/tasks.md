Follow the in-force ADRs in `docs/adr/`, above all `0004` (Mix and Remix), `0006` (layers), `0007` (storage), `0010` (Profiler), `0013` (phone sound), `0016` (blocs) and `0017` (named choices). Write or update each test first and see it fail. The sidecar and the app change in the same PR.

## 1. Sidecar: what a template means

- [x] 1.1 Add `flex` to `VirtualDisplayConfig` and `keep_active` to `DeviceConfig`, with their builders and decorators. Test the arguments, that `flex` with a window size is refused, and that the exact arguments of Mirror, Dex and Camera are unchanged
- [x] 1.2 Add the choices, `TemplateSettings` with `to_profiler()` and `from_stored()`, and `AppTemplate` to `domain/templates/entities.py`, and build Default from them. Test the arguments of every choice, a template with every choice changed, that no quality sets a size, and the fallback for each unknown stored value
- [x] 1.3 Add the rules for names and their key. Test spaces, case, composed and decomposed characters, emoji, 1, 40 and 41 characters, control characters, and "default"
- [x] 1.4 Let `StartAppDecorator` and `app_options` restart the app. Test the exact arguments of both scenarios in the specs, and that the hidden scrcpy for the sound gets none of the new flags

## 2. Sidecar: storage

- [x] 2.1 Add migration `0004` with both tables, and their models. Test the upgrade from `0003` with saved Mirror, Dex and Camera settings
- [x] 2.2 Add the `TemplateRepository` port and its SQLite adapter, and `TemplateNameTakenError` and `TemplateNotFoundError`. Test the order, values after reopening the database, ids that aren't reused, two writers with the same name, a template that keeps its own name, and that deleting the picked template picks Default

## 3. Sidecar: use cases and endpoints

- [x] 3.1 Add the use cases to list, create, update, delete and pick templates in `application/templates/`, and test them on in-memory fakes
- [x] 3.2 Let `RunApp` take a `template_id`. Test Default without a database, an unknown template that starts nothing, and that the checks for the package are unchanged
- [x] 3.3 Add the schemas, the endpoints in `api/routers/templates.py` behind `reject_web_pages`, the providers, the error mapping, and `template_id` in `AppRunRequest`
- [x] 3.4 Add `tests/test_templates_api.py` for all API scenarios of `app-templates`: exact bodies, `422` for each wrong field, extra fields, `true` and huge numbers as an id, `403`, `404`, `409` and `503` on every endpoint, and that `/templates/selected` isn't taken for an id. Extend `tests/test_apps_api.py` for the changed `apps` scenarios

## 4. App: data and state

- [x] 4.1 Add `put` and `delete` to `SidecarClient`, and the status code to `SidecarResponseException`. Test an empty answer, an error with and without a `detail`, a time-out, and a connection that fails
- [x] 4.2 Add the template entities with their labels and the summary, `TemplatesRepository` and its HTTP implementation, and `FakeSidecarApi`. Test malformed answers, unknown choices, the exact requests, and `409` as "name taken"
- [x] 4.3 Add `TemplatesBloc`: load, pick, open the editor, change the draft, save and delete. Test an outdated answer, picking twice quickly, a failed save of the choice, three quick saves, a new template that gets picked, an edited one that doesn't, name errors, and deleting the picked template
- [x] 4.4 Let `AppOpenRequested`, the failure and Retry carry the template, and `runApp` send its id. Test that Default sends none, and Retry after picking another template

## 5. App: shared widgets

- [x] 5.1 Add an error text to `AppTextField` that screen readers announce. Test it in light and dark mode with 2x text
- [x] 5.2 Add `AppSwitch` and `AppSelect`, and the variant of `ChoiceGroup` with icon tiles. Test disabled, hovered, pressed and focused styles, the keyboard, a click held for two seconds, and one semantics node with name and value
- [x] 5.3 Add the menu callback to `LetterTile`. Test the right-click, the context menu key, Shift+F10, and a busy or disabled tile

## 6. App: Apps screen

- [x] 6.1 Add the picker with its summary, and the state for templates that can't be loaded
- [x] 6.2 Add "Open with…" to the tiles
- [x] 6.3 Add the panel with its groups, the warning for Restart, errors at the name, and the confirmation before deleting. Keep the input when the sidecar stops and starts again
- [x] 6.4 Create the bloc in `app_blocs.dart`, send its events from `app.dart`, load again when descpy is healthy again, and correct the comment that apps open with fixed settings
- [x] 6.5 Add widget tests for all app scenarios of both specs, including the focus after closing, Escape, a click outside, no motion with reduced motion, and the picker, menu, panel and confirmation in a narrow window with 2x text and a name of 40 characters

## 7. Documentation

- [x] 7.1 Update `README.md`, `descpy-api/README.md` (endpoints, errors, `template_id`, what Default now does) and `descpy-app/README.md`
- [x] 7.2 Update both `ARCHITECTURE.md` files and `AGENTS.md` (templates, `flex` and `keep_active`, `lib/features/apps/`)

## 8. Verification

- [x] 8.1 Run all CI checks listed in `AGENTS.md`, with at least 80% coverage of the new code, and `openspec validate add-app-templates --type change --strict`
- [x] 8.2 Break the implementation behind each new kind of test once, and confirm that the test fails
- [x] 8.3 Try it by hand without a device, with the sidecar stopped and with a database that can't be opened: create, edit, pick and delete a template, and restart descpy. Look at it in light and dark mode, and use it with only the keyboard
- [x] 8.4 Try it by hand on a real phone, only after the project owner has named the phone and agreed: each starting size, resizing, Resume and Restart, both choices for closing and for the keyboard, audio off, each quality, deleting the picked template, and a size larger than the PC's screen
- [x] 8.5 On the same phone, check the open risks in `design.md`: the start size of Phone, and how readable each size is on a PC with 150% scaling. Report the results to the project owner, and change the sizes and the spec before merging if needed
