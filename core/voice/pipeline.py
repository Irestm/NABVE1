from __future__ import annotations

import threading

import numpy as np

from core.dispatcher import CommandDispatcher
from core.i18n import language_scope
from core.logger import get_logger
from core.models import AssistantState
from core.request_context import request_scope
from core.state import state_manager
from core.voice import audio_io, special_phrases, wake_word
from core.voice.barge_in import BargeInMonitor
from core.voice.config import VoiceSettings, voice_settings
from core.voice.fact_extraction import extract_facts
from core.voice.flows import discussion, utterance
from core.voice.flows.stop_word import pause_if_stop_word, show_paused
from core.voice.flows.turn import DialogMemory, VoiceTurn
from core.voice.language import resolve_language, resolve_response_language
from core.voice.responses import tray_hide_ack, tray_show_ack
from core.voice.stt import SpeechToText
from core.voice.tts import TextToSpeech
from modules.conversation_log import record_assistant, record_user
from modules.discussion_mode.state import session as discussion_session
from modules.ui_control import service_layer as ui_control_service_layer
from modules.user_profile import service_layer as profile_service_layer
from modules.user_profile.onboarding import run_onboarding
from modules.user_profile.uow import ProfileUnitOfWork
from modules.voice_tuning import profile as voice_tuning

logger = get_logger(__name__)


class VoiceAssistantLoop:
    def __init__(
        self,
        dispatcher: CommandDispatcher,
        settings: VoiceSettings = voice_settings,
    ) -> None:
        self._dispatcher = dispatcher
        self._settings = settings
        self._stop_event = threading.Event()
        self._paused_event = threading.Event()
        self._manual_trigger_event = threading.Event()
        self._pending_discussion = False
        self._end_discussion = threading.Event()
        self._thread: threading.Thread | None = None
        self._barge_in = BargeInMonitor(settings)
        self._dialog = DialogMemory()

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def last_error(self) -> str | None:
        if self._thread is not None and not self._thread.is_alive() and not self._stop_event.is_set():
            return "VoiceLoopExited"
        return None

    def start(self) -> None:
        if self.is_running:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="voice-loop")
        self._thread.start()
        logger.info("Voice assistant loop started")

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None
        state_manager.set_state(AssistantState.IDLE)
        logger.info("Voice assistant loop stopped")

    def request_manual_wake(self) -> bool:
        """Emulates hearing the wake phrase, for a UI trigger that isn't a
        spoken phrase (see /api/voice/trigger — the Electron "Начать
        разговор" button, routed through this same loop/mic instead of
        opening a second microphone in the browser). Returns False without
        effect if the loop isn't running.

        Clears _paused_event itself (rather than leaving that to
        _wait_for_wake_or_pause) before setting _manual_trigger_event, so
        the single check that consumes the trigger there (see that
        method's docstring) can tell "genuinely start a turn" apart from
        request_pause()'s own use of the same event purely to interrupt a
        blocking listen — by the time it's consumed, _paused_event already
        reflects which one actually happened."""
        if not self.is_running:
            return False
        self._paused_event.clear()
        self._manual_trigger_event.set()
        return True

    def clear_dialog_context(self) -> None:
        """Drops the one-line short-term memory of the previous exchange
        (see DialogMemory). Paired with the transcript wipe behind the
        text-chat "Контекст" button so both halves of "context" go at once."""
        self._dialog.last_exchange = None

    def request_discussion_mode(self) -> bool:
        """Enters modules/discussion_mode on the next turn, for the "Режим
        дискуссии" command button (no spoken trigger phrase). Like
        request_manual_wake(), it clears any pause and pokes
        _manual_trigger_event to unblock whatever listen is in progress, so
        the mode starts promptly rather than only after the next wake/pause
        word. Returns False without effect if the loop isn't running."""
        if not self.is_running:
            return False
        self._pending_discussion = True
        self._paused_event.clear()
        self._manual_trigger_event.set()
        return True

    def request_end_discussion(self) -> bool:
        """Leaves modules/discussion_mode for the "Закончить дискуссию"
        button (equivalent to saying the exit phrase). The discussion
        sub-loop checks this before each utterance and passes it into
        record_until_silence as the barge-in event, so a press between
        utterances ends the mode at once and a press mid-utterance ends it
        as soon as that line finishes. Returns False if discussion mode
        isn't currently running."""
        if not self.is_running or not discussion_session.is_active():
            return False
        self._end_discussion.set()
        return True

    def request_pause(self) -> bool:
        """Emulates hearing the configured stop word — pauses this loop the
        same way _wait_for_wake_or_pause's own "pause" branch does, without
        tearing the thread down like stop() does. Used by /api/voice/pause
        (the Electron "Завершить разговор" button) so ending a
        button-driven conversation doesn't kill the always-on assistant.
        Returns False without effect if the loop isn't running.

        Also sets _manual_trigger_event, purely to interrupt whatever
        listen_for_phrases call is currently blocking (see
        _wait_for_wake_or_pause) — found live: without this, setting
        _paused_event alone had no real effect until that blocking call
        happened to return on its own (hearing wake/pause/tray/resume),
        which could be indefinitely far in the future. The status display
        updated immediately (misleadingly implying it had worked) while the
        loop itself kept right on listening for the wake word as if nothing
        had changed — the button read as "does nothing the first time" and
        the stop word then had to be said twice to actually resume anything
        (once to make the stale pause finally register, once more to
        genuinely resume)."""
        if not self.is_running:
            return False
        self._paused_event.set()
        show_paused()
        self._manual_trigger_event.set()
        return True

    def _speak_safely(self, tts: TextToSpeech, text: str, language: str) -> bool:
        """Speaks `text`. Returns True if the user's stop word cut it off
        partway through (see BargeInMonitor) — the caller should treat that
        exactly like any other barge-in interruption: propagate it up as
        `interrupted` until it reaches VoiceAssistantLoop._run, which pauses
        (AssistantState.PAUSED), not "go straight back to listening"."""
        if text and text.strip():
            record_assistant(text, "voice")
        try:
            samples, sample_rate = tts.synthesize(text, language)
        except RuntimeError as exc:
            logger.exception("TTS failed: %s", exc)
            return False
        if samples.size == 0:
            return False

        stop_event = threading.Event()
        interrupted = threading.Event()
        monitor_thread = threading.Thread(
            target=self._barge_in.run, args=(language, stop_event, interrupted), daemon=True
        )
        monitor_thread.start()
        try:
            audio_io.play_audio(samples, sample_rate, stop_event=stop_event)
        finally:
            stop_event.set()
            monitor_thread.join(timeout=1.0)
        return interrupted.is_set()

    def _record_command_audio(self, *, onset_timeout_seconds: float | None = None) -> tuple[np.ndarray, bool]:
        """Records the same way audio_io.record_until_silence always has,
        except a BargeInMonitor listens on a second mic stream at the same
        time for the user's own configured stop word (context="recording" —
        see core/voice/special_phrases.py) — saying it while still
        mid-utterance now cuts the recording short right away, instead of
        only being caught after VAD silence ends it naturally and
        _handle_command's own post-transcription text check runs. Mirrors
        _speak_safely's bracket exactly (fresh stop_event/interrupted pair,
        a dedicated monitor thread torn down in `finally`), just around a
        capture instead of playback.

        Best-effort: BargeInMonitor.run already degrades silently (logs at
        DEBUG, never sets `interrupted`) if the audio backend can't actually
        open a second concurrent input stream alongside the one
        record_until_silence itself holds — this never fails the turn, it
        just means no live interruption for that one recording, same as
        before this existed.

        Returns (audio, interrupted) — `audio` is whatever was captured
        before an interruption, if any (the caller should discard it, not
        transcribe/dispatch it, when `interrupted` is True — same contract
        as every other barge-in interruption in this file)."""
        stop_event = threading.Event()
        interrupted = threading.Event()
        monitor_thread = threading.Thread(
            target=self._barge_in.run,
            args=(self._settings.fallback_language, stop_event, interrupted),
            kwargs={"context": "recording"},
            daemon=True,
        )
        monitor_thread.start()
        try:
            audio = audio_io.record_until_silence(
                self._settings,
                self._stop_event,
                onset_timeout_seconds=onset_timeout_seconds,
                barge_in_stop_event=stop_event,
            )
        finally:
            stop_event.set()
            monitor_thread.join(timeout=1.0)
        return audio, interrupted.is_set()

    def _run_onboarding_if_needed(self) -> None:
        if profile_service_layer.is_onboarded(ProfileUnitOfWork()):
            return
        state_manager.set_state(AssistantState.ONBOARDING, "Знакомство")
        try:
            run_onboarding(self._settings, self._stop_event)
        except Exception:
            logger.exception("Onboarding failed")
        state_manager.set_state(AssistantState.IDLE)

    def _ack_language(self) -> str:
        return self._settings.response_language_override or self._settings.fallback_language

    def _wait_for_wake_or_pause(self, tts: TextToSpeech) -> bool:
        """Blocks until the wake word is heard (returns True, caller should
        proceed to _handle_command) or the whole loop should stop (returns
        False — self._stop_event fired).

        self._manual_trigger_event is passed into every listen_for_phrases
        call as extra_stop_event, so it cuts a blocking listen short the
        same way the wake phrase itself would — but it means two different
        things depending on who set it, disambiguated once, at the top of
        the outer loop below, rather than separately in each branch:
        request_manual_wake() clears _paused_event before setting the
        event (a genuine "start a turn now"), while request_pause() sets
        _paused_event first (the event here only interrupts whatever's
        currently blocking so the loop can re-evaluate _paused_event
        immediately instead of whenever that blocking call happens to
        return on its own). So: _paused_event still set when the trigger
        is consumed means "just re-sync to the real paused state", not set
        means "actually start a turn". A single Event with two possible
        intents behind it, rather than a second one, keeps
        wake_word.listen_for_phrases's signature to one extra_stop_event
        instead of needing to interrupt on either of two.

        The full set of phrases checked in each pass — the stop word (if
        configured), the wake phrase(s), and the tray hide/show phrases — is
        resolved fresh from the profile on every pass through this loop via
        core/voice/special_phrases.py's REGISTRY (each iteration is one ~2s
        listening window, so this is a cheap sqlite read at that cadence,
        not a hot loop) rather than captured once when the thread started —
        it used to be fetched once in _run() before this method even existed
        as a loop, which meant setting a stop word for the first time via
        the personality settings panel (see modules/user_profile/handlers.py's
        profile_set) had no effect at all until the whole assistant was
        restarted: this method had already captured "no stop word" and never
        looked again.

        If a stop word is configured, it's listened for in the same pass as
        the wake word (see core/voice/wake_word.py's listen_for_phrases).
        Hearing it toggles self._paused_event and keeps looping internally
        instead of returning — pausing doesn't stop the thread, it just
        makes this method ignore the wake word until the same phrase is
        heard again.

        The tray hide/show phrases (modules/tray_hide) are folded into this
        exact same listen_for_phrases pass too, unconditionally (unlike the
        stop word, which only joins the pass once configured) —
        modules/tray_hide always has at least its default phrases, and
        hearing either one must work regardless of whether a stop word
        happens to be set. As a result this method no longer has a "fast
        path" that skips the STT-based listener for a plain single-phrase
        wake detector (see core/voice/wake_word.py's WakeWordDetector /
        get_wake_word_detector, e.g. the Porcupine backend): the arbitrary
        user-chosen tray phrases can only be recognized via STT, so the
        wake word rides along in the same pass rather than needing a second,
        independent listening stream on the same microphone. This is the
        single background audio stream both the wake-word and tray-hide
        detection share; hearing "hide" or "show" never returns from this
        method (the UI is not a voice command turn), it just requests the
        window visibility change and keeps listening."""
        while not self._stop_event.is_set():
            if self._manual_trigger_event.is_set():
                self._manual_trigger_event.clear()
                if not self._paused_event.is_set():
                    logger.info("Manual trigger received; starting a turn")
                    return True

            if self._paused_event.is_set():
                show_paused()
                phrases = special_phrases.variants_for_context(self._settings, "paused")
                if "resume" not in phrases:
                    self._paused_event.clear()
                    continue
                heard = wake_word.listen_for_phrases(
                    self._settings,
                    phrases,
                    self._stop_event,
                    model_size=self._settings.whisper_model_size,
                    extra_stop_event=self._manual_trigger_event,
                )
                if heard == "resume":
                    self._paused_event.clear()
                    state_manager.set_state(AssistantState.IDLE)
                    logger.info("Stop word heard again; resuming")
                continue

            state_manager.set_state(AssistantState.BACKGROUND_LISTENING, "Жду активационную фразу")

            phrases = special_phrases.variants_for_context(self._settings, "idle")
            heard = wake_word.listen_for_phrases(
                self._settings,
                phrases,
                self._stop_event,
                model_size=self._settings.whisper_model_size,
                extra_stop_event=self._manual_trigger_event,
            )
            if heard == "wake":
                return True
            if heard == "pause":
                self._paused_event.set()
                show_paused()
                logger.info("Stop word heard; pausing")
            elif heard == "tray_hide":
                self._speak_safely(tts, tray_hide_ack(self._ack_language()), self._ack_language())
                ui_control_service_layer.hide_window(state_manager)
                logger.info("Tray-hide phrase heard; hiding window")
            elif heard == "tray_show":
                self._speak_safely(tts, tray_show_ack(self._ack_language()), self._ack_language())
                ui_control_service_layer.show_window(state_manager)
                logger.info("Tray-show phrase heard; showing window")

        return False

    def _run(self) -> None:
        command_stt = SpeechToText(self._settings, options=voice_tuning.recognition_options)
        tts = TextToSpeech(self._settings)

        self._run_onboarding_if_needed()

        while not self._stop_event.is_set():
            try:
                detected = self._wait_for_wake_or_pause(tts)
            except Exception:
                logger.exception("Wake-word detector failed")
                state_manager.set_state(AssistantState.ERROR, "Ошибка распознавания слова пробуждения")
                continue

            if not detected:
                break

            command_stt.prewarm()
            tts.prewarm()

            self._dialog.last_exchange = None

            while not self._stop_event.is_set() and not self._paused_event.is_set():
                try:
                    with request_scope("voice"):
                        interrupted = self._handle_command(command_stt, tts)
                except Exception:
                    logger.exception("Voice command handling failed")
                    state_manager.set_state(AssistantState.IDLE)
                    break

                if interrupted:
                    self._paused_event.set()
                    show_paused()
                    logger.info("Stop word heard while speaking; pausing")
                    break

        state_manager.set_state(AssistantState.IDLE)

    @staticmethod
    def _learn_facts(text: str, language: str) -> None:
        """Best-effort ongoing memory: rule-based extraction (see
        core/voice/fact_extraction.py) on every command utterance, stored as
        episodic facts that get evicted over time unless reinforced — never
        allowed to break the actual command handling if it fails."""
        try:
            for fact in extract_facts(text, language):
                profile_service_layer.record_episodic_fact(ProfileUnitOfWork(), fact.key, fact.value)
        except Exception:
            logger.exception("Fact extraction failed for utterance")

    def _build_turn(
        self, command_stt: SpeechToText, tts: TextToSpeech, response_language: str, spoken_language: str
    ) -> VoiceTurn:
        return VoiceTurn(
            dispatcher=self._dispatcher,
            settings=self._settings,
            stop_event=self._stop_event,
            paused_event=self._paused_event,
            end_discussion=self._end_discussion,
            barge_in=self._barge_in,
            dialog=self._dialog,
            speak_safely=self._speak_safely,
            command_stt=command_stt,
            tts=tts,
            response_language=response_language,
            spoken_language=spoken_language,
        )

    def _handle_command(self, command_stt: SpeechToText, tts: TextToSpeech) -> bool:
        """Returns True if the user barge-in-interrupted the spoken reply
        (or the recording of their own command, or the "thinking" in
        between — see _record_command_audio/run_cancellable) with the stop
        word — see VoiceAssistantLoop._run, which then pauses (same as
        _wait_for_wake_or_pause's own "pause" branch) instead of listening
        for a new command right away."""
        if self._pending_discussion:
            self._pending_discussion = False
            language = self._ack_language()
            with language_scope(language):
                interrupted = discussion.run(self._build_turn(command_stt, tts, language, language))
            state_manager.set_state(AssistantState.IDLE)
            return interrupted

        state_manager.set_state(AssistantState.LISTENING, "Слушаю команду")
        audio, interrupted = self._record_command_audio()
        if interrupted:
            return True
        if audio.size == 0:
            state_manager.set_state(AssistantState.IDLE)
            return False

        state_manager.set_state(AssistantState.PROCESSING, "Распознаю")
        result = command_stt.transcribe(audio)
        logger.info(
            "STT transcribed: %r (detected_language=%s, probability=%.2f)",
            result.text,
            result.detected_language,
            result.language_probability,
        )

        if pause_if_stop_word(result.text, self._paused_event, context="as the command itself"):
            return False

        record_user(result.text, "voice")

        decision = resolve_language(result.detected_language, result.language_probability, self._settings)
        response_language = resolve_response_language(decision.resolved, self._settings)

        self._learn_facts(result.text, decision.resolved)

        turn = self._build_turn(command_stt, tts, response_language, decision.resolved)
        with language_scope(response_language):
            return utterance.run(result.text, turn)
