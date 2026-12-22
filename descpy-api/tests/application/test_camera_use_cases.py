"""Use-case unit tests for Camera, using in-memory fakes."""

import pytest

from descpy_api.application.camera.get_settings import GetCameraSettings
from descpy_api.application.camera.run_camera import RunCamera
from descpy_api.domain.camera.entities import CameraFacing, CameraQuality, CameraSettings
from descpy_api.domain.devices.entities import AndroidVersion
from descpy_api.domain.errors import (
    StorageError,
    ToolExecutionError,
    ToolUnavailableError,
    UnsupportedDeviceError,
)

SERIAL = "1A2B3C4D"
ANDROID_12 = AndroidVersion(release="12", api_level=31)
PREVIOUS = CameraSettings(quality=CameraQuality.HD)
CHOSEN = CameraSettings(facing=CameraFacing.FRONT, microphone=True)


class FakePhone:
    """Stands in for the version reader, the launcher and the store, and records their order."""

    def __init__(self, android=ANDROID_12, *, version=None, launch=None, save=None):
        self.android = android
        self.errors = {"version": version, "launch": launch, "save": save}
        self.calls = []
        self.options = None
        self.saved = PREVIOUS

    def _record(self, call):
        self.calls.append(call)
        if self.errors[call]:
            raise self.errors[call]

    async def read_android_version(self, serial):
        assert serial == SERIAL
        self._record("version")
        return self.android

    async def launch_watched(self, options):
        self.options = options
        self._record("launch")

    async def load(self):
        return self.saved

    async def save(self, settings):
        self._record("save")
        self.saved = settings


def run(phone):
    return RunCamera(phone, phone, phone).execute(SERIAL, CHOSEN)


@pytest.mark.anyio
async def test_get_settings_returns_saved_values_or_defaults():
    phone = FakePhone()
    assert await GetCameraSettings(phone).execute() == PREVIOUS
    phone.saved = None
    assert await GetCameraSettings(phone).execute() == CameraSettings()


@pytest.mark.anyio
async def test_checks_the_version_then_launches_then_saves():
    phone = FakePhone()
    await run(phone)
    assert phone.calls == ["version", "launch", "save"]
    assert phone.options == CHOSEN.to_profiler().to_scrcpy_options(SERIAL)
    assert phone.saved == CHOSEN


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("phone", "error", "message", "calls"),
    [
        pytest.param(
            FakePhone(AndroidVersion(release="11", api_level=30)),
            UnsupportedDeviceError,
            "Camera needs Android 12 or later. This phone has Android 11.",
            ["version"],
            id="too-old",
        ),
        pytest.param(
            FakePhone(version=ToolExecutionError("adb failed with exit status 1")),
            ToolExecutionError,
            "The phone didn't answer. Check that it is connected, then try again.",
            ["version"],
            id="no-answer",
        ),
        pytest.param(
            FakePhone(launch=ToolExecutionError("scrcpy ended with exit status 2")),
            ToolExecutionError,
            "The camera couldn't be opened. Close other apps that use the camera or choose a "
            "lower quality, then try again.",
            ["version", "launch"],
            id="not-opened",
        ),
        pytest.param(
            FakePhone(version=ToolUnavailableError("adb unavailable")),
            ToolUnavailableError,
            "adb unavailable",
            ["version"],
            id="no-adb",
        ),
        pytest.param(
            FakePhone(launch=ToolUnavailableError("scrcpy unavailable")),
            ToolUnavailableError,
            "scrcpy unavailable",
            ["version", "launch"],
            id="no-scrcpy",
        ),
    ],
)
async def test_failures_have_a_plain_message_and_save_nothing(phone, error, message, calls):
    with pytest.raises(error) as caught:
        await run(phone)
    assert str(caught.value) == message
    assert phone.calls == calls
    assert phone.saved == PREVIOUS


@pytest.mark.anyio
async def test_the_technical_cause_is_logged(caplog):
    with pytest.raises(ToolExecutionError):
        await run(FakePhone(launch=ToolExecutionError("scrcpy ended with exit status 2")))
    assert "exit status 2" in caplog.text


@pytest.mark.anyio
async def test_succeeds_and_logs_when_saving_fails(caplog):
    await run(FakePhone(save=StorageError("disk full")))
    assert "could not save the settings of camera" in caplog.text
