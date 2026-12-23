"""Icon sync through the public app list and local sidecar, with no Android device."""

import base64
import struct
import sys
import zlib

import pytest

SERIAL = "1A2B3C4D"
PROVIDER = "content://app.descpy.iconprovider"
PACKAGE = "com.example.music"
APPS = f"[server] INFO: List of apps:\n - Music                        {PACKAGE}\n"
HEADERS = {"x-descpy-app-icons": "1"}


def png64() -> bytes:
    def chunk(name: bytes, payload: bytes) -> bytes:
        return (
            struct.pack(">I", len(payload))
            + name
            + payload
            + struct.pack(">I", zlib.crc32(name + payload))
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress((b"\0" + b"\x14\x85\xef\xff" * 64) * 64))
        + chunk(b"IEND", b"")
    )


ICON = base64.b64encode(png64()).decode("ascii")


def icon_url(serial: str = SERIAL) -> str:
    return f"/devices/{serial}/apps/icons"


def content_args(user: str = "10", package: str = PACKAGE) -> str:
    return (
        f"-s {SERIAL} shell content call --uri {PROVIDER} --user {user}"
        f" --method icons_v1 --arg {package}"
    )


@pytest.fixture
def list_music(client, use_manifest, fake_executable):
    def use(reply=None, *, user="10"):
        use_manifest(
            binary=fake_executable(replies={f"--list-apps --serial={SERIAL}": {"output": APPS}}),
            adb=fake_executable(
                replies={
                    f"-s {SERIAL} shell am get-current-user": {"output": user},
                    content_args(user): reply
                    or {"output": f"Result: Bundle[{{icons={PACKAGE}:{ICON}}}]"},
                },
            ),
        )
        result = client.get(f"/devices/{SERIAL}/apps")
        assert result.status_code == 200
        assert result.json()["apps"] == [
            {"name": "Music", "package": PACKAGE, "kind": "user", "asleep": False}
        ]

    return use


def test_loads_only_listed_icons_for_the_exact_device_current_user(client, list_music, spawned):
    list_music()
    report = client.post(icon_url(), headers=HEADERS, json={"packages": [PACKAGE, "other.app"]})
    assert report.status_code == 200
    assert report.headers["cache-control"] == "no-store"
    assert report.json() == {"icons": {PACKAGE: ICON}}
    assert content_args().split() == spawned[-2][0][0][1:]
    assert spawned[-1][0][0][1:] == f"-s {SERIAL} shell am get-current-user".split()
    before = len(spawned)
    other = client.post(icon_url("OTHER"), headers=HEADERS, json={"packages": [PACKAGE]})
    assert other.json() == {"icons": {}}
    assert len(spawned) == before


@pytest.mark.parametrize(
    "reply",
    [
        {"exit_code": 2, "output": "private text"},
        {"output": "Result: Bundle[{icons=}]"},
        {"output": "Result: Bundle[{icons=com.example.music:bm90IGEgcG5n}]"},
        {"output": f"Result: Bundle[{{icons=other.app:{ICON}}}]"},
    ],
)
def test_missing_failed_or_malformed_helper_keeps_fallback(client, list_music, reply):
    list_music(reply)
    report = client.post(icon_url(), headers=HEADERS, json={"packages": [PACKAGE]})
    assert report.status_code == 200
    assert report.json() == {"icons": {}}
    assert "private text" not in report.text


def test_does_not_guess_a_user_when_foreground_user_is_unavailable(client, list_music, spawned):
    list_music(user="unknown")
    report = client.post(icon_url(), headers=HEADERS, json={"packages": [PACKAGE]})
    assert report.json() == {"icons": {}}
    assert spawned[-1][0][0][1:] == f"-s {SERIAL} shell am get-current-user".split()


def test_protects_browser_requests_and_validates_package_input(client, spawned):
    assert client.post(icon_url(), json={"packages": [PACKAGE]}).status_code == 403
    for headers in (
        {**HEADERS, "origin": "https://example.invalid"},
        {**HEADERS, "host": "example.invalid"},
    ):
        assert (
            client.post(icon_url(), headers=headers, json={"packages": [PACKAGE]}).status_code
            == 403
        )
    for packages in ([PACKAGE] * 13, ["app;echo"], []):
        assert (
            client.post(icon_url(), headers=HEADERS, json={"packages": packages}).status_code == 422
        )
    assert not spawned


def test_discards_icons_if_android_changes_user_during_transfer(
    client, use_manifest, fake_executable, tmp_path
):
    stamp = tmp_path / "foreground-user-request"
    probe = (
        "import pathlib, sys; marker = pathlib.Path(sys.argv[1]); "
        "print(11 if marker.exists() else 10); marker.touch()"
    )
    python = getattr(sys, "_base_executable", sys.executable)
    use_manifest(
        binary=fake_executable(replies={f"--list-apps --serial={SERIAL}": {"output": APPS}}),
        adb=fake_executable(
            replies={
                f"-s {SERIAL} shell am get-current-user": {
                    "run": [python, "-c", probe, str(stamp)]
                },
                content_args(): {"output": f"Result: Bundle[{{icons={PACKAGE}:{ICON}}}]"},
            },
        ),
    )
    assert client.get(f"/devices/{SERIAL}/apps").status_code == 200
    report = client.post(icon_url(), headers=HEADERS, json={"packages": [PACKAGE]})
    assert report.json() == {"icons": {}}
    assert stamp.exists()


def test_helper_output_is_bounded_while_reading(client, list_music):
    python = getattr(sys, "_base_executable", sys.executable)
    list_music({"run": [python, "-c", "print('A' * 700000)"]})
    report = client.post(icon_url(), headers=HEADERS, json={"packages": [PACKAGE]})
    assert report.status_code == 200
    assert report.json() == {"icons": {}}
