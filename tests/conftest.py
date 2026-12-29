from __future__ import annotations

import atexit
import os
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.app_state import AppStateSetter

_TEST_ROOT: Path = Path(tempfile.mkdtemp(prefix="nabve-tests-"))
atexit.register(shutil.rmtree, _TEST_ROOT, True)
os.environ["ASSISTANT_DATA_DIR"] = str(_TEST_ROOT / "data")
os.environ["ASSISTANT_LOGS_DIR"] = str(_TEST_ROOT / "logs")
os.environ.setdefault("ASSISTANT_GPU_WORKER_DISABLED", "1")


class _InMemoryKeyring:
    priority: float = 1.0

    def __init__(self) -> None:
        self._store: dict[tuple[str, str], str] = {}

    def get_password(self, service: str, username: str) -> str | None:
        return self._store.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        self._store[(service, username)] = password

    def delete_password(self, service: str, username: str) -> None:
        from keyring.errors import PasswordDeleteError

        if self._store.pop((service, username), None) is None:
            raise PasswordDeleteError(username)


def _refuse_real_secret_service(*args: object, **kwargs: object) -> None:
    raise RuntimeError("tests must not touch the real Secret Service")


@pytest.fixture(autouse=True)
def _isolate_system_secret_stores(monkeypatch: pytest.MonkeyPatch) -> None:
    import keyring
    import keyring.core

    monkeypatch.setattr(keyring.core, "_keyring_backend", _InMemoryKeyring())
    try:
        import secretstorage
    except ImportError:
        return
    monkeypatch.setattr(secretstorage, "dbus_init", _refuse_real_secret_service)


@pytest.fixture
def app_state() -> Iterator[AppStateSetter]:
    from core.main import app

    originals: dict[str, object] = {}

    def swap(name: str, value: object) -> None:
        if name not in originals:
            originals[name] = getattr(app.state, name)
        setattr(app.state, name, value)

    yield swap
    for name, value in originals.items():
        setattr(app.state, name, value)


@pytest.fixture
def tmp_db_path(tmp_path: Path) -> Iterator[Path]:
    path: Path = tmp_path / "test.db"
    yield path
    path.unlink(missing_ok=True)


@pytest.fixture(autouse=True)
def _isolate_conversation_log(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    from modules.conversation_log import conversation_log

    log_path = tmp_path_factory.mktemp("conversation_log") / "conversation_log.jsonl"
    monkeypatch.setattr(conversation_log, "_path", log_path)


@pytest.fixture(autouse=True)
def _isolate_providers_config(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    from modules.ai_bridge.providers import config as providers_config

    monkeypatch.setattr(providers_config, "USER_CONFIG_PATH", tmp_path_factory.mktemp("providers") / "providers.yaml")


@pytest.fixture(autouse=True)
def _isolate_flashcards_storage(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    from modules.flashcards import uow

    monkeypatch.setattr(uow, "FLASHCARDS_DB_PATH", tmp_path_factory.mktemp("flashcards") / "flashcards.db")


@pytest.fixture(autouse=True)
def _isolate_teleprompter_storage(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    from modules.teleprompter import uow

    monkeypatch.setattr(uow, "TELEPROMPTER_DB_PATH", tmp_path_factory.mktemp("teleprompter") / "teleprompter.db")


@pytest.fixture(autouse=True)
def _isolate_quick_panel_storage(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    from modules.quick_panel import uow

    monkeypatch.setattr(uow, "QUICK_PANEL_DB_PATH", tmp_path_factory.mktemp("quick_panel") / "quick_panel.db")
