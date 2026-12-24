"""The client for adb's server. On Windows, every test runs on both event loops."""

import asyncio
import logging
import sys

import pytest
from fake_adb_server import FakeTracker, client_of, message

from descpy_api.domain.errors import ToolExecutionError, ToolUnavailableError
from descpy_api.infrastructure.adb import server as adb_server_module
from descpy_api.infrastructure.adb.server import AdbServer

SERIAL = "adb-R5CT1234-O3kYuP (2)._adb-tls-connect._tcp"
DEVICES = "host:devices-l"
LOOPS = [asyncio.SelectorEventLoop]
if sys.platform == "win32":
    LOOPS.append(asyncio.ProactorEventLoop)


@pytest.fixture(params=LOOPS, ids=lambda loop: loop.__name__)
def anyio_backend(request):
    return "asyncio", {"loop_factory": request.param}


@pytest.fixture(autouse=True)
def no_errors_in_asyncio(caplog):
    """asyncio only logs what goes wrong in its own callbacks."""
    yield
    assert [r.getMessage() for r in caplog.get_records("call") if r.name == "asyncio"] == []


@pytest.fixture
def make_client(fake_executable):
    """Make a client whose adb program gives the reply to `start-server`."""

    def make(**start) -> AdbServer:
        replies = {"start-server": start}
        return client_of(fake_executable("unexpected call", exit_code=1, replies=replies))

    return make


@pytest.fixture
def client(make_client):
    return make_client(output="")


def ask(client: AdbServer, service: str = DEVICES, *, timeout: float = 10, **options):
    return client.ask(service, command="devices", timeout=timeout, **options)


def shell(client: AdbServer, serial: str | None = SERIAL, *, timeout: float = 10):
    return client.shell(serial, "getprop x", command="Android version", timeout=timeout)


async def wait_until(is_done) -> None:
    async with asyncio.timeout(5):
        while not is_done():
            await asyncio.sleep(0.01)


# Host services


@pytest.mark.anyio
async def test_returns_the_answer(client, adb_server, spawned):
    adb_server.devices = {"lines": ["1A2B3C4D device", "Gerät offline"]}
    assert await ask(client) == "1A2B3C4D device\nGerät offline\n"
    assert adb_server.requests == [DEVICES]
    assert spawned == []


@pytest.mark.anyio
async def test_returns_an_empty_answer(client):
    assert await ask(client) == ""


@pytest.mark.anyio
@pytest.mark.parametrize(
    "answer",
    [
        pytest.param(b"FAIL" + message(f"device '{SERIAL}' not found"), id="at once"),
        # As for a pairing request that didn't reach its address.
        pytest.param(b"OKAYFAIL" + message(f"no {SERIAL}"), id="after the first answer"),
    ],
)
async def test_a_refusal_names_neither_the_serial_nor_the_reason(
    client, adb_server, caplog, answer
):
    caplog.set_level(logging.INFO)
    adb_server.raw[DEVICES] = answer
    with pytest.raises(ToolExecutionError, match="^adb devices command failed$"):
        await ask(client)
    assert SERIAL in caplog.text
    assert adb_server.requests == [DEVICES]


@pytest.mark.anyio
@pytest.mark.parametrize(
    "answer",
    [b"private output", b"OKAYprivate output", b"OKAY0x10", b"OKAY+010", b"HTTP/1.1 400\r\n\r\n"],
)
async def test_an_unreadable_answer_is_an_error_without_it(client, adb_server, answer):
    adb_server.raw[DEVICES] = answer
    with pytest.raises(ToolExecutionError, match="^adb devices output could not be parsed$"):
        await ask(client)


@pytest.mark.anyio
async def test_stops_waiting_for_an_answer(client, adb_server):
    adb_server.devices = {"sleep": True}
    with pytest.raises(ToolExecutionError, match="^adb devices command timed out$"):
        await ask(client, timeout=0.2)
    await wait_until(lambda: not adb_server.connections)


@pytest.mark.anyio
async def test_a_name_that_is_too_long_cannot_become_two_requests(client, adb_server):
    # Its length needs five digits, so the server would read the first one as the end.
    with pytest.raises(ToolExecutionError, match="^adb devices request is too long$"):
        await ask(client, "x" * 0x10000)
    assert adb_server.requests == []


@pytest.mark.anyio
@pytest.mark.parametrize("port", ["zero", "0", "65536", "-1"])
async def test_a_port_that_adb_refuses_is_an_error(client, monkeypatch, port):
    monkeypatch.setenv("ANDROID_ADB_SERVER_PORT", port)
    with pytest.raises(ToolExecutionError, match="^adb server port is invalid$"):
        await ask(client)


@pytest.mark.parametrize("value", [None, ""])
def test_uses_the_usual_port_of_adb_by_default(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("ANDROID_ADB_SERVER_PORT")
    else:
        monkeypatch.setenv("ANDROID_ADB_SERVER_PORT", value)
    assert adb_server_module.server_port() == 5037


# Starting the server


@pytest.mark.anyio
async def test_starts_a_server_that_does_not_run(make_client, adb_server, spawned):
    client = make_client(run=adb_server.start_command)
    adb_server.devices = {"lines": ["1A2B3C4D device"]}
    adb_server.stop()
    assert await ask(client) == "1A2B3C4D device\n"
    assert [args[0][1:] for args, _kwargs, _process in spawned] == [["start-server"]]


@pytest.mark.anyio
async def test_starts_the_server_once_for_requests_at_once(make_client, adb_server, spawned):
    client = make_client(run=adb_server.start_command)
    adb_server.stop()
    assert await asyncio.gather(*(ask(client) for _ in range(5))) == [""] * 5
    assert len(spawned) == 1
    adb_server.stop()
    assert await ask(client) == ""
    assert len(spawned) == 2


@pytest.mark.anyio
async def test_starts_the_server_when_connecting_takes_long(client, monkeypatch, spawned):
    connect, tries = adb_server_module._Connection.open, 0

    async def connect_slowly_at_first(*args):
        nonlocal tries
        tries += 1
        if tries == 1:
            await asyncio.sleep(60)
        return await connect(*args)

    monkeypatch.setattr(adb_server_module._Connection, "open", connect_slowly_at_first)
    assert await ask(client) == ""
    assert (tries, len(spawned)) == (2, 1)


@pytest.mark.anyio
async def test_a_request_that_gave_up_leaves_the_start_to_others(make_client, adb_server, spawned):
    client = make_client(run=adb_server.start_command)
    adb_server.stop()
    first = asyncio.create_task(ask(client))
    second = asyncio.create_task(ask(client))
    await wait_until(lambda: spawned)
    first.cancel()
    assert await second == ""
    assert len(spawned) == 1


@pytest.mark.anyio
async def test_a_server_that_does_not_start_is_an_error(client, adb_server, spawned):
    adb_server.stop()
    with pytest.raises(ToolExecutionError, match="^adb server could not be reached$"):
        await ask(client)
    assert len(spawned) == 1


@pytest.mark.anyio
async def test_a_failing_start_is_an_error_without_its_output(make_client, adb_server):
    adb_server.stop()
    with pytest.raises(ToolExecutionError) as caught:
        await ask(make_client(output="private output", exit_code=1))
    assert str(caught.value) == "adb start-server command failed with exit status 1"


@pytest.mark.anyio
async def test_a_hanging_start_is_an_error(make_client, adb_server, monkeypatch):
    monkeypatch.setattr(adb_server_module, "START_TIMEOUT_SECONDS", 0.2)
    adb_server.stop()
    with pytest.raises(ToolExecutionError, match="^adb start-server command timed out$"):
        await ask(make_client(sleep=True))


@pytest.mark.anyio
async def test_a_missing_adb_is_unavailable_while_its_server_runs(tmp_path, adb_server):
    client = client_of(tmp_path / "missing.exe")
    for request in (ask(client), shell(client), client.follow(DEVICES, command="devices")):
        with pytest.raises(ToolUnavailableError, match="^adb unavailable"):
            await request
    assert adb_server.requests == []


# Lost connections


@pytest.mark.anyio
async def test_repeats_a_request_once_after_a_reset(client, adb_server):
    adb_server.resets = 1
    assert await ask(client) == ""
    assert adb_server.requests == [DEVICES] * 2


@pytest.mark.anyio
async def test_gives_up_after_the_second_reset(client, adb_server):
    adb_server.resets = 2
    with pytest.raises(ToolExecutionError, match="^adb devices command lost its connection$"):
        await ask(client)
    assert adb_server.requests == [DEVICES] * 2


@pytest.mark.anyio
async def test_does_not_repeat_what_must_happen_once(client, adb_server):
    adb_server.resets = 1
    with pytest.raises(ToolExecutionError, match="^adb devices command lost its connection$"):
        await ask(client, repeat=False)
    assert adb_server.requests == [DEVICES]


@pytest.mark.anyio
@pytest.mark.parametrize("answer", [b"", b"OK", b"OKAY00", b"OKAY0010half"])
async def test_half_an_answer_is_a_lost_connection(client, adb_server, answer):
    adb_server.raw[DEVICES] = answer
    with pytest.raises(ToolExecutionError, match="^adb devices command lost its connection$"):
        await ask(client)


# Shell commands


@pytest.mark.anyio
async def test_a_shell_command_returns_only_its_output(client, adb_server):
    adb_server.shells[SERIAL, "getprop x"] = {"output": "36", "errors": "a notice\n"}
    assert await shell(client) == "36\n"
    assert adb_server.requests == [
        f"host:transport:{SERIAL}",
        "host:features",
        f"host:transport:{SERIAL}",
        "shell,v2,raw:getprop x",
    ]


@pytest.mark.anyio
async def test_a_failing_shell_command_is_an_error_without_its_output(client, adb_server):
    adb_server.shells[SERIAL, "getprop x"] = {"output": "private", "exit_code": 7}
    with pytest.raises(ToolExecutionError) as caught:
        await shell(client)
    assert str(caught.value) == "adb Android version command failed with exit status 7"


@pytest.mark.anyio
async def test_older_phones_give_no_exit_status(client, adb_server):
    adb_server.features = "cmd"
    adb_server.shells[SERIAL, "getprop x"] = {"output": "23", "exit_code": 7}
    assert await shell(client) == "23\n"
    assert adb_server.requests[-1] == "shell:getprop x"


@pytest.mark.anyio
async def test_a_phone_that_is_not_attached_is_an_error(client, adb_server):
    adb_server.missing = {SERIAL}
    with pytest.raises(ToolExecutionError, match="^adb Android version command failed$"):
        await shell(client)


@pytest.mark.anyio
async def test_a_serial_cannot_ask_for_something_else(client, adb_server):
    """`host-serial:<serial>:features` would forward a port for this one."""
    serial = "1A2B3C4D:forward:tcp:1;localfilesystem:/x"
    adb_server.missing = {serial}
    with pytest.raises(ToolExecutionError):
        await shell(client, serial)
    assert adb_server.requests == [f"host:transport:{serial}"]


@pytest.mark.anyio
async def test_uses_the_only_phone_without_a_serial(client, adb_server):
    adb_server.raw["host:transport-any"] = b"FAIL" + message("more than one device")
    with pytest.raises(ToolExecutionError):
        await shell(client, None)
    assert adb_server.requests == ["host:transport-any"]


@pytest.mark.anyio
async def test_a_shell_command_is_repeated_after_a_reset(client, adb_server):
    adb_server.shells[SERIAL, "getprop x"] = {"output": "36"}
    adb_server.resets = 1
    assert await shell(client) == "36\n"


@pytest.mark.anyio
@pytest.mark.parametrize(
    "answer", [b"OKAY", b"OKAY\x01\x05\x00\x00\x00ab", b"OKAY\x01\x01\x00\x00\x00a"]
)
async def test_a_shell_command_without_an_end_is_a_lost_connection(client, adb_server, answer):
    adb_server.raw["shell,v2,raw:getprop x"] = answer
    with pytest.raises(ToolExecutionError, match="lost its connection$"):
        await shell(client)


@pytest.mark.anyio
async def test_an_end_without_a_status_is_unreadable(client, adb_server):
    adb_server.raw["shell,v2,raw:getprop x"] = b"OKAY\x03\x00\x00\x00\x00"
    with pytest.raises(ToolExecutionError, match="output could not be parsed$"):
        await shell(client)


@pytest.mark.anyio
async def test_cancelling_a_shell_command_closes_its_connection(client, adb_server):
    adb_server.shells[SERIAL, "getprop x"] = {"sleep": True}
    running = asyncio.create_task(shell(client))
    await wait_until(lambda: adb_server.shell_calls)
    running.cancel()
    with pytest.raises(asyncio.CancelledError):
        await running
    await wait_until(lambda: not adb_server.connections)


# Following a service


@pytest.fixture
def tracker(adb_server):
    adb_server.tracker = FakeTracker()
    return adb_server.tracker


def follow(client: AdbServer):
    return client.follow("host:track-devices-l", command="track-devices")


@pytest.mark.anyio
async def test_follows_until_the_server_ends(client, tracker, spawned):
    messages = await follow(client)
    # Another version might not know the service, so the program checks the version first.
    assert [args[0][1:] for args, _kwargs, _process in spawned] == [["start-server"]]
    assert not messages.has_more()
    tracker.send("1A2B3C4D device")
    assert await messages.get() == "1A2B3C4D device\n"
    tracker.send()
    assert await messages.get() == ""
    tracker.end()
    assert await messages.get() is None
    assert await messages.get() is None
    assert not messages.has_more()


@pytest.mark.anyio
async def test_reads_messages_that_arrive_in_pieces(client, tracker):
    messages = await follow(client)
    data = message("Gerät device\n") + message("") + message("1A2B3C4D offline\n")
    for byte in data:
        tracker.send_raw(bytes([byte]))
        await asyncio.sleep(0)
    tracker.end()
    assert [await messages.get() for _ in range(4)] == [
        "Gerät device\n",
        "",
        "1A2B3C4D offline\n",
        None,
    ]


@pytest.mark.anyio
async def test_reads_several_messages_at_once(client, tracker):
    tracker.send_raw(message("a") + message("b"))
    messages = await follow(client)
    assert await messages.get() == "a"
    assert messages.has_more()
    assert await messages.get() == "b"
    messages.close()


@pytest.mark.anyio
async def test_a_server_that_stops_ends_the_messages(client, adb_server, tracker):
    messages = await follow(client)
    tracker.send("1A2B3C4D device")
    assert await messages.get()
    adb_server.stop()
    async with asyncio.timeout(5):
        assert await messages.get() is None


@pytest.mark.anyio
async def test_an_unreadable_message_is_an_error_and_ends_them(client, adb_server, tracker):
    messages = await follow(client)
    tracker.send_raw(b"private output")
    with pytest.raises(ToolExecutionError, match="^adb track-devices output could not be parsed$"):
        await messages.get()
    assert await messages.get() is None
    await wait_until(lambda: not adb_server.connections)


@pytest.mark.anyio
async def test_closing_ends_waiting_and_the_connection(client, adb_server, tracker):
    messages = await follow(client)
    await wait_until(lambda: tracker.followers == 1)
    waiting = asyncio.create_task(messages.get())
    await asyncio.sleep(0)
    messages.close()
    async with asyncio.timeout(5):
        assert await waiting is None
    assert await messages.get() is None
    await wait_until(lambda: tracker.followers == 0 and not adb_server.connections)


@pytest.mark.anyio
async def test_a_service_that_the_server_refuses_is_an_error(client, adb_server):
    with pytest.raises(ToolExecutionError, match="^adb track-devices command failed$"):
        await follow(client)
    await wait_until(lambda: not adb_server.connections)


@pytest.mark.anyio
async def test_giving_up_on_the_first_answer_closes_the_connection(client, adb_server):
    adb_server.devices = {"sleep": True}
    with pytest.raises(TimeoutError):
        async with asyncio.timeout(1):
            await client.follow(DEVICES, command="devices")
    await wait_until(lambda: not adb_server.connections)
