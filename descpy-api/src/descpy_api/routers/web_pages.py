from typing import Any

from fastapi import HTTPException, Request, status

from descpy_api.routers.errors import ToolErrorResponse

_LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost"})

# Documents the 403 of `reject_web_pages` on a route.
WEB_PAGE_RESPONSES: dict[int | str, dict[str, Any]] = {
    status.HTTP_403_FORBIDDEN: {
        "model": ToolErrorResponse,
        "description": "The request came from a web page or used a non-local host name",
    },
}


def reject_web_pages(request: Request) -> None:
    """Stop web pages from calling this API through the user's browser.

    Browsers send `Origin` with every cross-site POST, and the Host check covers DNS
    rebinding. Local programs are not stopped: that needs the per-launch token (ADR-0001).
    """
    origin = request.headers.get("origin")
    own_origin = f"{request.url.scheme}://{request.url.netloc}"
    is_local_host = request.url.hostname in _LOCAL_HOSTS
    if not is_local_host or (origin is not None and origin != own_origin):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "cross-site requests are not allowed")
