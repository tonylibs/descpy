import logging

import pytest

from descpy_api.domain.devices.entities import AndroidVersion, Device, DeviceState
from descpy_api.domain.errors import ToolExecutionError, ToolUnavailableError
from descpy_api.infrastructure.adb import adapter
from descpy_api.infrastructure.adb.adapter import (
    AttachedDevice,
    get_adb_version,
    list_devices,
    parse_devices,
    read_android_version,
)
from descpy_api.infrastructure.core.process_runner import ProcessRunner

RUNNER = ProcessRunner()
USB_LINE = (
    "1A2B3C4D               device usb:1-1 product:shiba model:Pixel_8 device:shiba transport_id:1"
)
WIFI_SERIAL = "adb-R5CT1234-O3kYuP._adb-tls-connect._tcp"
WIFI_LINE = f"{WIFI_SERIAL} device product:pa3qxxx model:SM_S938B device:pa3q transport_id:2"


def listing(*lines, newline="\n"):
    return newline.join(["List of devices attached", *lines, "", ""])


def attached(serial, state=DeviceState.READY, model=None):
    return AttachedDevice(serial=serial, state=state, model=model)


@pytest.mark.anyio
async def test_version_is_parsed(fake_adb):
    assert await get_adb_version(RUNNER, fake_adb()) == "1.0.41"


@pytest.mark.anyio
@pytest.mark.parametrize("output", ["", "hello", "hello\nAndroid Debug Bridge version 1.0.41"])
async def test_unrecognized_version_output_raises(fake_adb, output):
    with pytest.raises(ToolExecutionError, match="could not be parsed"):
        await get_adb_version(RUNNER, fake_adb(version={"output": output}))


@pytest.mark.anyio
async def test_failing_version_command_raises(fake_adb):
    with pytest.raises(ToolExecutionError, match="adb version command failed with exit status 7"):
        await get_adb_version(RUNNER, fake_adb(version={"output": "private", "exit_code": 7}))


@pytest.mark.anyio
async def test_hanging_version_command_raises(fake_adb):
    with pytest.raises(ToolExecutionError, match="timed out"):
        await get_adb_version(RUNNER, fake_adb(version={"sleep": True}), timeout=0.05)


@pytest.mark.anyio
async def test_unstartable_adb_is_unavailable(tmp_path):
    with pytest.raises(ToolUnavailableError, match="adb unavailable"):
        await get_adb_version(RUNNER, tmp_path / "missing.exe")


@pytest.mark.parametrize(
    ("adb_state", "expected"),
    [
        ("device", DeviceState.READY),
        ("unauthorized", DeviceState.UNAUTHORIZED),
        ("authorizing", DeviceState.UNAUTHORIZED),
        ("offline", DeviceState.OFFLINE),
        ("connecting", DeviceState.OFFLINE),
        ("recovery", DeviceState.OFFLINE),
        ("sideload", DeviceState.OFFLINE),
        ("rescue", DeviceState.OFFLINE),
        ("bootloader", DeviceState.OFFLINE),
        ("host", DeviceState.OFFLINE),
        ("detached", DeviceState.OFFLINE),
        (
            "no permissions (missing udev rules? user is in the plugdev group); see [http://x]",
            DeviceState.OFFLINE,
        ),
    ],
)
def test_parse_maps_every_adb_state(adb_state, expected):
    output = listing(f"1A2B3C4D               {adb_state} transport_id:1")
    assert parse_devices(output) == [attached("1A2B3C4D", expected)]


def test_parse_reads_usb_and_wifi_devices():
    assert parse_devices(listing(USB_LINE, WIFI_LINE)) == [
        attached("1A2B3C4D", model="Pixel_8"),
        attached(WIFI_SERIAL, model="SM_S938B"),
    ]


def test_parse_keeps_spaces_in_serials():
    serial = "adb-R5CT1234-O3kYuP (2)._adb-tls-connect._tcp"
    output = listing(f"{serial} device product:x model:Pixel_8 device:y transport_id:3")
    assert parse_devices(output) == [attached(serial, model="Pixel_8")]


def test_parse_accepts_windows_line_ends():
    output = listing(USB_LINE, "5E6F               offline", newline="\r\n")
    assert parse_devices(output) == [
        attached("1A2B3C4D", model="Pixel_8"),
        attached("5E6F", DeviceState.OFFLINE),
    ]


def test_parse_accepts_no_devices():
    assert parse_devices(listing()) == []


def test_parse_ignores_notices_before_the_header():
    output = "* daemon not running; starting now at tcp:5037\n" + listing(USB_LINE)
    assert parse_devices(output) == [attached("1A2B3C4D", model="Pixel_8")]


@pytest.mark.parametrize("output", ["", "hello", USB_LINE])
def test_parse_rejects_output_without_header(output):
    with pytest.raises(ToolExecutionError, match="could not be parsed"):
        parse_devices(output)


def test_parse_skips_and_logs_an_unknown_state(caplog):
    devices = parse_devices(listing("5E6F               levitating transport_id:9", USB_LINE))
    assert devices == [attached("1A2B3C4D", model="Pixel_8")]
    [record] = [record for record in caplog.records if record.levelno == logging.WARNING]
    assert "levitating" in record.getMessage()


@pytest.mark.anyio
async def test_ready_devices_use_their_own_names(fake_adb):
    binary = fake_adb(
        USB_LINE,
        WIFI_LINE,
        names={"1A2B3C4D": {"output": "Work phone"}, WIFI_SERIAL: {"output": "Galaxy S25"}},
    )
    assert await list_devices(RUNNER, binary) == [
        Device(name="Work phone", serial="1A2B3C4D", state=DeviceState.READY),
        Device(name="Galaxy S25", serial=WIFI_SERIAL, state=DeviceState.READY),
    ]


@pytest.mark.anyio
@pytest.mark.parametrize(
    "reply",
    [
        pytest.param({"output": "null"}, id="unset"),
        pytest.param({"output": ""}, id="empty"),
        pytest.param({"output": "private", "exit_code": 1}, id="failing"),
        pytest.param({"output": "late", "sleep": True}, id="hanging"),
    ],
)
async def test_name_falls_back_to_the_model(fake_adb, monkeypatch, reply):
    monkeypatch.setattr(adapter, "NAME_TIMEOUT_SECONDS", 0.5)
    [device] = await list_devices(RUNNER, fake_adb(USB_LINE, names={"1A2B3C4D": reply}))
    assert device.name == "Pixel 8"


@pytest.mark.anyio
async def test_name_falls_back_to_the_serial_without_a_model(fake_adb):
    [device] = await list_devices(RUNNER, fake_adb("1A2B3C4D               device transport_id:1"))
    assert device.name == "1A2B3C4D"


@pytest.mark.anyio
async def test_devices_that_are_not_ready_are_not_asked(fake_adb, spawned):
    binary = fake_adb(
        "R5CT1234               unauthorized transport_id:1",
        "5E6F                   offline product:x model:Moto_G device:y transport_id:2",
    )
    assert await list_devices(RUNNER, binary) == [
        Device(name="Moto G", serial="5E6F", state=DeviceState.OFFLINE),
        Device(name="R5CT1234", serial="R5CT1234", state=DeviceState.UNAUTHORIZED),
    ]
    assert [args[0][1:] for args, _kwargs, _process in spawned] == [["devices", "-l"]]


@pytest.mark.anyio
async def test_failing_listing_raises(fake_adb):
    with pytest.raises(ToolExecutionError, match="adb devices command failed with exit status 1"):
        await list_devices(RUNNER, fake_adb(devices={"output": "private", "exit_code": 1}))


@pytest.mark.anyio
async def test_hanging_listing_raises(fake_adb, monkeypatch):
    monkeypatch.setattr(adapter, "LIST_TIMEOUT_SECONDS", 0.05)
    with pytest.raises(ToolExecutionError, match="timed out"):
        await list_devices(RUNNER, fake_adb(devices={"sleep": True}))


@pytest.mark.anyio
async def test_devices_are_listed_by_serial(fake_adb):
    binary = fake_adb(
        "5E6F                   offline transport_id:2",
        "1A2B3C4D               unauthorized transport_id:1",
    )
    assert [device.serial for device in await list_devices(RUNNER, binary)] == ["1A2B3C4D", "5E6F"]


# Android version


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("output", "expected"),
    [
        ("30\n11", AndroidVersion(release="11", api_level=30)),
        ("32\n12L", AndroidVersion(release="12L", api_level=32)),
        ("27\n8.1.0", AndroidVersion(release="8.1.0", api_level=27)),
    ],
)
async def test_reads_the_android_version(fake_adb, output, expected):
    binary = fake_adb(androids={"1A2B3C4D": {"output": output}})
    assert await read_android_version(RUNNER, binary, "1A2B3C4D") == expected


UNREADABLE_VERSIONS = [
    pytest.param({"output": ""}, id="empty"),
    pytest.param({"output": "36"}, id="no-release"),
    pytest.param({"output": "private\n16"}, id="no-level"),
    pytest.param({"output": "36\n16", "exit_code": 1}, id="failing"),
    pytest.param({"output": "36\n16", "sleep": True}, id="hanging"),
]


@pytest.mark.anyio
@pytest.mark.parametrize("reply", UNREADABLE_VERSIONS)
async def test_unreadable_android_version_raises_without_output(fake_adb, monkeypatch, reply):
    monkeypatch.setattr(adapter, "ANDROID_VERSION_TIMEOUT_SECONDS", 0.5)
    with pytest.raises(ToolExecutionError, match="adb Android version") as caught:
        await read_android_version(RUNNER, fake_adb(androids={"1A2B3C4D": reply}), "1A2B3C4D")
    assert "private" not in str(caught.value)


@pytest.mark.anyio
async def test_ready_devices_have_an_android_version(fake_adb):
    binary = fake_adb(
        USB_LINE,
        WIFI_LINE,
        "5E6F                   offline transport_id:3",
        names={"1A2B3C4D": {"output": "Work phone"}},
        androids={"1A2B3C4D": {"output": "34\n14"}, "5E6F": {"output": "30\n11"}},
    )
    assert await list_devices(RUNNER, binary) == [
        Device("Work phone", "1A2B3C4D", DeviceState.READY, AndroidVersion("14", 34)),
        Device("5E6F", "5E6F", DeviceState.OFFLINE),
        Device("SM S938B", WIFI_SERIAL, DeviceState.READY),
    ]


@pytest.mark.anyio
@pytest.mark.parametrize("reply", UNREADABLE_VERSIONS)
async def test_unreadable_android_version_keeps_the_name(fake_adb, monkeypatch, reply):
    monkeypatch.setattr(adapter, "ANDROID_VERSION_TIMEOUT_SECONDS", 0.5)
    names = {"1A2B3C4D": {"output": "Work phone"}}
    binary = fake_adb(USB_LINE, names=names, androids={"1A2B3C4D": reply})
    assert await list_devices(RUNNER, binary) == [
        Device("Work phone", "1A2B3C4D", DeviceState.READY)
    ]


@pytest.mark.anyio
async def test_unreadable_name_keeps_the_android_version(fake_adb):
    binary = fake_adb(USB_LINE, androids={"1A2B3C4D": {"output": "34\n14"}})
    assert await list_devices(RUNNER, binary) == [
        Device("Pixel 8", "1A2B3C4D", DeviceState.READY, AndroidVersion("14", 34))
    ]
