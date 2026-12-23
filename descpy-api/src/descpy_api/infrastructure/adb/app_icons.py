"""Read icons using the optional DESCpy Android helper on the authorized adb transport."""

import asyncio
import base64
import binascii
import re
from collections.abc import Sequence
from pathlib import Path

from descpy_api.domain.apps.entities import MAX_PACKAGE_LENGTH, PACKAGE_PATTERN
from descpy_api.domain.errors import ToolError
from descpy_api.infrastructure.core.process_runner import ProcessRunner

_AUTHORITY = "content://app.descpy.iconprovider"
_TIMEOUT = 3.0
_MAX_PNG = 20 * 1024
_MAX_BASE64 = 4 * ((_MAX_PNG + 2) // 3)
_MAX_OUTPUT = 12 * (_MAX_BASE64 + MAX_PACKAGE_LENGTH + 2) + 64
_PNG_HEADER = b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR\x00\x00\x00@\x00\x00\x00@"
_PACKAGE = re.compile(PACKAGE_PATTERN)
# Icon sync must not start a copy of adb for every tile in a large grid at once.
_READ_SLOTS = asyncio.Semaphore(2)


class AdbAppIcons:
    def __init__(self, runner: ProcessRunner) -> None:
        self._runner = runner

    async def read_icons(self, serial: str, packages: Sequence[str]) -> dict[str, str]:
        if not 1 <= len(packages) <= 12 or any(
            len(package) > MAX_PACKAGE_LENGTH or not _PACKAGE.fullmatch(package)
            for package in packages
        ):
            return {}
        try:
            async with _READ_SLOTS:
                adb = self._runner.resolve("adb")
                user = await self._foreground_user(adb, serial)
                if not re.fullmatch(r"[0-9]{1,5}", user):
                    return {}
                output = await self._runner.run_bounded(
                    adb,
                    [
                        "-s",
                        serial,
                        "shell",
                        "content",
                        "call",
                        "--uri",
                        _AUTHORITY,
                        "--user",
                        user,
                        "--method",
                        "icons_v1",
                        "--arg",
                        ",".join(packages),
                    ],
                    tool="adb",
                    command="app icons",
                    timeout=_TIMEOUT,
                    max_bytes=_MAX_OUTPUT,
                )
                if not output or await self._foreground_user(adb, serial) != user:
                    return {}
        except ToolError:
            # This optional helper must not turn an ordinary list into an error.
            return {}
        return _parse_icons(output, set(packages))

    async def _foreground_user(self, adb: Path, serial: str) -> str:
        return (
            await self._runner.run_bounded(
                adb,
                ["-s", serial, "shell", "am", "get-current-user"],
                tool="adb",
                command="foreground user",
                timeout=_TIMEOUT,
                max_bytes=64,
            )
        ).strip()


def _parse_icons(output: str, requested: set[str]) -> dict[str, str]:
    match = re.fullmatch(r"Result: Bundle\[\{icons=([A-Za-z0-9_.,:+/=]*)\}\]", output.strip())
    if match is None:
        return {}
    icons: dict[str, str] = {}
    for item in match[1].split(","):
        package, _, encoded = item.partition(":")
        if package not in requested or not encoded or len(encoded) > _MAX_BASE64:
            continue
        try:
            png = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error):
            continue
        if len(png) <= _MAX_PNG and png.startswith(_PNG_HEADER):
            icons[package] = encoded
    return icons
