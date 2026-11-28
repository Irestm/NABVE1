from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Iterator

import pytest
from fastapi.testclient import TestClient

from core.config import settings
from core.main import app
from core.secret_store import SecretStoreUnavailableError
from modules.ai_bridge.providers import config as config_module
from modules.ai_bridge.providers import http_api, keys
from modules.ai_bridge.providers.base import ProviderHealth
from modules.ai_bridge.providers.config import load_config
from modules.ai_bridge.providers.router import ProviderRouter

client = TestClient(app)
AUTH = {"X-Assistant-Token": settings.api_token}
_SECRET_KEY = "sk-ant-api03-VERYSECRET-0123456789"


class _Provider:
    experimental = False

    def __init__(self, name: str) -> None:
        self.name = name

    def is_ready(self) -> bool:
        return True

    async def complete(self, messages: Any, *, json_schema: Any = None, max_tokens: int) -> Any:
        raise NotImplementedError

    async def health(self) -> ProviderHealth:
        return ProviderHealth(self.name, "ok", "fine", 1)


class _Vault:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}
        self.available = True

    def get(self, name: str) -> str | None:
        return self.values.get(name)

    def store(self, name: str, value: str) -> None:
        if not self.available:
            raise SecretStoreUnavailableError("Системное хранилище секретов недоступно.")
        self.values[name] = value

    def delete(self, name: str) -> None:
        if not self.available:
            raise SecretStoreUnavailableError("Системное хранилище секретов недоступно.")
        self.values.pop(name, None)


@pytest.fixture(autouse=True)
def vault(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[_Vault]:
    user_path = tmp_path / "providers.yaml"
    monkeypatch.setattr(config_module, "USER_CONFIG_PATH", user_path)
    names = ("ollama", "anthropic_api", "gemini_api")
    providers = {name: _Provider(name) for name in names}
    router = ProviderRouter(
        config_loader=lambda: load_config(user_path),
        factories={name: (lambda model, provider=provider: provider) for name, provider in providers.items()},
    )
    monkeypatch.setattr(http_api, "get_router", lambda: router)
    memory = _Vault()
    monkeypatch.setattr(keys, "get_secret", memory.get)
    monkeypatch.setattr(keys, "store_secret", memory.store)
    monkeypatch.setattr(keys, "delete_secret", memory.delete)
    for spec in keys.KEY_SPECS.values():
        monkeypatch.delenv(spec.env_var, raising=False)
    keys.invalidate()
    yield memory
    keys.invalidate()


@pytest.fixture
def all_logs(caplog: pytest.LogCaptureFixture) -> Iterator[pytest.LogCaptureFixture]:
    attached: list[logging.Logger] = []
    for name in list(logging.Logger.manager.loggerDict):
        logger = logging.getLogger(name)
        logger.addHandler(caplog.handler)
        attached.append(logger)
    caplog.set_level(logging.DEBUG)
    yield caplog
    for logger in attached:
        logger.removeHandler(caplog.handler)


def _by_name(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["name"]: item for item in payload["providers"]}


def test_saved_key_is_reported_as_configured_but_never_returned(
    vault: _Vault, all_logs: pytest.LogCaptureFixture
) -> None:
    response = client.post("/api/providers/anthropic_api/key", json={"api_key": f"  {_SECRET_KEY}\n"}, headers=AUTH)

    assert response.status_code == 200
    assert vault.values == {keys.CLAUDE_API_KEY_SECRET_NAME: _SECRET_KEY}
    assert _SECRET_KEY not in response.text
    assert "VERYSECRET" not in response.text
    assert _by_name(response.json())["anthropic_api"]["key_configured"] is True
    assert _by_name(response.json())["gemini_api"]["key_configured"] is False
    assert _SECRET_KEY not in all_logs.text

    overview = client.get("/api/providers", headers=AUTH)

    assert _SECRET_KEY not in overview.text
    assert _by_name(overview.json())["anthropic_api"]["key_configured"] is True


def test_delete_key_removes_secret_and_flag(vault: _Vault) -> None:
    client.post("/api/providers/gemini_api/key", json={"api_key": "AIza-key"}, headers=AUTH)

    response = client.delete("/api/providers/gemini_api/key", headers=AUTH)

    assert response.status_code == 200
    assert vault.values == {}
    assert _by_name(response.json())["gemini_api"]["key_configured"] is False


def test_delete_missing_key_is_idempotent(vault: _Vault) -> None:
    response = client.delete("/api/providers/anthropic_api/key", headers=AUTH)

    assert response.status_code == 200
    assert _by_name(response.json())["anthropic_api"]["key_configured"] is False


def test_env_key_counts_as_configured_without_being_exposed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "AIza-from-env-secret")
    keys.invalidate()

    response = client.get("/api/providers", headers=AUTH)

    assert _by_name(response.json())["gemini_api"]["key_configured"] is True
    assert "AIza-from-env-secret" not in response.text


@pytest.mark.parametrize("body", [{}, {"api_key": ""}, {"api_key": None}, {"key": "x"}])
def test_invalid_key_payload_is_rejected(vault: _Vault, body: dict[str, Any]) -> None:
    response = client.post("/api/providers/anthropic_api/key", json=body, headers=AUTH)

    assert response.status_code == 422
    assert vault.values == {}


@pytest.mark.xfail(
    reason=(
        "BUG: ProviderKeyRequest validates min_length=1 before strip(); a whitespace-only api_key "
        "passes, an empty secret is stored (silently replacing a valid key) and 200 is returned"
    ),
    strict=True,
)
def test_whitespace_only_key_is_rejected(vault: _Vault) -> None:
    client.post("/api/providers/anthropic_api/key", json={"api_key": _SECRET_KEY}, headers=AUTH)

    response = client.post("/api/providers/anthropic_api/key", json={"api_key": "   "}, headers=AUTH)

    assert response.status_code == 422
    assert vault.values == {keys.CLAUDE_API_KEY_SECRET_NAME: _SECRET_KEY}


@pytest.mark.parametrize("method", ["post", "delete"])
def test_unavailable_store_returns_500_without_echoing_key(vault: _Vault, method: str) -> None:
    vault.available = False

    if method == "post":
        response = client.post("/api/providers/anthropic_api/key", json={"api_key": _SECRET_KEY}, headers=AUTH)
    else:
        response = client.delete("/api/providers/anthropic_api/key", headers=AUTH)

    assert response.status_code == 500
    assert "хранилище" in response.json()["detail"]
    assert _SECRET_KEY not in response.text


@pytest.mark.parametrize("name", ["ollama", "anthropic_subscription", "does_not_exist"])
def test_keyless_or_unknown_providers_have_no_key_endpoint(vault: _Vault, name: str) -> None:
    saved = client.post(f"/api/providers/{name}/key", json={"api_key": "x"}, headers=AUTH)
    removed = client.delete(f"/api/providers/{name}/key", headers=AUTH)

    assert saved.status_code == 404
    assert removed.status_code == 404
    assert vault.values == {}


@pytest.mark.parametrize(
    "headers",
    [{}, {"X-Assistant-Token": "wrong-token"}, {"X-Assistant-Token": ""}],
)
def test_key_endpoints_require_valid_token(vault: _Vault, headers: dict[str, str]) -> None:
    saved = client.post("/api/providers/anthropic_api/key", json={"api_key": _SECRET_KEY}, headers=headers)
    removed = client.delete("/api/providers/anthropic_api/key", headers=headers)

    assert saved.status_code in (401, 403)
    assert removed.status_code in (401, 403)
    assert vault.values == {}
