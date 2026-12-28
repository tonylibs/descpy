---
type: integration
title: Talking to adb's server
description: How the sidecar asks adb's background server over its socket, when it still runs the adb program, and the retry, safety and error rules that apply.
tags: [adb, sockets, devices, security, integration]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T07:31:24.357Z
sources:
  - id: openwiki-source-a0c75e3d859f863100bef99d
    resource: repo://descpy-api/src/descpy_api/infrastructure/adb/adapter.py
  - id: openwiki-source-8eb9fe51c6568bb155b1b60d
    resource: repo://descpy-api/src/descpy_api/infrastructure/adb/server.py
generated: { by: "claude-code", at: "2026-12-28T07:31:24.357Z" }
---

# Talking to adb's server

Every adb command is really a request to adb's background server. The sidecar sends most requests itself, over a local socket, through `AdbServer` in `infrastructure/adb/server.py`. This spares a process per question. ADR-0015 has the reasons.

The adb **program** still runs through `ProcessRunner` to start the server, to read its version, and to read app icons.

## Protocol

A request is the name of a service with its length in front, as four hex digits. The server answers `OKAY`, or `FAIL` and a reason. It ends the connection once it has sent the result.

The client uses plain non-blocking sockets instead of asyncio streams, because closing a stream can fail on Windows with the proactor event loop when the server has already closed its end.

The port is `5037`, or the value of `ANDROID_ADB_SERVER_PORT`, which the adb program reads too.

## Three ways to ask

| Method | Use |
|---|---|
| `ask(service)` | One request with one message as the answer, such as the device list |
| `shell(serial, command)` | A command on a phone. An exit status other than 0 is an error |
| `follow(service)` | A service that keeps sending. The caller must close the stream |

`shell` first asks the phone for its features. Phones without `shell_v2` report no exit status, so there a failed command cannot be told from its output.

## Starting the server

- `ask` and `shell` try to connect for half a second, and run `adb start-server` if nobody listens.
- `follow` always runs `adb start-server` first. That replaces a server of another version, which might not know the service.
- Requests that need the start at the same time share one. Giving up on a request does not cancel the start for the others.

The adb binary is resolved before each request, so a missing adb is reported even while a server is running.

## Retries

A lost connection is tried again once, within the same time limit. Pass `repeat=False` for a request that changes something, or it could happen twice. A refusal or a timeout is not retried.

## Safety rules

- Services and shell commands are constants in the code. Text from a client must never be part of them.
- A serial from a client goes only into the `serial` argument, which becomes `host:transport:<serial>`. The server takes all the rest as the serial. The alternative form, `host-serial:<serial>:<service>`, is not used, because a serial could name another service there.
- There is no endpoint for shell commands.

## Errors

Failures become `ToolExecutionError`, or `ToolUnavailableError` if adb is missing or cannot be started. The message names the request but never repeats what the server said, since that can contain a serial. A refusal's reason goes to the log only.

## What is read from a phone

`infrastructure/adb/adapter.py` parses the device list and adds details to ready devices:

- The name set on the phone, else the model, else the serial.
- The Android version, which decides whether Camera is available.

Both are read side by side with a limit of 2 seconds each. A detail that cannot be read is left out, and the device is still listed. A line with an unknown state is skipped and logged.

`sleeping_apps.py` finds apps that the phone has disabled until they are opened again. scrcpy leaves these out of its list.

## Tests

`tests/fake_adb_server.py` is a fake server that every test gets on a port of its own, so no test reaches the real one. `tests/test_real_adb_server.py` attaches a fake phone to a real adb server and is marked `integration`.

Related: [Live device tracking](../workflows/device-tracking.md), [Running scrcpy processes](scrcpy-processes.md).
