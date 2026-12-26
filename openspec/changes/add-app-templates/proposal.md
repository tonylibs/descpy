## Why

Every app from the Apps grid opens with the same fixed settings, in a window whose app doesn't follow when the window is resized. Users want their own reusable settings, for example a large window for a browser and a quiet, phone-sized one for a chat app, and want to pick one when opening an app.

This covers DESCPY-4 (list and apply) and DESCPY-5 (create, edit and delete) as one delivery. The project owner agreed on the options and the layout on 2026-12-27.

## What Changes

- **User templates**: a template has a name, a starting size, what happens when the window is closed, whether the app resumes or restarts, where the on-screen keyboard shows, audio, and quality. It isn't tied to an app or a device. The sidecar stores templates in SQLite.
- **Templates API**: list all templates with the built-in Default first, create, update and delete user templates, and remember which one is picked.
- **Opening an app**: `POST /apps/run` takes an optional `template_id`. Without one it uses Default, as before.
- **Default template**: it gets the same fields as user templates. Its window now starts in a fixed phone size and is resizable, with the app following. It keeps the phone's screen on and uses the Best quality. This changes how every app opens today.
- **Apps screen**: an "Open with" picker with a one-line summary, a one-off "Open with…" on right-click, and a panel from the right for creating, editing and deleting templates.

Not included: duplicating a template (DESCPY-7), a frame rate option, game input, showing touches, and remembering the last window size.

## Capabilities

### New Capabilities
- `app-templates`: the fields of a template and what they mean for scrcpy, storing and validating user templates, the picked template, and the picker, the one-off menu and the template panel in the app.

### Modified Capabilities
- `apps`: opening an app takes an optional template, the Default template changes, and the grid opens apps with the picked template. The capability comes from the changes `add-apps-grid` and `play-phone-sound-once`, which have to be archived first.

## Impact

- **descpy-api**: `domain/templates/`, `application/templates/`, `api/routers/templates.py` (reserved until now) with its schemas, a repository and migration `0004`. `RunApp`, `app_options` and `AppRunRequest` take a template. The Profiler gets two settings: a flexible virtual display and keeping the device active.
- **descpy-app**: `features/apps/` gets templates in each layer. `core/ui/` gets a select, a switch and an error text for `AppTextField`. `SidecarClient` gets `PUT` and `DELETE`, and its errors carry the HTTP status.
- **API**: new `/templates` endpoints. `POST /apps/run` stays compatible with existing clients, but what Default looks like changes.
- **Dependencies**: none.
- **Docs**: ADR-0017, both `ARCHITECTURE.md` files, the READMEs and `AGENTS.md`.
