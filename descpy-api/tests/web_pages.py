"""Request headers that mark a call as coming from a web page."""

import pytest

WEB_PAGE_HEADERS = [
    pytest.param({"Origin": "https://evil.example"}, id="other-site"),
    pytest.param({"Origin": "http://127.0.0.1:3000"}, id="other-local-port"),
    pytest.param({"Origin": "null"}, id="opaque-origin"),
    pytest.param({"Host": "evil.example:8000"}, id="dns-rebinding"),
    pytest.param(
        {"Host": "evil.example:8000", "Origin": "http://evil.example:8000"},
        id="dns-rebinding-same-origin",
    ),
]
