from __future__ import annotations

import os

from core.config import settings

BRIDGE_TOKEN_HEADER: str = "X-Bridge-Token"
BRIDGE_TOKEN_ENV_VAR: str = "NABVE_BRIDGE_TOKEN"


def bridge_auth_headers() -> dict[str, str]:
    return {BRIDGE_TOKEN_HEADER: settings.bridge_token}


def bridge_spawn_env() -> dict[str, str]:
    return {**os.environ, BRIDGE_TOKEN_ENV_VAR: settings.bridge_token}
