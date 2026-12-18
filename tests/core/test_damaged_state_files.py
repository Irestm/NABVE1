from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from core.config import BASE_DIR

_STATE_FILES = (
    "api_token.txt",
    "bridge_token.txt",
    "wordpress_token.txt",
    "network_access.json",
    "voice_preference.json",
    "power_settings.json",
    "providers.yaml",
    "conversation_log.jsonl",
    "backups/pending_restore.json",
    "backups/last_restore.json",
    "plugins/damaged.py",
    "gesture_cursor_size.recovery",
    "assistant.db",
)


@pytest.mark.parametrize("content", [b"\xff\xfe\x00\x80junk\n\x00", b"", b"[1, 2"], ids=["binary", "empty", "cut"])
def test_backend_is_composed_with_damaged_state_files(tmp_path: Path, content: bytes) -> None:
    for name in _STATE_FILES:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    script = (
        "from core.config import settings\n"
        "import core.main\n"
        "from modules.conversation_log.store import ConversationLog\n"
        "from modules.gesture_control.cursor_zoom import cursor_zoom\n"
        "from modules.database_backups.service import last_restore\n"
        "assert last_restore() is None\n"
        "cursor_zoom.recover_if_stale()\n"
        "ConversationLog().clear()\n"
        "ConversationLog().append('user', 'привет', 'text')\n"
        "assert ConversationLog().recent()[-1].text == 'привет'\n"
        "print(settings.api_token.isascii() and len(settings.api_token) > 5)\n"
    )
    environment = {key: value for key, value in os.environ.items() if not key.endswith("_TOKEN")}
    finished = subprocess.run(
        [sys.executable, "-c", script],
        cwd=BASE_DIR,
        env={**environment, "ASSISTANT_DATA_DIR": str(tmp_path)},
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert finished.returncode == 0, finished.stderr[-3000:]
    assert finished.stdout.strip().endswith("True")
    assert not (tmp_path / "backups" / "pending_restore.json").exists()
