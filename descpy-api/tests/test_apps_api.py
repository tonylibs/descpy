"""HTTP API tests for `GET /devices/{serial}/apps` and `POST /apps/run`."""

import time
from urllib.parse import quote

import pytest
from sound_processes import without_sound
from web_pages import WEB_PAGE_HEADERS

from descpy_api.infrastructure.adb.sleeping_apps import LIST_SLEEPING

SERIAL = "1A2B3C4D"
OTHER_SERIAL = "5E6F7A8B"
RUN_URL = "/apps/run"
CHROME = "com.android.chrome"
ZALO = "com.zing.zalo"
APPS_OUTPUT = f"""\
[server] INFO: Processing Android apps... (this may take some time)
[server] INFO: List of apps:
 - Zalo                           {ZALO}
 * Chrome                         {CHROME}
"""
EMPTY_OUTPUT = "[server] INFO: List of apps:"


def apps_url(serial: str = SERIAL) -> str:
    return f"/devices/{quote(serial, safe='')}/apps"


def list_args(serial: str = SERIAL) -> str:
    return f"--list-apps --serial={serial}"


@pytest.fixture
def use_scrcpy(use_manifest, fake_executable):
    """Use a scrcpy with the given app list per serial, which runs for a while otherwise."""

    def apply(lists: dict[str, str] | None = None) -> None:
        lists = {SERIAL: APPS_OUTPUT} if lists is None else lists
        replies = {list_args(serial): {"output": output} for serial, output in lists.items()}
        # An unexpected listing fails; opening an app doesn't look at the output.
        use_manifest(binary=fake_executable("unexpected", replies=replies))

    return apply


def scrcpy_processes(spawned) -> list[tuple]:
    """Leave out adb, which each listing asks for sleeping apps, and the sound."""
    return [call for call in without_sound(spawned) if "shell" not in call[0][0]]


def calls(spawned) -> list[list[str]]:
    return [sorted(args[0][1:]) for args, _kwargs, _process in scrcpy_processes(spawned)]


def opened(serial: str, package: str, title: str) -> list[str]:
    return [
        "--display-ime-policy=fallback",
        "--flex-display",
        "--keep-active",
        "--new-display=412x915/160",
        "--no-audio",
        "--no-vd-system-decorations",
        "--render-fit=letterbox",
        f"--serial={serial}",
        f"--start-app={package}",
        "--video-bit-rate=16M",
        f"--window-title={title}",
    ]


# GET /devices/{serial}/apps


def test_lists_apps_by_name(client, use_scrcpy, spawned):
    use_scrcpy()
    response = client.get(apps_url())
    assert response.status_code == 200
    assert response.json() == {
        "apps": [
            {"name": "Chrome", "package": CHROME, "kind": "system", "asleep": False},
            {"name": "Zalo", "package": ZALO, "kind": "user", "asleep": False},
        ]
    }
    assert calls(spawned) == [["--list-apps", f"--serial={SERIAL}"]]


def test_lists_and_opens_a_sleeping_app(client, use_manifest, fake_executable, adb_server, spawned):
    asleep = "com.example.music"
    lists = [f"    {asleep}/.Main", "===", f"package:{asleep}", "===", f"package:{asleep}"]
    adb_server.shells[SERIAL, LIST_SLEEPING] = {"output": "\n".join(lists)}
    use_manifest(binary=fake_executable(replies={list_args(): {"output": APPS_OUTPUT}}))
    apps = client.get(apps_url()).json()["apps"]
    assert [app["package"] for app in apps] == [CHROME, ZALO, asleep]
    assert apps[-1] == {"name": asleep, "package": asleep, "kind": "user", "asleep": True}

    response = client.post(RUN_URL, json={"serial": SERIAL, "package": asleep})
    assert response.status_code == 202
    assert calls(spawned)[1:] == [opened(SERIAL, asleep, asleep)]


def test_lists_no_apps(client, use_scrcpy):
    use_scrcpy({SERIAL: EMPTY_OUTPUT})
    response = client.get(apps_url())
    assert response.status_code == 200
    assert response.json() == {"apps": []}


@pytest.mark.parametrize("serial", ["192.168.1.2:5555", "adb-X (2)._adb-tls-connect._tcp"])
def test_passes_an_odd_serial_as_one_argument(client, use_scrcpy, spawned, serial):
    use_scrcpy({})
    client.get(apps_url(serial))
    assert calls(spawned) == [["--list-apps", f"--serial={serial}"]]


@pytest.mark.parametrize("exit_code", [0, 1], ids=["no-list", "failed"])
def test_a_failed_listing_returns_502_without_tool_output(
    client, use_manifest, fake_executable, exit_code
):
    use_manifest(binary=fake_executable("ERROR: private stack trace", exit_code=exit_code))
    response = client.get(apps_url())
    assert response.status_code == 502
    assert response.json()["detail"]
    assert "private" not in response.text


# POST /apps/run


def test_opens_a_listed_app_without_waiting(client, use_manifest, fake_executable, spawned):
    replies = {list_args(): {"output": APPS_OUTPUT}}
    use_manifest(binary=fake_executable(sleep=True, replies=replies))
    client.get(apps_url())
    spawned_before = len(calls(spawned))
    started = time.monotonic()

    response = client.post(RUN_URL, json={"serial": SERIAL, "package": CHROME})

    assert response.status_code == 202
    assert response.content == b""
    assert time.monotonic() - started < 1.5
    assert calls(spawned)[spawned_before:] == [opened(SERIAL, CHROME, "Chrome")]


def test_opens_two_apps_at_once(client, use_manifest, fake_executable, spawned):
    replies = {list_args(): {"output": APPS_OUTPUT}}
    use_manifest(binary=fake_executable(sleep=True, replies=replies))
    for package in (CHROME, ZALO):
        body = {"serial": SERIAL, "package": package}
        assert client.post(RUN_URL, json=body).status_code == 202
    # The apps are listed only for the first one, and both keep running.
    assert calls(spawned)[1:] == [opened(SERIAL, CHROME, "Chrome"), opened(SERIAL, ZALO, "Zalo")]
    assert [process.poll() for _args, _kwargs, process in scrcpy_processes(spawned)[1:]] == [
        None,
        None,
    ]


def test_opens_an_app_that_was_installed_after_the_last_list(client, use_scrcpy, spawned):
    use_scrcpy({SERIAL: EMPTY_OUTPUT})
    client.get(apps_url())
    use_scrcpy()
    assert client.post(RUN_URL, json={"serial": SERIAL, "package": ZALO}).status_code == 202
    assert calls(spawned)[-1] == opened(SERIAL, ZALO, "Zalo")


def test_an_app_name_cannot_add_a_flag(client, use_scrcpy, spawned):
    use_scrcpy({SERIAL: f"{EMPTY_OUTPUT}\n - --record=x.mp4 --no-control   {ZALO}"})
    assert client.post(RUN_URL, json={"serial": SERIAL, "package": ZALO}).status_code == 202
    assert calls(spawned)[-1] == opened(SERIAL, ZALO, "--record=x.mp4 --no-control")


def test_refuses_an_app_that_the_device_does_not_have(client, use_scrcpy, spawned):
    use_scrcpy({SERIAL: EMPTY_OUTPUT, OTHER_SERIAL: APPS_OUTPUT})
    client.get(apps_url(OTHER_SERIAL))
    response = client.post(RUN_URL, json={"serial": SERIAL, "package": CHROME})
    assert response.status_code == 404
    assert response.json() == {"detail": "the device has no such app"}
    assert all("--list-apps" in call for call in calls(spawned))


def test_opens_nothing_when_the_apps_cannot_be_listed(
    client, use_manifest, fake_executable, spawned
):
    use_manifest(binary=fake_executable("private output", exit_code=1))
    response = client.post(RUN_URL, json={"serial": SERIAL, "package": CHROME})
    assert response.status_code == 502
    assert "private" not in response.text
    assert calls(spawned) == [["--list-apps", f"--serial={SERIAL}"]]


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(None, id="no-body"),
        pytest.param({"serial": SERIAL}, id="no-package"),
        pytest.param({"package": CHROME}, id="no-serial"),
        pytest.param({"serial": "", "package": CHROME}, id="empty-serial"),
        pytest.param({"serial": "1A\x002B", "package": CHROME}, id="nul-serial"),
        pytest.param({"serial": SERIAL, "package": ""}, id="empty-package"),
        pytest.param({"serial": SERIAL, "package": 5}, id="number"),
        pytest.param({"serial": SERIAL, "package": f"+{CHROME}"}, id="stop-first"),
        pytest.param({"serial": SERIAL, "package": "?chrome"}, id="search-by-name"),
        pytest.param({"serial": SERIAL, "package": "--record=x.mp4"}, id="flag"),
        pytest.param({"serial": SERIAL, "package": f"{CHROME}\n"}, id="line-break"),
        pytest.param({"serial": SERIAL, "package": f"{CHROME};reboot"}, id="shell"),
        pytest.param({"serial": SERIAL, "package": "a" * 256}, id="too-long"),
        pytest.param({"serial": SERIAL, "package": CHROME, "new_display": "1x1"}, id="extra"),
        pytest.param({"serial": SERIAL, "package": CHROME, "name": "Chrome"}, id="name"),
        *(
            pytest.param({"serial": SERIAL, "package": CHROME, "template_id": value}, id=name)
            for name, value in {
                "negative-template": -1,
                "text-template": "1",
                "boolean-template": True,
                "fraction-template": 1.5,
                "null-template": None,
                "huge-template": 2**63,
            }.items()
        ),
    ],
)
def test_run_rejects_invalid_bodies(client, use_scrcpy, spawned, body):
    use_scrcpy()
    assert client.post(RUN_URL, json=body).status_code == 422
    assert spawned == []


EVERY_CHOICE_CHANGED = {
    "name": "Big browser",
    "starting_size": "1080p",
    "on_close": "move",
    "on_open": "restart",
    "keyboard": "window",
    "audio": False,
    "quality": "low",
}


def test_opens_an_app_with_a_user_template(client, use_scrcpy, spawned):
    use_scrcpy()
    template_id = client.post("/templates", json=EVERY_CHOICE_CHANGED).json()["id"]
    client.get(apps_url())
    already_started = len(spawned)

    body = {"serial": SERIAL, "package": CHROME, "template_id": template_id}
    assert client.post(RUN_URL, json=body).status_code == 202

    # Every process, so also none for the sound.
    assert [sorted(args[0][1:]) for args, _kwargs, _process in spawned[already_started:]] == [
        [
            "--display-ime-policy=local",
            "--flex-display",
            "--keep-active",
            "--max-fps=30.0",
            "--new-display=1920x1080/160",
            "--no-audio",
            "--no-vd-destroy-content",
            "--no-vd-system-decorations",
            "--render-fit=letterbox",
            f"--serial={SERIAL}",
            f"--start-app=+{CHROME}",
            "--video-bit-rate=2M",
            "--window-title=Chrome",
        ]
    ]


def test_the_picked_template_does_not_change_what_a_client_opens(client, use_scrcpy, spawned):
    use_scrcpy()
    template_id = client.post("/templates", json=EVERY_CHOICE_CHANGED).json()["id"]
    client.put("/templates/selected", json={"id": template_id})
    body = {"serial": SERIAL, "package": CHROME}
    assert client.post(RUN_URL, json=body).status_code == 202
    assert calls(spawned)[-1] == opened(SERIAL, CHROME, "Chrome")

    body["template_id"] = 0
    assert client.post(RUN_URL, json=body).status_code == 202
    assert calls(spawned)[-1] == opened(SERIAL, CHROME, "Chrome")


def test_a_deleted_template_opens_nothing(client, use_scrcpy, spawned):
    use_scrcpy()
    template_id = client.post("/templates", json=EVERY_CHOICE_CHANGED).json()["id"]
    client.delete(f"/templates/{template_id}")
    body = {"serial": SERIAL, "package": CHROME, "template_id": template_id}
    response = client.post(RUN_URL, json=body)
    assert response.status_code == 404
    assert response.json() == {"detail": "there is no such template"}
    assert spawned == []


def test_opens_with_default_when_the_database_cannot_be_used(client, use_scrcpy, spawned, data_dir):
    data_dir.mkdir()
    (data_dir / "descpy.db").write_bytes(b"not a database" * 500)
    use_scrcpy()
    body = {"serial": SERIAL, "package": CHROME}
    assert client.post(RUN_URL, json=body).status_code == 202
    assert calls(spawned)[-1] == opened(SERIAL, CHROME, "Chrome")
    response = client.post(RUN_URL, json={**body, "template_id": 1})
    assert response.status_code == 503
    assert response.json() == {"detail": "storage unavailable"}


# Both


@pytest.mark.parametrize(
    ("method", "url", "body"),
    [("GET", apps_url(), None), ("POST", RUN_URL, {"serial": SERIAL, "package": CHROME})],
    ids=["list", "run"],
)
class TestBoth:
    @pytest.mark.parametrize("missing", ["scrcpy", "adb"])
    def test_a_missing_tool_returns_503(
        self, client, use_manifest, fake_executable, tmp_path, spawned, method, url, body, missing
    ):
        tools = {"binary": fake_executable()}
        tools["binary" if missing == "scrcpy" else "adb"] = tmp_path / "missing.exe"
        use_manifest(**tools)
        response = client.request(method, url, json=body)
        assert response.status_code == 503
        assert f"{missing} unavailable" in response.json()["detail"]
        assert spawned == []

    @pytest.mark.parametrize("headers", WEB_PAGE_HEADERS)
    def test_rejects_web_pages(self, client, use_scrcpy, spawned, method, url, body, headers):
        use_scrcpy()
        response = client.request(method, url, json=body, headers=headers)
        assert response.status_code == 403
        assert spawned == []


def test_a_tool_that_disappeared_returns_503(client, use_scrcpy, use_manifest, tmp_path, spawned):
    use_scrcpy()
    client.get(apps_url())
    use_manifest(binary=tmp_path / "missing.exe")
    response = client.post(RUN_URL, json={"serial": SERIAL, "package": CHROME})
    assert response.status_code == 503
    assert len(calls(spawned)) == 1


def test_openapi_documents_both_endpoints(client):
    schema = client.get("/openapi.json").json()
    listing = schema["paths"]["/devices/{serial}/apps"]["get"]["responses"]
    run = schema["paths"][RUN_URL]["post"]["responses"]
    assert {"200", "403", "422", "502", "503"} == set(listing)
    assert {"202", "403", "404", "422", "502", "503"} == set(run)
    models = schema["components"]["schemas"]
    assert set(models["DeviceAppResponse"]["required"]) == {"name", "package", "kind", "asleep"}
    assert set(models["AppKind"]["enum"]) == {"user", "system"}
    assert models["AppRunRequest"]["additionalProperties"] is False
    assert set(models["AppRunRequest"]["properties"]) == {"serial", "package", "template_id"}
