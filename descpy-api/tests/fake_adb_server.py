"""Stand-in for adb's server, which answers on a free port with what a test prepared."""

import json
import socket
import struct
import sys
import threading
from collections.abc import Callable
from pathlib import Path
from select import select

from descpy_api.infrastructure.adb.server import AdbServer
from descpy_api.infrastructure.core.process_runner import ProcessRunner

STDOUT, STDERR, EXIT = 1, 2, 3
POLL_SECONDS = 0.01
# adb's server uses 127.0.0.1, but there AdGuard's "Filter localhost" resets connections to
# a server like this one ("Reset connections on Windows" in README.md).
HOST = "::1"
FAMILY = socket.AF_INET6
# Asks the test's process to start the server, as `adb start-server` starts the real one.
_START = (
    f"import socket, sys; s = socket.create_connection(({HOST!r}, int(sys.argv[1])), 5); s.recv(1)"
)


def client_of(adb: Path) -> AdbServer:
    """Return the client that uses this adb program."""
    manifest = adb.with_name(f"{adb.name}.json")
    manifest.write_text(json.dumps({"adb": {"path": str(adb)}}))
    return AdbServer(ProcessRunner(manifest))


def message(text: str) -> bytes:
    data = text.encode()
    return b"%04x" % len(data) + data


class FakeTracker:
    """What a fake server sends to everyone who follows the devices, from the first list on."""

    def __init__(self) -> None:
        self._sent: list[bytes] = []
        self._ended = False
        self.followers = 0

    def send(self, *lines: str) -> None:
        self.send_raw(message("".join(f"{line}\n" for line in lines)))

    def send_raw(self, data: bytes) -> None:
        self._sent.append(data)

    def end(self) -> None:
        """End the connections once everything was sent."""
        self._ended = True

    def serve(self, connection: socket.socket) -> None:
        self.followers += 1
        try:
            count = 0
            while True:
                ended = self._ended
                for data in self._sent[count:]:
                    connection.sendall(data)
                    count += 1
                if ended or (
                    select([connection], [], [], POLL_SECONDS)[0] and _has_left(connection)
                ):
                    return
        finally:
            self.followers -= 1


class FakeAdbServer:
    """`devices` and the values of `shells` are replies with an `output` and an `exit_code`.

    A reply with `sleep` never comes. `raw` holds the bytes to send for a service instead of
    its usual answer. Shell commands without a reply fail.
    """

    def __init__(self) -> None:
        self.requests: list[str] = []
        self.shell_calls: list[tuple[str, str]] = []
        self.on_shell: Callable[[str, str], None] = lambda _serial, _command: None
        self.devices: dict = {"lines": []}
        self.shells: dict[tuple[str, str], dict] = {}
        self.features = "shell_v2,cmd"
        self.missing: set[str] = set()
        self.raw: dict[str, bytes] = {}
        self.resets = 0
        self.tracker: FakeTracker | None = None
        self.connections: set[socket.socket] = set()
        self._starts: socket.socket | None = None
        self._listener = self._listen(0)
        self.port: int = self._listener.getsockname()[1]

    @property
    def start_command(self) -> list[str]:
        """What a fake `adb start-server` has to run to start this server."""
        if self._starts is None:
            self._starts = socket.create_server((HOST, 0), family=FAMILY)
            threading.Thread(target=self._start_when_asked, daemon=True).start()
        python = getattr(sys, "_base_executable", sys.executable)
        return [python, "-c", _START, str(self._starts.getsockname()[1])]

    def start(self) -> None:
        if self._listener.fileno() == -1:
            self._listener = self._listen(self.port)

    def stop(self) -> None:
        """Stop as after `adb kill-server`, which resets the connections."""
        _close_listener(self._listener)
        for connection in list(self.connections):
            _reset(connection)

    def close(self) -> None:
        self.stop()
        if self._starts is not None:
            _close_listener(self._starts)

    def _listen(self, port: int) -> socket.socket:
        listener = socket.create_server((HOST, port), family=FAMILY)
        threading.Thread(target=self._accept, args=(listener,), daemon=True).start()
        return listener

    def _start_when_asked(self) -> None:
        while (connection := _accept(self._starts)) is not None:
            with connection:
                self.start()
                connection.sendall(b".")

    def _accept(self, listener: socket.socket) -> None:
        while (connection := _accept(listener)) is not None:
            self.connections.add(connection)
            threading.Thread(target=self._serve, args=(connection,), daemon=True).start()

    def _serve(self, connection: socket.socket) -> None:
        try:
            self._talk(connection)
            _end(connection)
        except OSError:
            pass  # The client left, or the server was stopped.
        finally:
            self.connections.discard(connection)
            connection.close()

    def _talk(self, connection: socket.socket) -> None:
        serial = ""
        while (service := _read_request(connection)) is not None:
            self.requests.append(service)
            if self.resets > 0:
                self.resets -= 1
                _reset(connection)
            elif service in self.raw:
                connection.sendall(self.raw[service])
            elif service.startswith("host:transport:"):
                serial = service.removeprefix("host:transport:")
                if serial not in self.missing:
                    connection.sendall(b"OKAY")
                    continue
                connection.sendall(b"FAIL" + message(f"device '{serial}' not found"))
            else:
                self._answer(connection, service, serial)
            return

    def _answer(self, connection: socket.socket, service: str, serial: str) -> None:
        kind, _, command = service.partition(":")
        if service == "host:devices-l":
            self._list_devices(connection)
        elif service == "host:features":
            connection.sendall(b"OKAY" + message(self.features))
        elif service == "host:track-devices-l" and self.tracker is not None:
            connection.sendall(b"OKAY")
            self.tracker.serve(connection)
        elif kind == "shell,v2,raw" and "shell_v2" in self.features:
            self._run(connection, serial, command, with_status=True)
        elif kind == "shell":
            self._run(connection, serial, command, with_status=False)
        else:
            connection.sendall(b"FAIL" + message("closed"))

    def _list_devices(self, connection: socket.socket) -> None:
        if self.devices.get("sleep"):
            _wait_until_left(connection)
        elif self.devices.get("exit_code"):
            connection.sendall(b"FAIL" + message(self.devices["output"]))
        elif "output" in self.devices:
            connection.sendall(self.devices["output"].encode())
        else:
            lines = "".join(f"{line}\n" for line in self.devices["lines"])
            connection.sendall(b"OKAY" + message(lines))

    def _run(
        self, connection: socket.socket, serial: str, command: str, *, with_status: bool
    ) -> None:
        self.shell_calls.append((serial, command))
        self.on_shell(serial, command)
        reply = self.shells.get((serial, command), {"output": "unexpected call", "exit_code": 1})
        connection.sendall(b"OKAY")
        if reply.get("sleep"):
            _wait_until_left(connection)
            return
        output = f"{reply['output']}\n".encode()
        errors = reply.get("errors", "").encode()
        if with_status:
            packets = [
                (STDERR, errors),
                (STDOUT, output),
                (EXIT, bytes([reply.get("exit_code", 0)])),
            ]
            connection.sendall(
                b"".join(struct.pack("<BI", id, len(data)) + data for id, data in packets)
            )
        else:
            connection.sendall(errors + output)


def _accept(listener: socket.socket | None) -> socket.socket | None:
    """Return the next connection, or None once the listener is closed."""
    try:
        return listener.accept()[0] if listener else None
    except OSError:
        return None


def _close_listener(listener: socket.socket) -> None:
    try:
        # Only this ends a waiting accept() on Linux.
        listener.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass  # Windows can't, and doesn't need it.
    listener.close()


def _read_request(connection: socket.socket) -> str | None:
    length = connection.recv(4, socket.MSG_WAITALL)
    if len(length) < 4:
        return None
    return connection.recv(int(length, 16), socket.MSG_WAITALL).decode()


def _has_left(connection: socket.socket) -> bool:
    return connection.recv(1) == b""


def _end(connection: socket.socket) -> None:
    """End the connection as adb's server does: the client closes it first."""
    connection.shutdown(socket.SHUT_WR)
    _wait_until_left(connection)


def _wait_until_left(connection: socket.socket) -> None:
    while not _has_left(connection):
        pass


def _reset(connection: socket.socket) -> None:
    linger_on, no_seconds = 1, 0
    # Windows declares the two fields of `struct linger` as shorts, other systems as ints.
    linger = struct.pack("hh" if sys.platform == "win32" else "ii", linger_on, no_seconds)
    try:
        connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, linger)
        # Another thread may wait in recv(), which would keep the socket open on Linux.
        if sys.platform != "win32":
            connection.shutdown(socket.SHUT_RD)
    except OSError:
        pass  # It is closed already.
    connection.close()
