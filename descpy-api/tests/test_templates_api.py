"""HTTP API tests for `/templates`, against real SQLite."""

import pytest
from web_pages import WEB_PAGE_HEADERS

URL = "/templates"
SELECTED_URL = "/templates/selected"
DEFAULT_SETTINGS = {
    "starting_size": "phone",
    "on_close": "close",
    "on_open": "resume",
    "keyboard": "phone",
    "audio": True,
    "quality": "best",
}
CHANGED_SETTINGS = {
    "starting_size": "1440p",
    "on_close": "move",
    "on_open": "restart",
    "keyboard": "window",
    "audio": False,
    "quality": "balanced",
}
DEFAULT = {"id": 0, "name": "Default", "built_in": True, **DEFAULT_SETTINGS}
WORK = {"name": "Work chat", **CHANGED_SETTINGS}
STORAGE_ERROR = {"detail": "storage unavailable"}
NAME_TAKEN = {"detail": "a template with this name already exists"}
NOT_FOUND = {"detail": "there is no such template"}


def saved(template_id: int, body: dict) -> dict:
    return {"id": template_id, "built_in": False, **body}


def listed(client) -> tuple[list[dict], int]:
    response = client.get(URL)
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"templates", "selected_id"}
    return body["templates"], body["selected_id"]


def test_first_use_lists_only_default(client):
    assert listed(client) == ([DEFAULT], 0)


def test_creates_and_lists_in_the_order_of_creation(client):
    response = client.post(URL, json=WORK)
    assert response.status_code == 201
    assert response.json() == saved(1, WORK)
    response = client.post(URL, json={"name": "  Big browser "})
    assert response.status_code == 201
    big = saved(2, {"name": "Big browser", **DEFAULT_SETTINGS})
    assert response.json() == big
    assert listed(client) == ([DEFAULT, saved(1, WORK), big], 0)


def test_updates_every_field(client):
    client.post(URL, json={"name": "Chat"})
    response = client.put(f"{URL}/1", json=WORK)
    assert response.status_code == 200
    assert response.json() == saved(1, WORK)
    assert listed(client) == ([DEFAULT, saved(1, WORK)], 0)


def test_picks_a_template_until_it_is_deleted(client):
    client.post(URL, json=WORK)
    response = client.put(SELECTED_URL, json={"id": 1})
    assert response.status_code == 204
    assert response.content == b""
    assert listed(client)[1] == 1

    response = client.delete(f"{URL}/1")
    assert response.status_code == 204
    assert response.content == b""
    assert listed(client) == ([DEFAULT], 0)


def test_picks_default_again(client):
    client.post(URL, json=WORK)
    client.put(SELECTED_URL, json={"id": 1})
    assert client.put(SELECTED_URL, json={"id": 0}).status_code == 204
    assert listed(client)[1] == 0


@pytest.mark.parametrize("name", [" work CHAT ", "default", "Default"])
def test_a_taken_name_is_409(client, name):
    client.post(URL, json=WORK)
    client.post(URL, json={"name": "Other"})
    before = listed(client)
    response = client.post(URL, json={**WORK, "name": name})
    assert (response.status_code, response.json()) == (409, NAME_TAKEN)
    response = client.put(f"{URL}/2", json={**WORK, "name": name})
    assert (response.status_code, response.json()) == (409, NAME_TAKEN)
    assert listed(client) == before


def test_an_unknown_template_is_404(client):
    for response in (
        client.put(f"{URL}/9", json=WORK),
        client.delete(f"{URL}/9"),
        client.put(SELECTED_URL, json={"id": 9}),
    ):
        assert (response.status_code, response.json()) == (404, NOT_FOUND)
    assert listed(client) == ([DEFAULT], 0)


INVALID_FIELDS = [
    pytest.param({"name": ""}, id="no-name"),
    pytest.param({"name": "   "}, id="only-spaces"),
    pytest.param({"name": "a" * 41}, id="long-name"),
    pytest.param({"name": "a\nb"}, id="line-break"),
    pytest.param({"name": 5}, id="number-as-name"),
    pytest.param({"name": None}, id="null-name"),
    *(
        pytest.param({field: value}, id=f"{field}-{value}")
        for field in ("starting_size", "on_close", "on_open", "keyboard", "quality")
        for value in ("ultra", "", None, 1)
    ),
    pytest.param({"audio": "yes"}, id="audio-text"),
    pytest.param({"audio": 1}, id="audio-number"),
    pytest.param({"audio": None}, id="audio-null"),
    pytest.param({"max_size": 800}, id="flag"),
    pytest.param({"record": "x.mp4"}, id="record"),
    pytest.param({"start_app": "com.android.chrome"}, id="app"),
    pytest.param({"id": 7}, id="id"),
    pytest.param({"built_in": True}, id="built-in"),
]


@pytest.mark.parametrize("change", INVALID_FIELDS)
def test_an_invalid_value_is_422_and_changes_nothing(client, change):
    client.post(URL, json=WORK)
    body = {**WORK, "name": "Other", **change}
    assert client.post(URL, json=body).status_code == 422
    assert client.put(f"{URL}/1", json=body).status_code == 422
    assert listed(client) == ([DEFAULT, saved(1, WORK)], 0)


@pytest.mark.parametrize("missing", WORK)
def test_an_update_needs_every_field(client, missing):
    client.post(URL, json=WORK)
    body = {field: value for field, value in WORK.items() if field != missing}
    assert client.put(f"{URL}/1", json=body).status_code == 422
    assert listed(client) == ([DEFAULT, saved(1, WORK)], 0)


def test_a_new_template_needs_a_name(client):
    assert client.post(URL, json=CHANGED_SETTINGS).status_code == 422


def test_half_a_character_in_a_name_is_422(client):
    # JSON can write it, but no database can store it.
    response = client.post(
        URL, content=rb'{"name": "a\ud800"}', headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 422
    [error] = response.json()["detail"]
    assert (error["loc"], error["input"]) == (["body", "name"], "a\ud800")


@pytest.mark.parametrize("template_id", ["0", "-1", "x", "1.5", str(2**63)])
def test_an_invalid_id_in_the_path_is_422(client, template_id):
    assert client.put(f"{URL}/{template_id}", json=WORK).status_code == 422
    assert client.delete(f"{URL}/{template_id}").status_code == 422


@pytest.mark.parametrize("value", [-1, True, "1", 1.5, None, 2**63])
def test_an_invalid_id_to_pick_is_422(client, value):
    client.post(URL, json=WORK)
    assert client.put(SELECTED_URL, json={"id": value}).status_code == 422
    assert client.put(SELECTED_URL, json={"id": 1, "name": "x"}).status_code == 422
    assert client.put(SELECTED_URL, json={}).status_code == 422
    assert listed(client)[1] == 0


EVERY_ENDPOINT = pytest.mark.parametrize(
    ("method", "url", "body"),
    [
        ("GET", URL, None),
        ("POST", URL, {"name": "Other"}),
        ("PUT", f"{URL}/1", {**WORK, "name": "Other"}),
        ("DELETE", f"{URL}/1", None),
        ("PUT", SELECTED_URL, {"id": 1}),
    ],
    ids=["list", "create", "update", "delete", "pick"],
)


@EVERY_ENDPOINT
@pytest.mark.parametrize("headers", WEB_PAGE_HEADERS)
def test_rejects_web_pages(client, method, url, body, headers):
    client.post(URL, json=WORK)
    assert client.request(method, url, json=body, headers=headers).status_code == 403
    assert listed(client) == ([DEFAULT, saved(1, WORK)], 0)


@EVERY_ENDPOINT
def test_a_broken_database_is_503_without_details(client, data_dir, method, url, body):
    data_dir.mkdir()
    (data_dir / "descpy.db").write_bytes(b"not a database" * 500)
    response = client.request(method, url, json=body)
    assert (response.status_code, response.json()) == (503, STORAGE_ERROR)


def test_openapi_documents_every_answer(client):
    schema = client.get("/openapi.json").json()
    paths = schema["paths"]
    common = {"403", "503"}
    assert set(paths[URL]["get"]["responses"]) == {"200", *common}
    assert set(paths[URL]["post"]["responses"]) == {"201", "409", "422", *common}
    one = paths[f"{URL}/{{template_id}}"]
    assert set(one["put"]["responses"]) == {"200", "404", "409", "422", *common}
    assert set(one["delete"]["responses"]) == {"204", "404", "422", *common}
    assert set(paths[SELECTED_URL]["put"]["responses"]) == {"204", "404", "422", *common}
    models = schema["components"]["schemas"]
    assert models["TemplateCreateRequest"]["required"] == ["name"]
    assert set(models["TemplateUpdateRequest"]["required"]) == set(WORK)
