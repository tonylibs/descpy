"""Apps that the phone has put to sleep, which scrcpy leaves out of its list."""

import json

import pytest

from descpy_api.domain.apps.entities import AppKind, DeviceApp
from descpy_api.domain.errors import ToolExecutionError
from descpy_api.infrastructure.adb.server import AdbServer
from descpy_api.infrastructure.adb.sleeping_apps import LIST_SLEEPING, parse_sleeping_apps
from descpy_api.infrastructure.core.process_runner import ProcessRunner
from descpy_api.infrastructure.scrcpy.adapter import ScrcpyAdapter
from descpy_api.infrastructure.scrcpy.phone_sound import PhoneSound
from descpy_api.infrastructure.scrcpy.start_queue import StartQueue

SERIAL = "1A2B3C4D"
CHROME = DeviceApp("Chrome", "com.android.chrome", AppKind.SYSTEM)
MUSIC = DeviceApp("com.example.music", "com.example.music", AppKind.USER, asleep=True)
STUDIO = DeviceApp("com.example.studio", "com.example.studio", AppKind.SYSTEM, asleep=True)
SCRCPY_OUTPUT = """\
[server] INFO: List of apps:
 * Chrome                         com.android.chrome
"""
# Chrome is awake, Tips was disabled by the user and has no launcher entry any more, and
# Music has two entries.
ADB_OUTPUT = """\
5 activities found:
  priority=0 preferredOrder=0 match=0x108000 specificIndex=-1 isDefault=true
    com.android.chrome/com.google.android.apps.chrome.Main
  priority=0 preferredOrder=0 match=0x108000 specificIndex=-1 isDefault=true
    com.example.music/.Main
  priority=0 preferredOrder=0 match=0x108000 specificIndex=-1 isDefault=true
    com.example.music/.Shell$Search
  priority=0 preferredOrder=0 match=0x108000 specificIndex=-1 isDefault=true
    com.example.studio/com.example.studio.Drawing
===
package:com.example.music
package:com.example.studio
package:com.example.tips
===
package:com.example.music
package:com.example.tips
"""


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_finds_disabled_apps_with_a_launcher_entry(newline):
    assert parse_sleeping_apps(ADB_OUTPUT.replace("\n", newline)) == [MUSIC, STUDIO]


def test_finds_none():
    assert parse_sleeping_apps("No activities found\n===\n===\n") == []


@pytest.mark.parametrize("output", ["", "cmd: Can't find service: package", "===\n"])
def test_output_without_all_parts_is_an_error(output):
    with pytest.raises(ToolExecutionError, match="^adb sleeping apps output could not be parsed$"):
        parse_sleeping_apps(output)


@pytest.fixture
def adapter(tmp_path, fake_adb, fake_executable, adb_server):
    """Make an adapter whose adb answers the question for sleeping apps as given."""

    def make(**reply):
        adb_server.shells[SERIAL, LIST_SLEEPING] = reply
        paths = {"scrcpy": fake_executable(SCRCPY_OUTPUT), "adb": fake_adb()}
        manifest = tmp_path / "tools.json"
        manifest.write_text(json.dumps({k: {"path": str(v)} for k, v in paths.items()}))
        runner = ProcessRunner(manifest)
        return ScrcpyAdapter(runner, AdbServer(runner), StartQueue(), PhoneSound())

    return make


@pytest.mark.anyio
async def test_adds_sleeping_apps_to_the_list(adapter, adb_server):
    assert await adapter(output=ADB_OUTPUT).list_apps(SERIAL) == [CHROME, MUSIC, STUDIO]
    assert adb_server.shell_calls == [(SERIAL, LIST_SLEEPING)]


@pytest.mark.anyio
async def test_an_app_that_scrcpy_listed_is_awake(adapter):
    # It can be woken between the two lists.
    output = ADB_OUTPUT.replace("com.example.studio", "com.android.chrome")
    assert await adapter(output=output).list_apps(SERIAL) == [CHROME, MUSIC]


@pytest.mark.anyio
@pytest.mark.parametrize(
    "reply",
    [
        pytest.param({"output": "private output", "exit_code": 1}, id="failed"),
        pytest.param({"output": "private output"}, id="unknown-output"),
        pytest.param({"sleep": True}, id="hangs"),
    ],
)
async def test_lists_the_other_apps_when_adb_fails(adapter, monkeypatch, caplog, reply):
    monkeypatch.setattr("descpy_api.infrastructure.adb.sleeping_apps.SLEEPING_TIMEOUT_SECONDS", 0.5)
    assert await adapter(**reply).list_apps(SERIAL) == [CHROME]
    assert "could not list the sleeping apps" in caplog.text
    assert "private" not in caplog.text
