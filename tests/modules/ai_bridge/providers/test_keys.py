from __future__ import annotations

from collections.abc import Iterator

import pytest

from core.secret_store import SecretStoreUnavailableError
from modules.ai_bridge.providers import keys


class _MemorySecrets:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}
        self.reads = 0
        self.available = True

    def get(self, name: str) -> str | None:
        self.reads += 1
        return self.values.get(name)

    def store(self, name: str, value: str) -> None:
        if not self.available:
            raise SecretStoreUnavailableError("нет хранилища")
        self.values[name] = value

    def delete(self, name: str) -> None:
        if not self.available:
            raise SecretStoreUnavailableError("нет хранилища")
        self.values.pop(name, None)


@pytest.fixture
def secrets(monkeypatch: pytest.MonkeyPatch) -> Iterator[_MemorySecrets]:
    memory = _MemorySecrets()
    monkeypatch.setattr(keys, "get_secret", memory.get)
    monkeypatch.setattr(keys, "store_secret", memory.store)
    monkeypatch.setattr(keys, "delete_secret", memory.delete)
    for spec in keys.KEY_SPECS.values():
        monkeypatch.delenv(spec.env_var, raising=False)
    keys.invalidate()
    yield memory
    keys.invalidate()


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    now = [1000.0]
    monkeypatch.setattr(keys.time, "monotonic", lambda: now[0])
    return now


def test_every_key_provider_has_distinct_secret_and_env_names() -> None:
    secret_names = [spec.secret_name for spec in keys.KEY_SPECS.values()]
    env_vars = [spec.env_var for spec in keys.KEY_SPECS.values()]

    assert len(set(secret_names)) == len(secret_names)
    assert len(set(env_vars)) == len(env_vars)
    assert keys.KEY_SPECS["anthropic_api"].secret_name == keys.CLAUDE_API_KEY_SECRET_NAME


@pytest.mark.parametrize("provider", sorted(keys.KEY_SPECS))
def test_missing_key_reads_as_none(secrets: _MemorySecrets, provider: str) -> None:
    assert keys.read_key(provider) is None


def test_unknown_provider_raises_key_error(secrets: _MemorySecrets) -> None:
    with pytest.raises(KeyError):
        keys.read_key("ollama")
    with pytest.raises(KeyError):
        keys.save_key("ollama", "x")
    with pytest.raises(KeyError):
        keys.remove_key("ollama")


def test_save_then_read_round_trip(secrets: _MemorySecrets) -> None:
    keys.save_key("openai_api", "sk-test-123")

    assert secrets.values == {keys.OPENAI_API_KEY_SECRET_NAME: "sk-test-123"}
    assert keys.read_key("openai_api") == "sk-test-123"
    assert keys.read_key("gemini_api") is None


def test_env_var_is_used_when_store_is_empty(secrets: _MemorySecrets, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "gsk-env")

    assert keys.read_key("groq_api") == "gsk-env"


def test_stored_secret_wins_over_env_var(secrets: _MemorySecrets, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "from-env")
    secrets.values[keys.DEEPSEEK_API_KEY_SECRET_NAME] = "from-store"

    assert keys.read_key("deepseek_api") == "from-store"


@pytest.mark.parametrize("env_value", ["", None])
def test_empty_stored_secret_and_empty_env_mean_no_key(
    secrets: _MemorySecrets, monkeypatch: pytest.MonkeyPatch, env_value: str | None
) -> None:
    secrets.values[keys.GEMINI_API_KEY_SECRET_NAME] = ""
    if env_value is not None:
        monkeypatch.setenv("GEMINI_API_KEY", env_value)

    assert keys.read_key("gemini_api") is None


def test_reads_are_cached_within_ttl(secrets: _MemorySecrets, clock: list[float]) -> None:
    secrets.values[keys.CLAUDE_API_KEY_SECRET_NAME] = "first"
    assert keys.read_key("anthropic_api") == "first"

    secrets.values[keys.CLAUDE_API_KEY_SECRET_NAME] = "second"
    clock[0] += keys._CACHE_TTL_SECONDS - 1

    assert keys.read_key("anthropic_api") == "first"
    assert secrets.reads == 1


def test_cache_expires_after_ttl(secrets: _MemorySecrets, clock: list[float]) -> None:
    secrets.values[keys.CLAUDE_API_KEY_SECRET_NAME] = "first"
    keys.read_key("anthropic_api")
    secrets.values[keys.CLAUDE_API_KEY_SECRET_NAME] = "second"
    clock[0] += keys._CACHE_TTL_SECONDS + 1

    assert keys.read_key("anthropic_api") == "second"


def test_missing_key_is_cached_too(secrets: _MemorySecrets, clock: list[float]) -> None:
    assert keys.read_key("openai_api") is None
    assert keys.read_key("openai_api") is None

    assert secrets.reads == 1


def test_save_invalidates_cached_value(secrets: _MemorySecrets, clock: list[float]) -> None:
    keys.save_key("anthropic_api", "old")
    assert keys.read_key("anthropic_api") == "old"

    keys.save_key("anthropic_api", "new")

    assert keys.read_key("anthropic_api") == "new"


def test_remove_deletes_and_invalidates(secrets: _MemorySecrets, clock: list[float]) -> None:
    keys.save_key("gemini_api", "AIza-test")
    assert keys.read_key("gemini_api") == "AIza-test"

    keys.remove_key("gemini_api")

    assert keys.GEMINI_API_KEY_SECRET_NAME not in secrets.values
    assert keys.read_key("gemini_api") is None


def test_remove_missing_key_is_a_noop(secrets: _MemorySecrets) -> None:
    keys.remove_key("groq_api")

    assert keys.read_key("groq_api") is None


def test_remove_falls_back_to_env_var(
    secrets: _MemorySecrets, clock: list[float], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "env-key")
    keys.save_key("openai_api", "stored-key")
    assert keys.read_key("openai_api") == "stored-key"

    keys.remove_key("openai_api")

    assert keys.read_key("openai_api") == "env-key"


def test_invalidate_single_provider_keeps_others_cached(secrets: _MemorySecrets, clock: list[float]) -> None:
    secrets.values[keys.OPENAI_API_KEY_SECRET_NAME] = "o1"
    secrets.values[keys.GROQ_API_KEY_SECRET_NAME] = "g1"
    keys.read_key("openai_api")
    keys.read_key("groq_api")
    secrets.values[keys.OPENAI_API_KEY_SECRET_NAME] = "o2"
    secrets.values[keys.GROQ_API_KEY_SECRET_NAME] = "g2"

    keys.invalidate("openai_api")

    assert keys.read_key("openai_api") == "o2"
    assert keys.read_key("groq_api") == "g1"


def test_unavailable_store_on_save_propagates_and_keeps_cache(
    secrets: _MemorySecrets, clock: list[float]
) -> None:
    keys.save_key("anthropic_api", "kept")
    assert keys.read_key("anthropic_api") == "kept"
    secrets.available = False

    with pytest.raises(SecretStoreUnavailableError):
        keys.save_key("anthropic_api", "lost")
    with pytest.raises(SecretStoreUnavailableError):
        keys.remove_key("anthropic_api")

    assert keys.read_key("anthropic_api") == "kept"
