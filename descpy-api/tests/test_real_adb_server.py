"""The client with the adb on PATH and a fake phone, on a port of its own."""

import asyncio
import contextlib
import shutil
import socket
import subprocess
import sys

import pytest
from fake_phone import FakePhone

from descpy_api.domain.devices.entities import AndroidVersion, Device, DeviceState
from descpy_api.domain.errors import ToolExecutionError
from descpy_api.infrastructure.adb.adapter import (
    ANDROID_VERSION_COMMAND,
    NAME_COMMAND,
    list_devices,
    parse_devices,
    read_android_version,
)
from descpy_api.infrastructure.adb.server import AdbServer
from descpy_api.infrastructure.adb.sleeping_apps import LIST_SLEEPING, list_sleeping_apps
from descpy_api.infrastructure.adb.tracker import DeviceFeed
from descpy_api.infrastructure.core.process_runner import ProcessRunner
from descpy_api.infrastructure.scrcpy.adapter import WAIT_FOR_SERVER

pytestmark = [
    pytest.mark.integration,
    pytest.mark.anyio,
    pytest.mark.skipif(shutil.which("adb") is None, reason="adb is not on PATH"),
]

ASLEEP = "com.example.music"
SHELLS = {
    NAME_COMMAND: (b"Work phone\n", b"", 0),
    ANDROID_VERSION_COMMAND: (b"36\n16\n", b"", 0),
    LIST_SLEEPING: (f"{ASLEEP}/.Main\n===\npackage:{ASLEEP}\n===\n".encode(), b"", 0),
    WAIT_FOR_SERVER: (b"", b"", 0),
    "exit 7": (b"output", b" and errors", 7),
}


@pytest.fixture
def adb(monkeypatch):
    """Return a function that runs adb with a server of its own, which doesn't run yet."""
    with socket.create_server(("127.0.0.1", 0)) as probe:
        port = probe.getsockname()[1]
    monkeypatch.setenv("ANDROID_ADB_SERVER_PORT", str(port))
    monkeypatch.setenv("ADB_MDNS_AUTO_CONNECT", "0")

    def run(*args: str) -> str:
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        return subprocess.run(
            [shutil.which("adb"), *args],
            check=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            # On Windows the server would keep a pipe for errors open.
            stderr=subprocess.DEVNULL,
            creationflags=flags,
            text=True,
            timeout=20,
        ).stdout

    yield run
    run("kill-server")


@pytest.fixture
def client():
    return AdbServer(ProcessRunner())


@pytest.fixture(params=["shell_v2,cmd", "cmd"], ids=["new", "old"])
def phone(request, adb):
    phone = FakePhone(SHELLS, features=request.param)
    adb("connect", phone.serial)
    yield phone
    phone.close()


async def until_ready(client) -> list[Device]:
    async with asyncio.timeout(10):
        while True:
            devices = await list_devices(client)
            if [device.state for device in devices] == [DeviceState.READY]:
                return devices
            await asyncio.sleep(0.05)


async def test_starts_the_server_and_lists_nothing(adb, client):
    assert await list_devices(client) == []
    adb("kill-server")
    assert await list_devices(client) == []


async def test_lists_the_same_devices_as_the_program(adb, client, phone):
    assert await until_ready(client) == [
        Device("Work phone", phone.serial, DeviceState.READY, AndroidVersion("16", 36))
    ]
    _header, lines = adb("devices", "-l").split("\n", 1)
    listed = await client.ask("host:devices-l", command="devices", timeout=5)
    assert parse_devices(listed) == parse_devices(lines)
    assert len(parse_devices(lines)) == 1


async def test_runs_every_shell_command(client, phone):
    await until_ready(client)
    assert await read_android_version(client, phone.serial) == AndroidVersion("16", 36)
    [app] = await list_sleeping_apps(client, phone.serial)
    assert (app.package, app.asleep) == (ASLEEP, True)
    for serial in (phone.serial, None):
        assert await client.shell(serial, WAIT_FOR_SERVER, command="shell", timeout=5) == ""


async def test_only_newer_phones_report_a_status(client, phone, request):
    await until_ready(client)
    failing = client.shell(phone.serial, "exit 7", command="test", timeout=5)
    if "shell_v2" in request.node.callspec.params["phone"]:
        with pytest.raises(ToolExecutionError, match="failed with exit status 7$"):
            await failing
    else:
        assert await failing == "output and errors"


async def test_a_serial_cannot_forward_a_port(adb, client, phone):
    await until_ready(client)
    serial = f"{phone.serial}:forward:tcp:0;localfilesystem:/x"
    # adb finds the phone all the same if its serial is an IPv6 address.
    with contextlib.suppress(ToolExecutionError):
        await client.shell(serial, WAIT_FOR_SERVER, command="test", timeout=5)
    assert adb("forward", "--list").strip() == ""


async def test_follows_devices_until_the_server_stops(adb, client):
    feed = await DeviceFeed.open(client)
    phone = FakePhone(SHELLS)
    try:
        async with asyncio.timeout(20):
            assert await feed.next() == []
            await asyncio.to_thread(adb, "connect", phone.serial)
            devices = await feed.next()
            while devices[0].state is not DeviceState.READY:
                devices = await feed.next()
            assert [device.name for device in devices] == ["Work phone"]
            await asyncio.to_thread(adb, "disconnect", phone.serial)
            assert await feed.next() == []
            await asyncio.to_thread(adb, "kill-server")
            assert await feed.next() is None
    finally:
        feed.close()
        phone.close()


async def test_many_requests_in_a_row_all_get_an_answer(adb, client):
    """AdGuard's "Filter localhost" resets connections to other servers (see README.md)."""
    for _ in range(100):
        assert await client.ask("host:devices-l", command="d", timeout=5, repeat=False) == ""
