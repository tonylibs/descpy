"""A phone for a real adb server: `adb connect <serial>` attaches it.

It speaks as much of adb's device protocol as shell commands need. Each message is six
little-endian numbers (command, two arguments, length, checksum, inverted command) and data.
"""

import socket
import struct
import threading

from fake_adb_server import FAMILY, HOST

HEADER = struct.Struct("<4s5I")
VERSION = 0x01000000
MAX_DATA = 256 * 1024
STDOUT, STDERR, EXIT = 1, 2, 3


class FakePhone:
    """Answers shell commands with (stdout, stderr, exit status), by command."""

    def __init__(
        self, shells: dict[str, tuple[bytes, bytes, int]], *, features: str = "shell_v2,cmd"
    ) -> None:
        self._shells = shells
        self._features = features
        self._listener = socket.create_server((HOST, 0), family=FAMILY)
        self.serial = f"[{HOST}]:{self._listener.getsockname()[1]}"
        threading.Thread(target=self._accept, daemon=True).start()

    def close(self) -> None:
        self._listener.close()

    def _accept(self) -> None:
        while True:
            try:
                connection, _address = self._listener.accept()
            except OSError:
                return
            threading.Thread(target=self._serve, args=(connection,), daemon=True).start()

    def _serve(self, connection: socket.socket) -> None:
        with connection:
            try:
                while True:
                    command, stream, _arg1, data = _receive(connection)
                    if command == b"CNXN":
                        banner = (
                            "device::ro.product.name=fake;ro.product.model=Fake Phone;"
                            f"ro.product.device=fake;features={self._features}"
                        )
                        _send(connection, b"CNXN", VERSION, MAX_DATA, banner.encode())
                    elif command == b"OPEN":
                        self._run(connection, stream, data.rstrip(b"\0").decode())
            except OSError:
                pass  # adb's server has left.

    def _run(self, connection: socket.socket, stream: int, service: str) -> None:
        kind, _, command = service.partition(":")
        known = kind.split(",")[0] == "shell" and command in self._shells
        if not known or ("v2" in kind and "shell_v2" not in self._features):
            _send(connection, b"CLSE", 0, stream)
            return
        stdout, stderr, exit_status = self._shells[command]
        output = stdout + stderr
        if "v2" in kind:
            packets = [(STDOUT, stdout), (STDERR, stderr), (EXIT, bytes([exit_status]))]
            output = b"".join(struct.pack("<BI", id, len(data)) + data for id, data in packets)
        _send(connection, b"OKAY", stream, stream)
        _send(connection, b"WRTE", stream, stream, output)
        _send(connection, b"CLSE", stream, stream)


def _receive(connection: socket.socket) -> tuple[bytes, int, int, bytes]:
    command, arg0, arg1, length, _checksum, _magic = HEADER.unpack(
        _read_exactly(connection, HEADER.size)
    )
    return command, arg0, arg1, _read_exactly(connection, length)


def _send(
    connection: socket.socket, command: bytes, arg0: int, arg1: int, data: bytes = b""
) -> None:
    [number] = struct.unpack("<I", command)
    header = HEADER.pack(command, arg0, arg1, len(data), sum(data), number ^ 0xFFFFFFFF)
    connection.sendall(header + data)


def _read_exactly(connection: socket.socket, length: int) -> bytes:
    data = b""
    while len(data) < length:
        chunk = connection.recv(length - len(data))
        if not chunk:
            raise ConnectionResetError("adb's server has left")
        data += chunk
    return data
