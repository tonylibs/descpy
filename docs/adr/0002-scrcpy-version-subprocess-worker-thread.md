# ADR-0002: Run scrcpy version checks in a worker thread

**Date**: 2026-12-15
**Status**: accepted

## Context

The ADR-0001 spike used `uv run fastapi dev src/descpy_api/main.py` on
Windows with Python 3.13.13 and scrcpy 5.0. `GET /scrcpy/version` returned
500 because `asyncio.create_subprocess_exec` raised `NotImplementedError`
under the development server's event loop. The same runner passed under
the asyncio test backend, so unit tests alone did not expose the issue.

## Decision

Use the fallback planned in the version endpoint design: call `subprocess.run`
through `asyncio.to_thread`. The router remains async, and the blocking wait
runs in a worker thread. Pass `CREATE_NO_WINDOW` on Windows, close stdin,
merge stderr into captured stdout, and enforce a five-second timeout.
`subprocess.run` kills and waits for the process on timeout.

## Consequences

Version checks work without asyncio subprocess support. Resolver behavior,
parsing, response models, and HTTP error mappings remain the same. This
decision covers short version checks; long-lived session supervision and
process-tree cleanup still require the separate ADR-0001 work.

## Validation

After restarting `fastapi dev`, the endpoint returned HTTP 200 with
`"version":"5.0"` and the absolute path of the PATH-installed scrcpy binary.
All 36 tests passed with 98% coverage, including timeout cleanup and the
Windows `CREATE_NO_WINDOW` flag assertion.

No console window flashes. This was checked on 2026-12-16 by recording every
top-level window shown on the desktop (a `SetWinEventHook` watcher for
`EVENT_OBJECT_SHOW`) while requests ran:

- Control: a console-less parent (`pythonw`) ran `scrcpy.exe --version`
  without `CREATE_NO_WINDOW`. A new Windows Terminal window appeared, so the
  watcher catches a flash.
- Same parent with `CREATE_NO_WINDOW`: no window appeared.
- Server: `fastapi run` started console-less under `pythonw`, as Flutter will
  spawn the sidecar. Three `GET /scrcpy/version` calls returned HTTP 200 with
  `"version":"5.0"`, and no window appeared.

`uv run fastapi dev` from a terminal also returned HTTP 200, and the suite
passed again (39 tests, 100% coverage). `fastapi dev` itself never served
when started under `pythonw`: the reloader started but its worker never
answered. That affects only the console-less development server, not the
endpoint.
