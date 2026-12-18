from __future__ import annotations

import asyncio
import base64
import io
import sys
import wave
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest

import core.voice.web_pipeline as web_pipeline
from core.dispatcher import CommandDispatcher
from core.voice.intent import Command
from core.voice.responses import not_understood
from core.voice.transcription import TranscriptionResult


class _FakeStt:
    def __init__(self, text: str = "", language: str | None = "ru", probability: float = 0.99) -> None:
        self.text = text
        self.language = language
        self.probability = probability
        self.calls: list[tuple[Any, str | None]] = []
        self.error: Exception | None = None

    def transcribe(self, audio: Any, language: str | None = None) -> TranscriptionResult:
        self.calls.append((audio, language))
        if self.error is not None:
            raise self.error
        return TranscriptionResult(
            text=self.text, detected_language=self.language, language_probability=self.probability
        )


@pytest.fixture
def stt(monkeypatch: pytest.MonkeyPatch) -> _FakeStt:
    monkeypatch.setattr(web_pipeline.custom_commands_registry, "match", lambda text: None)
    fake = _FakeStt()
    monkeypatch.setattr(web_pipeline, "_stt", fake)
    monkeypatch.setattr(web_pipeline, "_dictation_stt", fake)
    monkeypatch.setattr(web_pipeline, "decode_uploaded_audio", lambda data, suffix: np.ones(4, dtype=np.float32))
    return fake


@pytest.fixture
def spoken(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    calls: list[tuple[str, str]] = []

    def fake_synthesize(text: str, language: str, speaker: str | None = None) -> str:
        calls.append((text, language))
        return "QUFB"

    monkeypatch.setattr(web_pipeline, "synthesize_speech", fake_synthesize)
    return calls


@pytest.fixture
def mute_dispatcher(monkeypatch: pytest.MonkeyPatch) -> tuple[CommandDispatcher, list[dict[str, Any]]]:
    executed: list[dict[str, Any]] = []

    async def mute(params: dict[str, Any]) -> dict[str, Any]:
        executed.append(params)
        return {"message": "Звук выключен."}

    dispatcher = CommandDispatcher()
    dispatcher.register("mute", mute, dangerous=False, description="")
    monkeypatch.setattr(
        web_pipeline, "interpret", lambda text, language: Command(name="mute", params={}) if "звук" in text else None
    )
    monkeypatch.setattr(web_pipeline, "match_plugin_command", lambda text: None)
    monkeypatch.setattr(web_pipeline.custom_commands_registry, "match", lambda text: None)
    monkeypatch.setattr(web_pipeline.command_classifier, "match_system_command", lambda text: None)

    async def no_free_text(*args: Any, **kwargs: Any) -> tuple[None, None]:
        return None, None

    monkeypatch.setattr(web_pipeline.ai_router, "resolve_free_text", no_free_text)
    return dispatcher, executed


def _install_fake_decoder(monkeypatch: pytest.MonkeyPatch, decode: Any, with_audio_submodule: bool = True) -> None:
    package = ModuleType("faster_whisper")
    package.decode_audio = decode  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "faster_whisper", package)
    if with_audio_submodule:
        audio_module = ModuleType("faster_whisper.audio")
        audio_module.decode_audio = decode  # type: ignore[attr-defined]
        monkeypatch.setitem(sys.modules, "faster_whisper.audio", audio_module)
    else:
        monkeypatch.setitem(sys.modules, "faster_whisper.audio", None)
    monkeypatch.setattr(web_pipeline, "import_faster_whisper", lambda block_torch_import: package)


def test_decode_rejects_empty_upload_before_touching_whisper(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(web_pipeline, "import_faster_whisper", lambda block_torch_import: pytest.fail("no import"))

    with pytest.raises(web_pipeline.InvalidAudioError, match="empty"):
        web_pipeline.decode_uploaded_audio(b"", ".webm")


def test_decode_writes_temp_file_with_suffix_and_sample_rate(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[tuple[str, bytes, int]] = []

    def decode(path: str, sampling_rate: int) -> np.ndarray:
        seen.append((Path(path).suffix, Path(path).read_bytes(), sampling_rate))
        return np.zeros(3, dtype=np.float32)

    _install_fake_decoder(monkeypatch, decode)

    result = web_pipeline.decode_uploaded_audio(b"opus-bytes", ".ogg")

    assert result.shape == (3,)
    assert seen == [(".ogg", b"opus-bytes", web_pipeline.voice_settings.sample_rate)]


def test_decode_defaults_suffix_to_webm(monkeypatch: pytest.MonkeyPatch) -> None:
    suffixes: list[str] = []

    def decode(path: str, sampling_rate: int) -> np.ndarray:
        suffixes.append(Path(path).suffix)
        return np.zeros(1, dtype=np.float32)

    _install_fake_decoder(monkeypatch, decode)

    web_pipeline.decode_uploaded_audio(b"data", "")

    assert suffixes == [".webm"]


def test_decode_falls_back_to_top_level_decode_audio(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_fake_decoder(monkeypatch, lambda path, sampling_rate: np.ones(2, dtype=np.float32), False)

    assert web_pipeline.decode_uploaded_audio(b"data", ".wav").shape == (2,)


def test_decode_failure_becomes_invalid_audio_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def decode(path: str, sampling_rate: int) -> np.ndarray:
        raise ValueError("Invalid data found when processing input")

    _install_fake_decoder(monkeypatch, decode)

    with pytest.raises(web_pipeline.InvalidAudioError, match="Could not decode uploaded audio"):
        web_pipeline.decode_uploaded_audio(b"garbage", ".webm")


def test_synthesize_speech_returns_none_for_empty_text(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(web_pipeline._tts, "synthesize", lambda *a, **k: pytest.fail("no synthesis"))

    assert web_pipeline.synthesize_speech("", "ru") is None


def test_synthesize_speech_returns_none_when_tts_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(text: str, language: str, speaker: str | None = None) -> tuple[np.ndarray, int]:
        raise RuntimeError("no voice")

    monkeypatch.setattr(web_pipeline._tts, "synthesize", broken)

    assert web_pipeline.synthesize_speech("Привет", "ru") is None


def test_synthesize_speech_returns_none_for_empty_samples(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        web_pipeline._tts, "synthesize", lambda text, language, speaker=None: (np.zeros(0, dtype=np.float32), 24000)
    )

    assert web_pipeline.synthesize_speech("Привет", "ru") is None


def test_synthesize_speech_encodes_clipped_mono_pcm16_wav(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, str, str | None]] = []

    def synthesize(text: str, language: str, speaker: str | None = None) -> tuple[np.ndarray, int]:
        calls.append((text, language, speaker))
        return np.array([0.0, 0.5, 2.0, -3.0], dtype=np.float32), 24000

    monkeypatch.setattr(web_pipeline._tts, "synthesize", synthesize)

    encoded = web_pipeline.synthesize_speech("Привет", "ru", speaker="baya")

    assert encoded is not None
    with wave.open(io.BytesIO(base64.b64decode(encoded)), "rb") as wav_file:
        assert wav_file.getnchannels() == 1
        assert wav_file.getsampwidth() == 2
        assert wav_file.getframerate() == 24000
        frames = np.frombuffer(wav_file.readframes(4), dtype=np.int16)
    assert frames.tolist() == [0, 16383, 32767, -32767]
    assert calls == [("Привет", "ru", "baya")]


def test_transcribe_uploaded_audio_strips_text_and_passes_language(stt: _FakeStt) -> None:
    stt.text = "  привет мир  "

    text = asyncio.run(web_pipeline.transcribe_uploaded_audio(b"x", "clip.webm", "uk"))

    assert text == "привет мир"
    assert stt.calls[0][1] == "uk"


def test_transcribe_uploaded_audio_propagates_invalid_audio(monkeypatch: pytest.MonkeyPatch) -> None:
    def bad(data: bytes, suffix: str) -> np.ndarray:
        raise web_pipeline.InvalidAudioError("empty")

    monkeypatch.setattr(web_pipeline, "decode_uploaded_audio", bad)

    with pytest.raises(web_pipeline.InvalidAudioError):
        asyncio.run(web_pipeline.transcribe_uploaded_audio(b"", "clip.webm"))


def test_list_voices_returns_options_and_selected_speaker(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(web_pipeline.voice_preference, "get_selected_speaker", lambda: "baya")

    voices, selected = web_pipeline.list_voices()

    assert selected == "baya"
    assert len(voices) == len(web_pipeline.VOICE_OPTIONS)
    assert all(set(voice) == {"speaker", "label", "gender"} for voice in voices)


def test_select_voice_delegates_to_preference(monkeypatch: pytest.MonkeyPatch) -> None:
    chosen: list[str] = []
    monkeypatch.setattr(web_pipeline.voice_preference, "set_selected_speaker", chosen.append)

    web_pipeline.select_voice("xenia")

    assert chosen == ["xenia"]


def test_voice_query_with_empty_transcription_speaks_not_understood(
    stt: _FakeStt, spoken: list[tuple[str, str]], mute_dispatcher: tuple[CommandDispatcher, list[dict[str, Any]]]
) -> None:
    dispatcher, executed = mute_dispatcher
    stt.text = "   "

    result = asyncio.run(web_pipeline.process_voice_query(dispatcher, b"x", "a.webm"))

    assert result.transcribed_text == ""
    assert result.reply_text == not_understood(result.language)
    assert result.audio_wav_base64 == "QUFB"
    assert result.status is None and result.token is None
    assert executed == []
    assert spoken == [(result.reply_text, result.language)]


def test_voice_query_dispatches_and_speaks_handler_message(
    stt: _FakeStt, spoken: list[tuple[str, str]], mute_dispatcher: tuple[CommandDispatcher, list[dict[str, Any]]]
) -> None:
    dispatcher, executed = mute_dispatcher
    stt.text = "выключи звук"

    result = asyncio.run(web_pipeline.process_voice_query(dispatcher, b"x", "a.webm", "ru"))

    assert result.transcribed_text == "выключи звук"
    assert result.reply_text == "Звук выключен."
    assert result.status == "executed"
    assert result.language == "ru"
    assert executed == [{}]
    assert stt.calls[0][1] == "ru"
    assert spoken == [("Звук выключен.", "ru")]


def test_voice_query_unresolved_text_replies_not_understood(
    stt: _FakeStt, spoken: list[tuple[str, str]], mute_dispatcher: tuple[CommandDispatcher, list[dict[str, Any]]]
) -> None:
    dispatcher, executed = mute_dispatcher
    stt.text = "абракадабра"

    result = asyncio.run(web_pipeline.process_voice_query(dispatcher, b"x", "a.webm"))

    assert result.reply_text == not_understood(result.language)
    assert result.status is None
    assert executed == []


def test_voice_query_stt_error_propagates_without_dispatch(
    stt: _FakeStt, spoken: list[tuple[str, str]], mute_dispatcher: tuple[CommandDispatcher, list[dict[str, Any]]]
) -> None:
    dispatcher, executed = mute_dispatcher
    stt.error = RuntimeError("CUDA failure")

    with pytest.raises(RuntimeError, match="CUDA failure"):
        asyncio.run(web_pipeline.process_voice_query(dispatcher, b"x", "a.webm"))

    assert executed == []
    assert spoken == []


def test_voice_query_invalid_audio_propagates_before_stt(
    monkeypatch: pytest.MonkeyPatch, stt: _FakeStt, mute_dispatcher: tuple[CommandDispatcher, list[dict[str, Any]]]
) -> None:
    dispatcher, _executed = mute_dispatcher

    def bad(data: bytes, suffix: str) -> np.ndarray:
        raise web_pipeline.InvalidAudioError("Could not decode")

    monkeypatch.setattr(web_pipeline, "decode_uploaded_audio", bad)

    with pytest.raises(web_pipeline.InvalidAudioError):
        asyncio.run(web_pipeline.process_voice_query(dispatcher, b"x", "a.webm"))
    assert stt.calls == []


def test_voice_query_dangerous_command_returns_token_without_running(
    monkeypatch: pytest.MonkeyPatch, stt: _FakeStt, spoken: list[tuple[str, str]]
) -> None:
    executed: list[str] = []

    async def shutdown(params: dict[str, Any]) -> dict[str, Any]:
        executed.append("shutdown")
        return {}

    dispatcher = CommandDispatcher()
    dispatcher.register("shutdown", shutdown, dangerous=True, description="")
    monkeypatch.setattr(web_pipeline, "interpret", lambda text, language: Command(name="shutdown", params={}))
    stt.text = "выключи компьютер"

    result = asyncio.run(web_pipeline.process_voice_query(dispatcher, b"x", "a.webm", "ru"))

    assert result.status == "confirmation_required"
    assert result.token
    assert result.reply_text == "Выключить компьютер? Скажите «да» или «нет»."
    assert executed == []


def test_voice_confirmation_with_unknown_token_fails(stt: _FakeStt, spoken: list[tuple[str, str]]) -> None:
    stt.text = "да"

    result = asyncio.run(web_pipeline.process_voice_confirmation(CommandDispatcher(), b"x", "a.webm", "missing", "ru"))

    assert result.status == "failed"
    assert result.transcribed_text == "да"
    assert spoken == [(result.reply_text, "ru")]


def test_voice_confirmation_stt_error_keeps_pending_token(monkeypatch: pytest.MonkeyPatch, stt: _FakeStt) -> None:
    executed: list[str] = []

    async def shutdown(params: dict[str, Any]) -> dict[str, Any]:
        executed.append("shutdown")
        return {}

    dispatcher = CommandDispatcher()
    dispatcher.register("shutdown", shutdown, dangerous=True, description="")

    async def run() -> str:
        response = await dispatcher.dispatch("shutdown", {})
        assert response.token is not None
        stt.error = RuntimeError("decoder died")
        with pytest.raises(RuntimeError):
            await web_pipeline.process_voice_confirmation(dispatcher, b"x", "a.webm", response.token)
        stt.error = None
        stt.text = "да"
        confirmed = await web_pipeline.process_voice_confirmation(dispatcher, b"x", "a.webm", response.token)
        return confirmed.status or ""

    monkeypatch.setattr(web_pipeline, "synthesize_speech", lambda text, language, speaker=None: None)

    assert asyncio.run(run()) == "executed"
    assert executed == ["shutdown"]


def test_text_query_blank_text_replies_not_understood_without_recording(
    monkeypatch: pytest.MonkeyPatch, mute_dispatcher: tuple[CommandDispatcher, list[dict[str, Any]]]
) -> None:
    dispatcher, executed = mute_dispatcher
    recorded: list[str] = []
    monkeypatch.setattr(web_pipeline, "record_user", lambda text, source: recorded.append(text))

    result = asyncio.run(web_pipeline.process_text_query(dispatcher, "   ", "en"))

    assert result.reply_text == not_understood("en")
    assert result.audio_wav_base64 is None
    assert executed == []
    assert recorded == []


def test_text_query_unsupported_language_falls_back(
    monkeypatch: pytest.MonkeyPatch, mute_dispatcher: tuple[CommandDispatcher, list[dict[str, Any]]]
) -> None:
    dispatcher, _executed = mute_dispatcher
    languages: list[str] = []
    monkeypatch.setattr(
        web_pipeline,
        "interpret",
        lambda text, language: languages.append(language) or Command(name="mute", params={}),
    )

    result = asyncio.run(web_pipeline.process_text_query(dispatcher, " выключи звук ", "de"))

    assert result.transcribed_text == "выключи звук"
    assert result.status == "executed"
    assert set(languages) == {web_pipeline.voice_settings.fallback_language}


def test_text_query_records_user_and_assistant_turns(
    monkeypatch: pytest.MonkeyPatch, mute_dispatcher: tuple[CommandDispatcher, list[dict[str, Any]]]
) -> None:
    dispatcher, _executed = mute_dispatcher
    turns: list[tuple[str, str, str]] = []
    monkeypatch.setattr(web_pipeline, "record_user", lambda text, source: turns.append(("user", text, source)))
    monkeypatch.setattr(
        web_pipeline, "record_assistant", lambda text, source: turns.append(("assistant", text, source))
    )

    asyncio.run(web_pipeline.process_text_query(dispatcher, "выключи звук", "ru"))

    assert turns == [("user", "выключи звук", "text"), ("assistant", "Звук выключен.", "text")]
