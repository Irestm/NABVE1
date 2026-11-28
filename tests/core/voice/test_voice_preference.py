from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.voice import voice_preference
from core.voice.config import voice_settings
from core.voice.silero_tts import VOICE_SPEAKER_IDS


@pytest.fixture
def preference_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "nested" / "voice_preference.json"
    monkeypatch.setattr(voice_preference, "_PREFERENCE_PATH", path)
    return path


def _other_speaker() -> str:
    return sorted(VOICE_SPEAKER_IDS - {voice_settings.silero_ru_speaker})[0]


def test_default_path_lives_in_the_isolated_data_dir() -> None:
    from core.config import DATA_DIR

    assert voice_preference._PREFERENCE_PATH == DATA_DIR / "voice_preference.json"
    assert "nabve-tests-" in str(DATA_DIR)


def test_missing_file_returns_default_speaker(preference_path: Path) -> None:
    assert voice_preference.get_selected_speaker() == voice_settings.silero_ru_speaker


def test_set_then_get_round_trips_and_creates_parent_dir(preference_path: Path) -> None:
    speaker = _other_speaker()

    voice_preference.set_selected_speaker(speaker)

    assert json.loads(preference_path.read_text(encoding="utf-8")) == {"speaker": speaker}
    assert voice_preference.get_selected_speaker() == speaker


def test_set_overwrites_previous_choice(preference_path: Path) -> None:
    voice_preference.set_selected_speaker(_other_speaker())
    voice_preference.set_selected_speaker(voice_settings.silero_ru_speaker)

    assert voice_preference.get_selected_speaker() == voice_settings.silero_ru_speaker


def test_set_rejects_unknown_speaker_without_writing(preference_path: Path) -> None:
    with pytest.raises(ValueError, match="Unknown voice speaker"):
        voice_preference.set_selected_speaker("darth_vader")

    assert not preference_path.exists()


@pytest.mark.parametrize("content", ["{not json", '{"voice": "eugene"}', '["eugene"]', "null", ""])
def test_malformed_file_falls_back_to_default(preference_path: Path, content: str) -> None:
    preference_path.parent.mkdir(parents=True)
    preference_path.write_text(content, encoding="utf-8")

    assert voice_preference.get_selected_speaker() == voice_settings.silero_ru_speaker


def test_unknown_persisted_speaker_is_ignored(preference_path: Path) -> None:
    preference_path.parent.mkdir(parents=True)
    preference_path.write_text(json.dumps({"speaker": "removed_voice"}), encoding="utf-8")

    assert voice_preference.get_selected_speaker() == voice_settings.silero_ru_speaker


@pytest.mark.xfail(
    reason="BUG: get_selected_speaker checks `speaker not in VOICE_SPEAKER_IDS` outside the try, so a "
    "non-hashable value such as a list raises TypeError on every TTS call instead of falling back",
    raises=TypeError,
    strict=True,
)
def test_unhashable_persisted_speaker_falls_back_to_default(preference_path: Path) -> None:
    preference_path.parent.mkdir(parents=True)
    preference_path.write_text(json.dumps({"speaker": ["eugene"]}), encoding="utf-8")

    assert voice_preference.get_selected_speaker() == voice_settings.silero_ru_speaker


def test_unreadable_path_falls_back_to_default(preference_path: Path) -> None:
    preference_path.mkdir(parents=True)

    assert voice_preference.get_selected_speaker() == voice_settings.silero_ru_speaker


@pytest.mark.xfail(
    reason="BUG: read_text raises UnicodeDecodeError (a ValueError, not OSError) for a non-UTF-8 file, "
    "which get_selected_speaker does not catch, so TTS fails on every call instead of falling back",
    raises=UnicodeDecodeError,
    strict=True,
)
def test_invalid_utf8_falls_back_to_default(preference_path: Path) -> None:
    preference_path.parent.mkdir(parents=True)
    preference_path.write_bytes(b"\xff\xfe\x00garbage")

    assert voice_preference.get_selected_speaker() == voice_settings.silero_ru_speaker
