from __future__ import annotations

import hmac
import os
from typing import Optional, Protocol

TOKEN_HEADER: str = "X-Bridge-Token"
TOKEN_ENV_VAR: str = "NABVE_BRIDGE_TOKEN"
TOKEN_PLACEHOLDER: str = "REPLACE_WITH_YOUR_ASSISTANT_API_TOKEN"
EMBEDDED_TOKEN: str = "REPLACE_WITH_YOUR_ASSISTANT_API_TOKEN"
_LOOPBACK_NAMES: tuple[str, ...] = ("127.0.0.1", "localhost", "[::1]")
_WILDCARD_HOSTS: frozenset[str] = frozenset({"", "0.0.0.0", "::"})


class HeaderSource(Protocol):
    def get(self, name: str, default: Optional[str] = None) -> Optional[str]: ...


class BridgeRejection:
    def __init__(self, status_code: int, message: str) -> None:
        self.status_code: int = status_code
        self.message: str = message


def token_from_env() -> str:
    return os.environ.get(TOKEN_ENV_VAR, "").strip()


def resolve_token(embedded_token: str = EMBEDDED_TOKEN) -> str:
    env_token: str = token_from_env()
    if env_token:
        return env_token
    embedded: str = embedded_token.strip()
    if embedded == TOKEN_PLACEHOLDER:
        return ""
    return embedded


def allowed_hosts(bind_host: str, port: int) -> frozenset[str]:
    names: list[str] = list(_LOOPBACK_NAMES)
    if bind_host not in _WILDCARD_HOSTS:
        names.append(bind_host)
    return frozenset(f"{name}:{port}".lower() for name in names)


def check_host(headers: HeaderSource, *, bind_host: str, port: int) -> Optional[BridgeRejection]:
    host: str = (headers.get("Host") or "").strip().lower()
    if host not in allowed_hosts(bind_host, port):
        return BridgeRejection(403, "Forbidden host")
    return None


def check_token(headers: HeaderSource, *, expected_token: str) -> Optional[BridgeRejection]:
    presented: str = headers.get(TOKEN_HEADER) or ""
    if not expected_token or not hmac.compare_digest(presented.encode("utf-8"), expected_token.encode("utf-8")):
        return BridgeRejection(403, "Invalid or missing bridge token")
    return None


def check_json_content_type(headers: HeaderSource) -> Optional[BridgeRejection]:
    content_type: str = (headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
    if content_type != "application/json":
        return BridgeRejection(415, "Content-Type must be application/json")
    return None


def check_get_request(headers: HeaderSource, *, bind_host: str, port: int) -> Optional[BridgeRejection]:
    return check_host(headers, bind_host=bind_host, port=port)


def check_post_request(
    headers: HeaderSource, *, expected_token: str, bind_host: str, port: int
) -> Optional[BridgeRejection]:
    return (
        check_host(headers, bind_host=bind_host, port=port)
        or check_token(headers, expected_token=expected_token)
        or check_json_content_type(headers)
    )
