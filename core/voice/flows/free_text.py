from __future__ import annotations

import asyncio
import re
import threading

from core.logger import get_logger
from core.models import AssistantState
from core.state import state_manager
from core.voice import ai_router, audio_io
from core.voice.barge_in import BargeInMonitor
from core.voice.flows.stop_word import pause_if_stop_word
from core.voice.flows.turn import FlowResult, VoiceTurn
from core.voice.intent import Command
from core.voice.tts import TextToSpeech
from modules.conversation_log import record_assistant

logger = get_logger(__name__)

_SENTENCE_END = re.compile(r"(?<=[.!?…])\s+")

_DEFAULT_PROGRESS_DETAIL = "Уточняю у ИИ"

_AI_ADAPTER_PROGRESS_DETAIL = {
    "ollama": "Пробую локальную модель",
    "groq_api": "Пробую быстрый облачный ИИ",
    "gemini_api": "Пробую Gemini",
    "anthropic_api": "Пробую Claude",
    "anthropic_subscription": "Пробую Claude",
    "openai_api": "Пробую ChatGPT",
    "deepseek_api": "Пробую DeepSeek",
    "browser_chain": "Открываю браузерный режим",
}


class SentenceStreamSpeaker:
    """Feeds a streamed local-model answer (see
    core/voice/ai_router.py:resolve_free_text's `on_stream_chunk`) to TTS one
    completed sentence at a time, so the user hears the first sentence while
    the model is still generating the rest — instead of waiting for the
    whole reply, synthesizing it, and only then starting playback.

    The barge-in monitor thread isn't started until the first sentence is
    actually about to be spoken (see `_speak`), so if that first sentence
    turns out to look degenerate (see ai_router.is_degenerate_answer) and
    `_handle_sentence` aborts before ever calling `_speak`, there's nothing
    to tear down — the caller (ai_router's adapter loop) just falls through
    to the next adapter as if this one had raised any other error, and
    nothing has been spoken yet. Degeneration appearing later in an already
    partly-spoken stream isn't caught — by then something has already been
    said, so there's no clean way to take it back."""

    def __init__(
        self, tts: TextToSpeech, language: str, barge_in: BargeInMonitor, voice_stop_event: threading.Event
    ) -> None:
        self._tts = tts
        self._language = language
        self._barge_in = barge_in
        self._voice_stop_event = voice_stop_event
        self._buffer = ""
        self._first_sentence = True
        self.aborted = False
        self._playback_stop = threading.Event()
        self._interrupted = threading.Event()
        self._monitor_thread: threading.Thread | None = None

    async def feed(self, chunk: str) -> None:
        self._buffer += chunk
        parts = _SENTENCE_END.split(self._buffer)
        if len(parts) <= 1:
            return
        *complete, self._buffer = parts
        for sentence in complete:
            await self._handle_sentence(sentence)

    async def finish(self) -> bool:
        if not self.aborted and self._buffer.strip():
            await self._speak(self._buffer)
        self._playback_stop.set()
        if self._monitor_thread is not None:
            self._monitor_thread.join(timeout=1.0)
        return self._interrupted.is_set()

    async def _handle_sentence(self, sentence: str) -> None:
        if self._first_sentence:
            self._first_sentence = False
            if ai_router.is_degenerate_answer(sentence):
                self.aborted = True
                raise RuntimeError(f"Degenerate local model output: {sentence!r}")
        await self._speak(sentence)

    async def _speak(self, sentence: str) -> None:
        sentence = sentence.strip()
        if not sentence or self._interrupted.is_set() or self._voice_stop_event.is_set():
            return
        if self._monitor_thread is None:
            self._monitor_thread = threading.Thread(
                target=self._barge_in.run,
                args=(self._language, self._playback_stop, self._interrupted),
                daemon=True,
            )
            self._monitor_thread.start()
        try:
            samples, sample_rate = await asyncio.to_thread(self._tts.synthesize, sentence, self._language)
        except RuntimeError as exc:
            logger.exception("TTS failed: %s", exc)
            return
        if not samples.size:
            return
        try:
            await asyncio.to_thread(audio_io.play_audio, samples, sample_rate, stop_event=self._playback_stop)
        except Exception:
            logger.exception("Audio playback failed mid-stream")


def _show_progress(adapter_name: str) -> None:
    detail = _AI_ADAPTER_PROGRESS_DETAIL.get(adapter_name, _DEFAULT_PROGRESS_DETAIL)
    state_manager.set_state(AssistantState.THINKING, detail)


async def _ask_ai(text: str, turn: VoiceTurn) -> tuple[Command | None, str | None, bool | None]:
    """(command, answer, interrupted) — interrupted is None when the answer
    was not streamed, so it hasn't been spoken yet."""
    speaker: SentenceStreamSpeaker | None = None

    async def on_chunk(chunk: str) -> None:
        nonlocal speaker
        if speaker is None:
            state_manager.set_state(AssistantState.SPEAKING)
            speaker = SentenceStreamSpeaker(turn.tts, turn.response_language, turn.barge_in, turn.stop_event)
        await speaker.feed(chunk)

    command, answer = await ai_router.resolve_free_text(
        text,
        turn.dispatcher.list_commands(),
        on_stream_chunk=on_chunk,
        on_progress=_show_progress,
        context_hint=turn.dialog.last_exchange,
    )
    if speaker is None or speaker.aborted:
        return command, answer, None
    return command, answer, await speaker.finish()


def ask(text: str, turn: VoiceTurn) -> FlowResult:
    """For text the built-in rules didn't recognise: asks
    core/voice/ai_router.py, which either names a command to dispatch or
    answers directly. A local model's answer is streamed into TTS sentence
    by sentence; a cloud answer is spoken once complete.

    An answer heard to the end opens a short follow-up window (see
    continue_dialog), so "какая погода" can be followed by "а завтра?"
    without repeating the wake word. Returns the command to dispatch, or
    None if the text was answered here or nothing usable came back."""
    state_manager.set_state(AssistantState.THINKING, _DEFAULT_PROGRESS_DETAIL)
    outcome = turn.run_or_none(_ask_ai(text, turn), "AI intent classification failed")
    if outcome is None:
        return None, turn.say_not_understood()

    command, answer, streamed_interrupted = outcome
    if command is not None:
        return command, False

    if answer is not None:
        turn.dialog.last_exchange = f"Пользователь спросил: «{text}». Ассистент ответил: «{answer}»."
        record_assistant(answer, "voice")

    if streamed_interrupted is None:
        if answer is None:
            return None, turn.say_not_understood()
        streamed_interrupted = turn.say(answer)
    if streamed_interrupted:
        return None, True
    return continue_dialog(turn)


def continue_dialog(turn: VoiceTurn) -> FlowResult:
    """Listens for a follow-up for `follow_up_window_seconds` after a
    free-text answer. Silence is the common case and returns (None, False).
    A follow-up goes straight to `ask`, not through the rule-based
    interpreter, and may resolve to a command or open another window."""
    window = turn.settings.follow_up_window_seconds
    if not window or window <= 0:
        return None, False

    state_manager.set_state(AssistantState.LISTENING, "Слушаю продолжение")
    audio = audio_io.record_until_silence(turn.settings, turn.stop_event, onset_timeout_seconds=window)
    if audio.size == 0:
        return None, False

    state_manager.set_state(AssistantState.PROCESSING, "Распознаю")
    text = turn.command_stt.transcribe(audio).text
    if not text.strip():
        return None, False
    if pause_if_stop_word(text, turn.paused_event, context="during a follow-up"):
        return None, False
    return ask(text, turn)
