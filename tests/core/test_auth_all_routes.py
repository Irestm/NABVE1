from __future__ import annotations

import asyncio
import re
from collections.abc import Iterator, Sequence
from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import BaseRoute, Route, WebSocketRoute
from starlette.websockets import WebSocketDisconnect

from core.api import auth
from core.config import settings
from core.main import app
from modules.figma_control.ws_server import WEBSOCKET_PATH as FIGMA_WEBSOCKET_PATH

client: TestClient = TestClient(app)
EXPECTED_UNAUTHENTICATED_API_PATHS: frozenset[str] = frozenset({"/api/spotify/callback"})
EXPECTED_NON_API_HTTP_PATHS: frozenset[str] = frozenset()
EXPECTED_ROUTER_PREFIXES: tuple[str, ...] = (
    "/api/english/",
    "/api/english/assistant/",
    "/api/english/ui-settings/",
    "/api/providers",
    "/api/power",
    "/api/diagnostics",
    "/api/backups",
    "/api/system/",
)
_PARAM_PATTERN: re.Pattern[str] = re.compile(r"\{[^}]+\}")


def _iter_routes(routes: Sequence[BaseRoute], accumulated: str = "") -> Iterator[tuple[str, BaseRoute]]:
    for route in routes:
        original_router: Any = getattr(route, "original_router", None)
        if original_router is not None:
            yield from _iter_routes(original_router.routes, accumulated + route.include_context.prefix)
        else:
            yield accumulated, route


def _http_routes() -> list[tuple[str, str]]:
    pairs: set[tuple[str, str]] = set()
    for prefix, route in _iter_routes(app.routes):
        if isinstance(route, Route) and route.methods:
            for method in route.methods:
                if method != "HEAD":
                    pairs.add((prefix + route.path, method))
    return sorted(pairs)


def _websocket_paths() -> list[str]:
    return sorted(
        prefix + route.path for prefix, route in _iter_routes(app.routes) if isinstance(route, WebSocketRoute)
    )


def _concrete(path: str) -> str:
    return _PARAM_PATTERN.sub("1", path)


ALL_HTTP_ROUTES: list[tuple[str, str]] = _http_routes()
API_ROUTES: list[tuple[str, str]] = [pair for pair in ALL_HTTP_ROUTES if pair[0].startswith("/api/")]
PROTECTED_ROUTES: list[tuple[str, str]] = [
    pair for pair in API_ROUTES if pair[0] not in EXPECTED_UNAUTHENTICATED_API_PATHS
]


def _route_id(pair: tuple[str, str]) -> str:
    return f"{pair[1]} {pair[0]}"


def _run_middleware(path: str, method: str, headers: dict[str, str], query: str = "") -> tuple[int, bool]:
    raw_headers: list[tuple[bytes, bytes]] = [
        (key.lower().encode("latin-1"), value.encode("latin-1")) for key, value in headers.items()
    ]
    scope: dict[str, Any] = {
        "type": "http",
        "method": method,
        "path": path,
        "raw_path": path.encode("utf-8"),
        "query_string": query.encode("latin-1"),
        "headers": raw_headers,
        "scheme": "http",
        "server": ("testserver", 80),
        "client": ("192.168.1.99", 50000),
        "root_path": "",
        "http_version": "1.1",
    }
    reached: list[bool] = []

    async def call_next(request: Request) -> Response:
        reached.append(True)
        return Response(status_code=299)

    async def invoke() -> Response:
        result: Response = await auth.require_api_token(Request(scope), call_next)
        return result

    response: Response = asyncio.run(invoke())
    return response.status_code, bool(reached)


def test_route_inventory_includes_all_included_routers() -> None:
    paths: list[str] = [path for path, _ in API_ROUTES]

    for prefix in EXPECTED_ROUTER_PREFIXES:
        assert any(path.startswith(prefix) for path in paths), prefix
    assert len(API_ROUTES) > 100


def test_every_http_route_outside_api_is_a_known_framework_route() -> None:
    non_api: set[str] = {path for path, _ in ALL_HTTP_ROUTES if not path.startswith("/api/")}

    assert non_api == EXPECTED_NON_API_HTTP_PATHS


def test_unauthenticated_exception_list_is_exactly_the_spotify_callback() -> None:
    assert frozenset(auth._UNAUTHENTICATED_PATHS) == EXPECTED_UNAUTHENTICATED_API_PATHS
    for path in EXPECTED_UNAUTHENTICATED_API_PATHS:
        assert (path, "GET") in API_ROUTES


@pytest.mark.parametrize("pair", PROTECTED_ROUTES, ids=_route_id)
def test_protected_route_without_token_is_401(pair: tuple[str, str]) -> None:
    path, method = pair

    response = client.request(method, _concrete(path))

    assert response.status_code == 401
    assert response.json() == {"detail": "Missing or invalid API token."}


@pytest.mark.parametrize("pair", PROTECTED_ROUTES, ids=_route_id)
def test_protected_route_with_wrong_token_is_401(pair: tuple[str, str]) -> None:
    path, method = pair

    header = client.request(method, _concrete(path), headers={"X-Assistant-Token": "wrong"})
    query = client.request(method, _concrete(path), params={"token": "wrong"})
    empty = client.request(method, _concrete(path), headers={"X-Assistant-Token": ""}, params={"token": ""})

    assert header.status_code == 401
    assert query.status_code == 401
    assert empty.status_code == 401


def _is_wordpress_upload(path: str) -> bool:
    return path == "/api/wordpress/upload" or path.startswith("/api/wordpress/upload/")


@pytest.mark.parametrize(
    "pair", [pair for pair in PROTECTED_ROUTES if not _is_wordpress_upload(pair[0])], ids=_route_id
)
def test_scoped_tokens_do_not_open_general_routes(pair: tuple[str, str]) -> None:
    path, method = pair

    wordpress = client.request(method, _concrete(path), headers={"X-Assistant-Token": settings.wordpress_token})
    bridge = client.request(method, _concrete(path), params={"token": settings.bridge_token})

    assert wordpress.status_code == 401
    assert bridge.status_code == 401


def test_scoped_tokens_differ_from_master_token() -> None:
    assert len({settings.api_token, settings.bridge_token, settings.wordpress_token}) == 3


@pytest.mark.parametrize("path", ["/api/wordpress/upload", "/api/wordpress/upload/job-1"])
def test_wordpress_token_is_accepted_only_for_upload_routes(path: str) -> None:
    assert auth._request_token_allowed(path, (settings.wordpress_token, None)) is True
    assert auth._request_token_allowed(path, (None, settings.bridge_token)) is False


@pytest.mark.parametrize("path", ["/api/wordpress/uploadx", "/api/wordpress/jobs", "/api/command"])
def test_wordpress_token_is_rejected_elsewhere(path: str) -> None:
    assert auth._request_token_allowed(path, (settings.wordpress_token, None)) is False


def test_api_docs_are_disabled_by_default() -> None:
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404


@pytest.mark.parametrize("pair", PROTECTED_ROUTES, ids=_route_id)
def test_protected_route_passes_auth_with_header_or_query_token(pair: tuple[str, str]) -> None:
    path, method = pair
    concrete: str = _concrete(path)

    without_token = _run_middleware(concrete, method, {})
    with_header = _run_middleware(concrete, method, {"X-Assistant-Token": settings.api_token})
    with_query = _run_middleware(concrete, method, {}, query=f"token={settings.api_token}")
    wrong_header_right_query = _run_middleware(
        concrete, method, {"X-Assistant-Token": "wrong"}, query=f"token={settings.api_token}"
    )

    assert without_token == (401, False)
    assert with_header == (299, True)
    assert with_query == (299, True)
    assert wrong_header_right_query == (299, True)


@pytest.mark.parametrize("pair", API_ROUTES, ids=_route_id)
def test_cors_preflight_never_requires_token(pair: tuple[str, str]) -> None:
    path, method = pair

    response = client.options(
        _concrete(path),
        headers={"Origin": "http://192.168.1.20:5173", "Access-Control-Request-Method": method},
    )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin")


@pytest.mark.parametrize("pair", PROTECTED_ROUTES, ids=_route_id)
def test_plain_options_bypasses_auth_but_never_reaches_a_handler(pair: tuple[str, str]) -> None:
    path, _ = pair

    response = client.options(_concrete(path))

    assert response.status_code == 405


@pytest.mark.parametrize("path", sorted(EXPECTED_UNAUTHENTICATED_API_PATHS))
def test_exempt_path_is_reachable_without_token(path: str) -> None:
    response = client.get(path)

    assert response.status_code != 401


@pytest.mark.parametrize("variant", ["/api/spotify/callback/", "/api/spotify/callback/extra", "/api/spotify/callbackx"])
def test_exemption_is_an_exact_path_match(variant: str) -> None:
    assert _run_middleware(variant, "GET", {}) == (401, False)


@pytest.mark.parametrize("path", ["/api/status", "/api/unknown/route", "/api/"])
def test_unknown_or_prefix_api_paths_are_still_gated(path: str) -> None:
    assert client.get(path).status_code == 401


def test_case_variant_api_path_does_not_reach_a_handler() -> None:
    response = client.get("/API/status")

    assert response.status_code == 404 or "text/html" in response.headers.get("content-type", "")
    assert "active_module_context" not in response.text


def test_websocket_routes_are_only_the_figma_bridge() -> None:
    assert _websocket_paths() == [FIGMA_WEBSOCKET_PATH]


@pytest.mark.parametrize("query", ["", "?token=wrong"])
def test_figma_websocket_rejects_missing_or_wrong_token(query: str) -> None:
    with pytest.raises(WebSocketDisconnect) as excinfo:
        with client.websocket_connect(f"{FIGMA_WEBSOCKET_PATH}{query}") as websocket:
            websocket.receive_text()

    assert excinfo.value.code == 4401
