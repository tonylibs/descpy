# Architecture

The sidecar has four layers ([ADR-0006](../docs/adr/0006-organize-sidecar-with-inward-layer-boundaries.md)).
Imports point inward only, and `tests/test_architecture.py` checks this.

| Layer | Holds | May import |
|---|---|---|
| `domain/` | Entities, errors and ports (`Protocol` classes) | Standard library, Pydantic |
| `application/` | Use cases: one class per action, with an `execute()` method | `domain`, standard library |
| `infrastructure/` | Adapters that implement ports with tools, files or storage | `domain`, other infrastructure, any library |
| `api/` | Routers, request and response schemas, error mapping, providers | Every layer |

`domain` and `application` may not import standard library modules that start processes or
open databases, such as `subprocess` and `sqlite3`. Infrastructure doesn't read settings:
`api/deps.py` passes it the values.

- `main.py` creates the app: the lifespan, the error handlers and the routers.
- `api/deps.py` builds what handlers need with ordinary constructors. It does so for each
  request, so that a test's settings override applies. There is no DI container.
- `infrastructure/core/process_runner.py` starts every process. `ProcessRunner` finds
  binaries, runs short commands, launches detached processes and follows the output of
  long-running ones. Arguments, timeouts and parsing belong in the adapter of the tool.
- Importing or composing the app starts no process and touches no storage
  (`tests/test_composition.py`).

## Add an action

`GET /scrcpy/version` is the example to follow.

1. **Port**: describe what the action needs in `domain/<feature>/ports.py`, with its
   values in `entities.py`. A failure is an error from `domain/errors.py`.
2. **Use case**: add a class to `application/<feature>/` that gets the port in its
   constructor.
3. **Adapter**: implement the port in `infrastructure/`.
4. **HTTP**: add the models to `api/schemas/`, the handler to `api/routers/` and a
   provider to `api/deps.py`. The handler gets the use case from the provider and never
   imports an adapter. Map a new error type to a status in `api/errors.py`.
5. **Tests**: run the use case with a small in-memory fake of the port, as in
   `tests/application/test_get_scrcpy_version.py`. It needs no HTTP client, settings or
   process. Test the adapter with a fake executable.

## Exceptions

These handlers are older than the layers and call infrastructure directly: health, device
list, device events and the temporary mirror (`api/routers/{health,devices,poc}.py`). Move
each one behind a use case when its feature next changes. Don't add to this list.

`tools/` only keeps the import paths that the README documents for Python callers. The
sidecar itself doesn't use it.

## Reserved places

Templates, sessions and events have empty packages in each layer and empty routers.
`SqliteBase` in `infrastructure/core/` is the future base of the repositories in
`infrastructure/repositories/`. It does nothing yet.
