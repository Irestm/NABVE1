from __future__ import annotations

from dataclasses import dataclass

import numpy as np

import core.voice.tts as tts_module
from core.voice.sound_effects import BREATH_MARKER
from core.voice.tts import TextToSpeech


@dataclass(frozen=True)
class _NeutralStyle:
    prosody_rate: float = 1.0


def _make_tts(monkeypatch, *, breath_enabled: bool) -> TextToSpeech:
    monkeypatch.setattr(tts_module, "_breath_effect_enabled", lambda: breath_enabled)
    monkeypatch.setattr(tts_module, "get_current_style", lambda: _NeutralStyle())
    monkeypatch.setattr(tts_module, "resolve_voice_prosody_rate", lambda speaker: 1.0)
    monkeypatch.setattr(tts_module, "resolve_voice_pitch_shift", lambda speaker: 1.0)
    return TextToSpeech(settings=object())


def test_no_marker_means_no_breath_sound_even_when_enabled(monkeypatch) -> None:
    tts = _make_tts(monkeypatch, breath_enabled=True)
    monkeypatch.setattr(tts, "_synthesize_raw", lambda text, language, speaker: (np.ones(100, dtype=np.float32), 48000))

    samples, _ = tts.synthesize("Обычный ответ без паузы.", "ru")

    assert samples.size == 100


def test_marker_present_but_effect_disabled_is_left_as_plain_text(monkeypatch) -> None:
    tts = _make_tts(monkeypatch, breath_enabled=False)
    calls: list[str] = []
    monkeypatch.setattr(
        tts,
        "_synthesize_raw",
        lambda text, language, speaker: (calls.append(text), (np.ones(10, dtype=np.float32), 48000))[1],
    )

    tts.synthesize(f"Текст с маркером {BREATH_MARKER} внутри.", "ru")

    assert calls == [f"Текст с маркером {BREATH_MARKER} внутри."]


def test_marker_present_and_enabled_splices_breath_between_segments(monkeypatch) -> None:
    tts = _make_tts(monkeypatch, breath_enabled=True)
    calls: list[str] = []
    monkeypatch.setattr(
        tts,
        "_synthesize_raw",
        lambda text, language, speaker: (calls.append(text), (np.ones(10, dtype=np.float32), 48000))[1],
    )

    samples, sample_rate = tts.synthesize(f"Первая часть. {BREATH_MARKER} Вторая часть.", "ru")

    assert calls == ["Первая часть.", "Вторая часть."]
    assert samples.size > 20
    assert sample_rate == 48000


def test_marker_at_the_very_start_has_no_leading_empty_synthesis_call(monkeypatch) -> None:
    tts = _make_tts(monkeypatch, breath_enabled=True)
    calls: list[str] = []
    monkeypatch.setattr(
        tts,
        "_synthesize_raw",
        lambda text, language, speaker: (calls.append(text), (np.ones(10, dtype=np.float32), 48000))[1],
    )

    tts.synthesize(f"{BREATH_MARKER} Только одна часть.", "ru")

    assert calls == ["Только одна часть."]
