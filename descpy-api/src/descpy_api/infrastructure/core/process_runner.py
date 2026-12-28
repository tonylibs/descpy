"""Find, start and stop tool processes, and turn their failures into domain errors.

Nothing here knows a specific tool: adapters pass arguments, timeouts and environment, and
parse the output. Process calls block, so they run in worker threads (see ADR-0002).
"""

import asyncio
import logging
import os
import re
import subprocess
import sys
import threading
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import IO

from descpy_api.domain.errors import ToolExecutionError, ToolUnavailableError
from descpy_api.infrastructure.core.ending_with_sidecar import end_with_sidecar
from descpy_api.infrastructure.core.resolver import resolve_tool

logger = logging.getLogger(__name__)

NO_WINDOW_FLAGS = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
_READ_SIZE = 4096
_BATCH_SUFFIXES = {".bat", ".cmd"}
# What cmd.exe reads as more than text. Quotes don't help: many batch files put their
# arguments in a variable with `set "args=%*"`, where an argument's own quotes end the outer ones.
_UNSAFE_IN_BATCH = re.compile(r'["%!^&|<>\r\n]')


class OutputStream[T]:
    """The decoded output of a running process. Close it to stop the process."""

    def __init__(self, process: subprocess.Popen[bytes]) -> None:
        self._process = process
        self._queue: asyncio.Queue[T | ToolExecutionError | None] = asyncio.Queue()
        self._ended = False

    async def get(self) -> T | None:
        """Return the next item, or None once the process has ended or was closed."""
        if self._ended:
            return None
        item = await self._queue.get()
        if isinstance(item, ToolExecutionError):
            raise item
        if item is None:
            self._ended = True
        return item

    @property
    def returncode(self) -> int | None:
        """The exit status, if the reader has already reaped the process."""
        return self._process.returncode

    def has_more(self) -> bool:
        """Whether `get` would return at once."""
        return not self._ended and not self._queue.empty()

    def close(self) -> None:
        """Stop the process without waiting; the reading thread waits for it."""
        self._process.kill()
        self._queue.put_nowait(None)

    def start_reading(self, decode: Callable[[bytes], Iterable[T]], *, name: str) -> None:
        """Read in a daemon thread, which also waits for the process."""
        threading.Thread(
            target=self._read,
            args=(decode, asyncio.get_running_loop()),
            name=f"{name}-reader",
            daemon=True,
        ).start()

    def _read(
        self, decode: Callable[[bytes], Iterable[T]], loop: asyncio.AbstractEventLoop
    ) -> None:
        """Hand every item to the event loop, and None once the process has ended."""

        def put(item: T | ToolExecutionError | None) -> None:
            try:
                loop.call_soon_threadsafe(self._queue.put_nowait, item)
            except RuntimeError:
                pass  # The event loop is closed, so nobody is waiting.

        stdout: IO[bytes] | None = self._process.stdout
        assert stdout is not None
        try:
            while chunk := stdout.read1(_READ_SIZE):  # type: ignore[attr-defined]
                for item in decode(chunk):
                    put(item)
        except ToolExecutionError as exc:
            put(exc)
            self._process.kill()
        finally:
            stdout.close()
            # Waiting keeps an ended process from staying a zombie on POSIX.
            self._process.wait()
            put(None)


class OwnedProcess:
    """A process that the sidecar stops itself. Its methods return at once."""

    def __init__(self, process: subprocess.Popen[bytes]) -> None:
        self._process = process

    def is_running(self) -> bool:
        return self._process.poll() is None

    def exit_code(self) -> int | None:
        """Return None while the process runs."""
        return self._process.poll()

    def stop(self) -> None:
        """End the process, unless it has ended already."""
        self._process.kill()


class ProcessRunner:
    """Runs tools from the given manifest, or from `PATH` without one."""

    def __init__(self, tools_manifest: Path | None = None) -> None:
        self._tools_manifest = tools_manifest

    def resolve(self, tool: str) -> Path:
        """Return the absolute path of a tool binary; raises `ToolUnavailableError`."""
        return resolve_tool(tool, self._tools_manifest)

    async def run(
        self,
        path: Path,
        args: Sequence[str],
        *,
        tool: str,
        command: str,
        timeout: float,
        env: Mapping[str, str] | None = None,
    ) -> str:
        """Run a short command and return its stdout. `tool` and `command` name it in errors.

        `env` is added to the inherited environment.
        """
        return await asyncio.to_thread(
            _run, path, args, tool=tool, command=command, timeout=timeout, env=env or {}
        )

    async def run_bounded(
        self,
        path: Path,
        args: Sequence[str],
        *,
        tool: str,
        command: str,
        timeout: float,
        max_bytes: int,
    ) -> str:
        """Read bounded stdout, discard stderr and stop on timeout or overflow."""
        output = bytearray()

        def collect(chunk: bytes) -> Iterable[bytes]:
            if len(output) + len(chunk) > max_bytes:
                raise ToolExecutionError(f"{tool} {command} output exceeds its size limit")
            output.extend(chunk)
            return ()

        child = await self.stream(path, args, tool=tool, decode=collect)
        try:
            await asyncio.wait_for(child.get(), timeout)
        except TimeoutError as exc:
            child.close()
            raise ToolExecutionError(f"{tool} {command} command timed out") from exc
        except asyncio.CancelledError:
            child.close()
            raise
        if child.returncode != 0:
            raise ToolExecutionError(f"{tool} {command} command failed")
        return output.decode("utf-8", errors="replace")

    async def launch(
        self,
        path: Path,
        args: Sequence[str],
        *,
        tool: str,
        env: Mapping[str, str],
        on_exit: Callable[[int], None] | None = None,
    ) -> None:
        """Start a process and return without waiting for it to exit.

        `env` is added to the inherited environment. `on_exit` gets the exit code in another
        thread. It isn't called if the process can't start.
        """
        await asyncio.to_thread(_launch, path, args, tool=tool, env=env, on_exit=on_exit)

    async def launch_owned(
        self,
        path: Path,
        args: Sequence[str],
        *,
        tool: str,
        env: Mapping[str, str],
        on_exit: Callable[[int], None] | None = None,
    ) -> OwnedProcess:
        """Start a process like `launch`, but one that must not outlive the sidecar.

        On Windows it ends with the sidecar in every case. Elsewhere, the caller has to stop
        it before the sidecar ends. `on_exit` can be called before this returns.
        """
        return await asyncio.to_thread(
            _launch_owned, path, args, tool=tool, env=env, on_exit=on_exit
        )

    async def launch_watched(
        self,
        path: Path,
        args: Sequence[str],
        *,
        tool: str,
        env: Mapping[str, str],
        seconds: float,
    ) -> int | None:
        """Start a process like `launch`, and return its exit code if it ends within `seconds`.

        Returns None if it still runs then. It keeps running, also when this is cancelled.
        """
        loop = asyncio.get_running_loop()
        exited: asyncio.Future[int] = loop.create_future()

        def set_exit_code(exit_code: int) -> None:
            if not exited.done():
                exited.set_result(exit_code)

        def report(exit_code: int) -> None:
            try:
                loop.call_soon_threadsafe(set_exit_code, exit_code)
            except RuntimeError:
                pass  # The event loop is closed, so nobody is waiting.

        await asyncio.to_thread(_launch, path, args, tool=tool, env=env, on_exit=report)
        try:
            return await asyncio.wait_for(exited, seconds)
        except TimeoutError:
            return None

    async def stream[T](
        self,
        path: Path,
        args: Sequence[str],
        *,
        tool: str,
        decode: Callable[[bytes], Iterable[T]],
    ) -> OutputStream[T]:
        """Start a long-running process and follow its output.

        `decode` gets each chunk in the reading thread and returns the items it completes.
        A `ToolExecutionError` from it is passed on to the reader and stops the process.
        """
        process = await asyncio.to_thread(_start_stream, path, args, tool=tool)
        stream = OutputStream[T](process)
        stream.start_reading(decode, name=tool)
        return stream


def _run(
    path: Path,
    args: Sequence[str],
    *,
    tool: str,
    command: str,
    timeout: float,
    env: Mapping[str, str],
) -> str:
    try:
        result = subprocess.run(
            _command(path, args, tool),
            check=False,
            stdin=subprocess.DEVNULL,
            # Keeps stderr apart from stdout, because adb prints server notices to it.
            capture_output=True,
            creationflags=NO_WINDOW_FLAGS,
            timeout=timeout,
            env={**os.environ, **env},
        )
    except subprocess.TimeoutExpired as exc:
        # subprocess.run kills and waits for the child before raising.
        raise ToolExecutionError(f"{tool} {command} command timed out") from exc
    except OSError as exc:
        raise _could_not_start(tool) from exc
    if result.returncode != 0:
        raise ToolExecutionError(
            f"{tool} {command} command failed with exit status {result.returncode}"
        )
    return result.stdout.decode("utf-8", errors="replace")


def _launch(
    path: Path,
    args: Sequence[str],
    *,
    tool: str,
    env: Mapping[str, str],
    on_exit: Callable[[int], None] | None = None,
) -> subprocess.Popen[bytes]:
    """`on_exit` gets the exit code in another thread."""
    try:
        process = subprocess.Popen(
            _command(path, args, tool),
            stdin=subprocess.DEVNULL,
            # Nobody reads the output, and a full pipe would block the process.
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=NO_WINDOW_FLAGS,
            env={**os.environ, **env},
        )
    except OSError as exc:
        raise _could_not_start(tool) from exc

    def reap() -> None:
        exit_code = process.wait()
        if on_exit is not None:
            on_exit(exit_code)

    # On POSIX an exited child stays a zombie until it is waited for. A daemon thread
    # does not keep the sidecar alive while the process runs.
    threading.Thread(target=reap, name=f"{tool}-reaper", daemon=True).start()
    return process


def _launch_owned(
    path: Path,
    args: Sequence[str],
    *,
    tool: str,
    env: Mapping[str, str],
    on_exit: Callable[[int], None] | None = None,
) -> OwnedProcess:
    process = _launch(path, args, tool=tool, env=env, on_exit=on_exit)
    try:
        end_with_sidecar(process)
    except OSError as exc:
        # A process that has ended already can't be added, and doesn't need to be.
        if process.poll() is None:
            logger.warning("%s could outlive the sidecar: %s", tool, exc)
    return OwnedProcess(process)


def _start_stream(path: Path, args: Sequence[str], *, tool: str) -> subprocess.Popen[bytes]:
    try:
        return subprocess.Popen(
            _command(path, args, tool),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            # adb prints server notices to stderr, and nobody reads them.
            stderr=subprocess.DEVNULL,
            creationflags=NO_WINDOW_FLAGS,
        )
    except OSError as exc:
        raise _could_not_start(tool) from exc


def is_batch_file(path: Path) -> bool:
    """Whether Windows runs it with cmd.exe, which reads the arguments as commands again."""
    return path.suffix.lower() in _BATCH_SUFFIXES


def _command(path: Path, args: Sequence[str], tool: str) -> list[str]:
    """Return what to start. Every start needs it, or an argument could run a program.

    An unsafe argument is refused and not changed, because it can name a device.
    """
    binary = path.resolve()
    if is_batch_file(binary) and any(_UNSAFE_IN_BATCH.search(arg) for arg in args):
        raise ToolUnavailableError(
            f"{tool} unavailable: a batch file can't take this argument safely"
        )
    return [str(binary), *args]


def _could_not_start(tool: str) -> ToolUnavailableError:
    return ToolUnavailableError(f"{tool} unavailable: binary could not be started")
