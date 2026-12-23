"""A client for adb's server, which does the work of every adb command (see ADR-0015).

A request is a service's name with its length in front, as four hex digits. The server
answers `OKAY`, or `FAIL` and a reason, and ends the connection once it has sent the result.
Reasons and results of most services have their length in front too.
"""

import asyncio
import contextlib
import logging
import os
import re
import socket
import struct
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from pathlib import Path

from descpy_api.domain.errors import ToolExecutionError
from descpy_api.infrastructure.core.process_runner import ProcessRunner

logger = logging.getLogger(__name__)

HOST = "127.0.0.1"
DEFAULT_PORT = 5037
# Windows needs two seconds to tell that nobody listens on a port.
CONNECT_SECONDS = 0.5
# It takes about two seconds.
START_TIMEOUT_SECONDS = 5.0

_LENGTH = re.compile(rb"[0-9a-fA-F]{4}")
_MAX_LENGTH = 0xFFFF
_MAX_PORT = 65535
# The parts of a shell command's result: a number for the kind, a length and the data.
_SHELL_HEADER = struct.Struct("<BI")
_STDOUT, _EXIT = 1, 3
_READ_SIZE = 65536


class _RefusedError(Exception):
    """The server's reason, which can contain a serial."""


class _Connection:
    """A connection on a plain socket.

    Closing a stream of asyncio fails on Windows with the proactor event loop if the server
    has closed its end already (WinError 10022), and leaves the socket open.
    """

    def __init__(self, sock: socket.socket, command: str) -> None:
        self._sock = sock
        self._command = command
        self._received = bytearray()

    @classmethod
    async def open(cls, port: int, command: str) -> "_Connection":
        [(family, kind, _protocol, _name, address)] = socket.getaddrinfo(
            HOST, port, type=socket.SOCK_STREAM, flags=socket.AI_NUMERICHOST
        )
        sock = socket.socket(family, kind)
        try:
            sock.setblocking(False)
            await asyncio.get_running_loop().sock_connect(sock, address)
        except BaseException:
            sock.close()
            raise
        return cls(sock, command)

    async def request(self, service: str) -> None:
        name = service.encode()
        # A fifth digit would shift the text, so that the server reads several requests.
        if len(name) > _MAX_LENGTH:
            raise ToolExecutionError(f"adb {self._command} request is too long")
        message = b"%04x" % len(name) + name
        await asyncio.get_running_loop().sock_sendall(self._sock, message)
        answer = await self._read(4)
        if answer == b"FAIL":
            raise _RefusedError(await self.read_message())
        if answer != b"OKAY":
            raise self._unreadable()

    async def read_message(self) -> str:
        length = await self._read(4)
        # Some services accept a request and then fail.
        if length == b"FAIL":
            raise _RefusedError(await self.read_message())
        if not _LENGTH.fullmatch(length):
            raise self._unreadable()
        return _decode(await self._read(int(length, 16)))

    async def read_shell_output(self) -> str:
        """Return the standard output of a command that ended with status 0."""
        output = b""
        while True:
            kind, length = _SHELL_HEADER.unpack(await self._read(_SHELL_HEADER.size))
            data = await self._read(length)
            if kind == _STDOUT:
                output += data
            elif kind == _EXIT:
                break
        if not data:
            raise self._unreadable()
        if data[0] != 0:
            raise ToolExecutionError(
                f"adb {self._command} command failed with exit status {data[0]}"
            )
        return _decode(output)

    async def read_to_end(self) -> str:
        while await self._receive():
            pass
        return _decode(bytes(self._received))

    def close(self) -> None:
        """Nothing may be reading or writing any more."""
        self._sock.close()

    async def _read(self, length: int) -> bytes:
        while len(self._received) < length:
            if not await self._receive():
                raise EOFError("adb's server ended the connection")
        data = bytes(self._received[:length])
        del self._received[:length]
        return data

    async def _receive(self) -> bool:
        """Receive more, or return False if the server has sent everything."""
        data = await asyncio.get_running_loop().sock_recv(self._sock, _READ_SIZE)
        self._received += data
        return bool(data)

    def _unreadable(self) -> ToolExecutionError:
        return ToolExecutionError(f"adb {self._command} output could not be parsed")


class MessageStream:
    """The messages of a service that keeps sending. Close it to end the connection."""

    def __init__(self, connection: _Connection) -> None:
        self._connection = connection
        self._queue: asyncio.Queue[str | ToolExecutionError | None] = asyncio.Queue()
        self._ended = False
        self._reading = asyncio.create_task(self._read())

    async def get(self) -> str | None:
        """Return the next message, or None once the server has ended or this was closed."""
        if self._ended:
            return None
        item = await self._queue.get()
        if isinstance(item, ToolExecutionError):
            raise item
        if item is None:
            self._ended = True
        return item

    def has_more(self) -> bool:
        """Whether `get` would return at once."""
        return not self._ended and not self._queue.empty()

    def close(self) -> None:
        self._reading.cancel()
        self._queue.put_nowait(None)

    async def _read(self) -> None:
        try:
            while True:
                self._queue.put_nowait(await self._connection.read_message())
        except ToolExecutionError as exc:
            self._queue.put_nowait(exc)
        except (_RefusedError, OSError, EOFError) as exc:
            logger.info("adb's server stopped sending: %r", exc)
        finally:
            self._connection.close()
            self._queue.put_nowait(None)


class AdbServer:
    """The server of the adb that the runner finds.

    `command` names a request in errors, which never contain what the server said. All
    methods raise `ToolUnavailableError` if adb is missing, also while its server runs.
    """

    def __init__(self, runner: ProcessRunner) -> None:
        self._runner = runner
        self._start: asyncio.Task[str] | None = None

    async def ask(self, service: str, *, command: str, timeout: float, repeat: bool = True) -> str:
        """Return the message that a service answers with.

        A lost connection is tried again once. Set `repeat` to False if the request changes
        something. Never put text from a client in `service`: it could name another one.
        """

        async def talk(adb: Path) -> str:
            async with self._connect(adb, command) as connection:
                await connection.request(service)
                return await connection.read_message()

        return await self._run(talk, command=command, timeout=timeout, repeat=repeat)

    async def shell(
        self,
        serial: str | None,
        shell_command: str,
        *,
        command: str,
        timeout: float,
        repeat: bool = True,
    ) -> str:
        """Return the standard output of a command on a phone, or on the only one.

        A status other than 0 is an error. Android 6 and older report none, and mix the error
        output into the result. Never put text from a client in `shell_command`.
        """
        # The server takes everything after the prefix as the serial. With the other way,
        # `host-serial:<serial>:<service>`, a serial could name another service.
        phone = "host:transport-any" if serial is None else f"host:transport:{serial}"

        async def talk(adb: Path) -> str:
            async with self._connect(adb, command) as connection:
                await connection.request(phone)
                await connection.request("host:features")
                features = (await connection.read_message()).split(",")
            async with self._connect(adb, command) as connection:
                await connection.request(phone)
                if "shell_v2" not in features:
                    await connection.request(f"shell:{shell_command}")
                    return await connection.read_to_end()
                await connection.request(f"shell,v2,raw:{shell_command}")
                return await connection.read_shell_output()

        return await self._run(talk, command=command, timeout=timeout, repeat=repeat)

    async def follow(self, service: str, *, command: str) -> MessageStream:
        """Follow a service that keeps sending messages. The caller has to limit the time.

        This always runs `adb start-server`, which replaces a server of another version, as
        that one might not know the service.
        """
        adb = self._runner.resolve("adb")
        with _domain_errors(command):
            await self._start_server(adb)
            connection = await self._open(adb, command)
            try:
                await connection.request(service)
            except BaseException:
                connection.close()
                raise
        return MessageStream(connection)

    async def _run(
        self,
        talk: Callable[[Path], Awaitable[str]],
        *,
        command: str,
        timeout: float,
        repeat: bool,
    ) -> str:
        adb = self._runner.resolve("adb")
        with _domain_errors(command):
            async with asyncio.timeout(timeout):
                try:
                    return await talk(adb)
                except (ConnectionError, EOFError) as exc:
                    if not repeat:
                        raise
                    logger.info("asking adb's server for %s again: %r", command, exc)
                return await talk(adb)

    @contextlib.asynccontextmanager
    async def _connect(self, adb: Path, command: str) -> AsyncIterator[_Connection]:
        connection = await self._open(adb, command)
        try:
            yield connection
        finally:
            connection.close()

    async def _open(self, adb: Path, command: str) -> _Connection:
        """Connect to the server, and start it if there is none."""
        port = server_port()
        try:
            async with asyncio.timeout(CONNECT_SECONDS):
                return await _Connection.open(port, command)
        except OSError:
            await self._start_server(adb)
        try:
            return await _Connection.open(port, command)
        except OSError as exc:
            raise ToolExecutionError("adb server could not be reached") from exc

    async def _start_server(self, adb: Path) -> None:
        """Run `adb start-server`, or wait for the one that runs already."""
        if self._start is None or self._start.done():
            self._start = asyncio.create_task(
                self._runner.run(
                    adb,
                    ["start-server"],
                    tool="adb",
                    command="start-server",
                    timeout=START_TIMEOUT_SECONDS,
                )
            )
            # asyncio logs an error that nobody reads, as when everyone has given up.
            self._start.add_done_callback(lambda task: task.cancelled() or task.exception())
        # Others may wait for it too, so giving up must not stop it.
        await asyncio.shield(self._start)


def server_port() -> int:
    """Return the port that the adb program uses too."""
    value = os.environ.get("ANDROID_ADB_SERVER_PORT") or str(DEFAULT_PORT)
    if not re.fullmatch(r"[0-9]{1,5}", value) or not 0 < int(value) <= _MAX_PORT:
        raise ToolExecutionError("adb server port is invalid")
    return int(value)


@contextlib.contextmanager
def _domain_errors(command: str) -> Iterator[None]:
    try:
        yield
    except TimeoutError as exc:
        raise ToolExecutionError(f"adb {command} command timed out") from exc
    except _RefusedError as exc:
        logger.info("adb's server refused %s: %s", command, exc)
        raise ToolExecutionError(f"adb {command} command failed") from exc
    except (OSError, EOFError) as exc:
        raise ToolExecutionError(f"adb {command} command lost its connection") from exc


def _decode(data: bytes) -> str:
    return data.decode("utf-8", errors="replace")
