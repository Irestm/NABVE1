from __future__ import annotations

import asyncio
import base64
import io
import tempfile
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from core.dispatcher import CommandDispatcher
from core.i18n import language_scope, t
from core.logger import get_logger
from core.models import CommandResponse, CommandStatus
from core.voice import ai_router, voice_preference
from core.voice import messages as msg
from core.voice.command_chain import one_command
from core.voice.config import voice_settings
from core.voice.intent import Command, interpret, is_affirmative
from core.voice.language import resolve_language, resolve_response_language
from core.voice.plugin_match import match_plugin_command
from core.voice.responses import localize_response, not_understood
from core.voice.silero_tts import VOICE_OPTIONS
from core.voice.stt import SpeechToText
from core.voice.text_language import detect_text_language
from core.voice.tts import TextToSpeech
from core.voice.whisper_engine import import_faster_whisper
from modules import multi_command_parser
from modules.app_catalog import resolver as app_resolver
from modules.calendar import extraction as calendar_extraction
from modules.conversation_log import record_assistant, record_user
from modules.custom_commands import dispatcher as custom_commands_registry
from modules.custom_commands.domain import ActionType
from modules.delayed_execution import command_parser as delayed_command_parser
from modules.delayed_execution import messages as delayed_msg
from modules.delayed_execution import resolver as delayed_resolver
from modules.delayed_execution import service_layer as delayed_service_layer
from modules.delayed_execution.heard_reminder import extract_heard_reminder
from modules.delayed_execution.uow import DelayedExecutionUnitOfWork
from modules.hardware_adaptive import command_classifier
from modules.media import query_correction as media_query_correction
from modules.media import youtube as media_youtube
from modules.task_orchestrator import announce as task_orchestrator_announce
from modules.task_orchestrator import service_layer as task_orchestrator_service_layer
from modules.task_orchestrator.confirmation import request_plan
from modules.task_orchestrator.step_names import lacks_value, step_name
from modules.ui_automation import announce as ui_announce
from modules.ui_automation import service_layer as ui_service_layer
from modules.voice_tuning import profile as voice_tuning

logger = get_logger(__name__)

_stt = SpeechToText(voice_settings, options=voice_tuning.recognition_options)
_dictation_stt = SpeechToText(voice_settings)
_tts = TextToSpeech(voice_settings)


class InvalidAudioError(ValueError):
    """Uploaded audio is empty or not a decodable audio file — a client
    mistake (HTTP 400), not a server fault."""


@dataclass(frozen=True)
class VoiceQueryResult:
    transcribed_text: str
    reply_text: str
    language: str
    audio_wav_base64: str | None
    status: CommandStatus | None
    token: str | None


def decode_uploaded_audio(data: bytes, suffix: str) -> Any:
    """Decodes an arbitrary browser-recorded audio blob (webm/opus, ogg, wav,
    ...) the same way modules.crm_transcribe.transcriber does: via
    faster-whisper's ffmpeg-backed decode_audio helper, through a temp file
    since it only accepts a path."""
    if not data:
        raise InvalidAudioError("Uploaded audio file is empty.")

    import_faster_whisper(block_torch_import=True)
    try:
        from faster_whisper.audio import decode_audio
    except ImportError:
        from faster_whisper import decode_audio

    with tempfile.NamedTemporaryFile(suffix=suffix or ".webm") as tmp:
        tmp.write(data)
        tmp.flush()
        try:
            return decode_audio(tmp.name, sampling_rate=voice_settings.sample_rate)
        except Exception as exc:
            raise InvalidAudioError(f"Could not decode uploaded audio: {exc}") from exc


def synthesize_speech(text: str, language: str, speaker: str | None = None) -> str | None:
    """Synthesizes `text` and returns it as a base64-encoded 16-bit PCM WAV
    string the browser can play directly (`Audio` / `<audio>` with a
    `data:audio/wav;base64,` URI) — or None if synthesis isn't possible (e.g.
    no Piper voice available), so the caller can degrade to text-only.

    `speaker`, if given, previews that Silero voice for this call only
    without changing the persisted default (see core.voice.voice_preference)."""
    if not text:
        return None
    try:
        samples, sample_rate = _tts.synthesize(text, language, speaker=speaker)
    except RuntimeError as exc:
        logger.exception("TTS synthesis failed: %s", exc)
        return None
    if samples.size == 0:
        return None

    pcm16 = (np.clip(samples, -1.0, 1.0) * 32767).astype(np.int16)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm16.tobytes())
    return base64.b64encode(buffer.getvalue()).decode("ascii")


async def transcribe_uploaded_audio(audio_bytes: bytes, filename: str, language: str | None = None) -> str:
    """Decode+transcribe half of process_voice_query, pulled out standalone
    for callers that don't need the full interpret/dispatch pipeline —
    e.g. core/api/voice.py's /api/voice/transcribe, used by one-shot mic-to-field
    voice input on the frontend (frontend/src/hooks/useOneShotVoiceInput.ts)
    that should only fill a text field, not be resolved as a command."""
    suffix = Path(filename).suffix
    audio = await asyncio.to_thread(decode_uploaded_audio, audio_bytes, suffix)
    transcription = await asyncio.to_thread(_dictation_stt.transcribe, audio, language)
    return transcription.text.strip()


def list_voices() -> tuple[list[dict[str, str]], str]:
    """All selectable voices plus the currently selected speaker id, for the
    voice-settings UI."""
    voices = [{"speaker": option.speaker, "label": option.label, "gender": option.gender} for option in VOICE_OPTIONS]
    return voices, voice_preference.get_selected_speaker()


def select_voice(speaker: str) -> None:
    voice_preference.set_selected_speaker(speaker)


async def _resolve_and_dispatch(
    dispatcher: CommandDispatcher,
    text: str,
    input_language: str,
    response_language: str,
    *,
    match_custom: bool = True,
) -> tuple[str, CommandStatus | None, str | None]:
    """The interpret -> plugin match -> ai_router -> dispatch pipeline shared
    by process_voice_query (text from Whisper transcription) and
    process_text_query (text typed directly into the desktop UI) — kept in
    one place so the two entry points can't drift on how a command actually
    gets resolved. Returns (reply_text, status, token)."""
    heard = await _ask_about_heard_reminder(dispatcher, text, input_language, response_language)
    if heard is not None:
        return heard

    delay = delayed_command_parser.extract_delay(text, input_language)
    if delay is not None:
        scheduled = await _schedule_delayed(dispatcher, delay, text, input_language, response_language)
        if scheduled is not None:
            return scheduled

    custom_match = custom_commands_registry.match(text) if match_custom else None
    parts = multi_command_parser.split_commands(text, input_language)
    if len(parts) > 1 and custom_match is None and not one_command(text, parts, input_language, interpret):
        return await _resolve_and_dispatch_multi(
            dispatcher, parts, input_language, response_language, match_custom=match_custom
        )

    text_to_interpret = text
    reply_text: str | None = None
    command: Command | None = None

    if custom_match is not None:
        if custom_commands_registry.needs_confirmation(custom_match):
            reply_text = t(msg.CUSTOM_COMMAND_NEEDS_DESKTOP, response_language, phrase=custom_match.trigger_phrase)
        elif custom_match.action_type is ActionType.TEXT_INSTRUCTION:
            text_to_interpret = custom_match.action_payload.get("instruction", "")
        else:
            command = Command(name=custom_commands_registry.dispatcher_command_name(custom_match.id), params={})

    if command is None and reply_text is None:
        command = interpret(text_to_interpret, input_language) or match_plugin_command(text_to_interpret)

    if command is None and reply_text is None:
        command = await asyncio.to_thread(command_classifier.match_system_command, text_to_interpret)

    if command is None and reply_text is None:
        command, reply_text = await ai_router.resolve_free_text(text_to_interpret, dispatcher.list_commands())

    guessed = command is not None and command.guessed
    if guessed and command is not None and lacks_value(command.name, command.params):
        command = None

    if command is not None and command.name == "schedule_event":
        raw_text = command.params.get("raw_text", "").strip()
        extracted = None
        if raw_text:
            try:
                extracted = await calendar_extraction.extract_event(raw_text)
            except Exception:
                logger.exception("Event extraction failed; using raw spoken text")
        if extracted is not None:
            command = Command(
                name="calendar_create_event",
                params={
                    "title": extracted.title,
                    "event_time": extracted.event_time.isoformat(),
                    "remind_before_minutes": str(extracted.remind_before_minutes),
                    "recurrence": extracted.recurrence.value,
                    "category": extracted.category,
                    "critical": extracted.critical,
                },
            )
        else:
            command = None
            reply_text = not_understood(response_language)

    if command is not None and command.name == "open_media":
        query = command.params.get("query", "").strip()
        if query:
            query = await media_query_correction.correct_query(query)
            target = media_youtube.build_search_url(query)
            command = Command(name=command.name, params={**command.params, "target": target})
        else:
            command = None
            reply_text = not_understood(response_language)

    if command is not None and command.name == "open_app":
        command = await _with_installed_app(command)

    if command is not None and command.name == "ui_action":
        raw_text = command.params.get("raw_text", "").strip()
        steps = None
        if raw_text:
            try:
                steps = await ui_service_layer.ground_instruction(raw_text)
            except Exception:
                logger.exception("UI action grounding failed; giving up on this request")
        if steps:
            announcement = ui_announce.describe_steps(steps, response_language)
            command = Command(
                name=command.name,
                params={"steps": ui_service_layer.to_command_params(steps), "announcement": announcement},
            )
        else:
            command = None
            reply_text = not_understood(response_language)

    if command is not None and command.name == "run_task_plan":
        raw_text = command.params.get("raw_text", "").strip()
        task_plan = None
        if raw_text:
            try:
                task_plan = await task_orchestrator_service_layer.build_plan(raw_text, dispatcher)
            except Exception:
                logger.exception("Task plan building failed; giving up on this request")
        if task_plan and task_plan.steps:
            response = request_plan(
                dispatcher,
                [{"command": step.command, "params": step.params} for step in task_plan.steps],
                task_plan.goal_text,
                task_orchestrator_announce.describe_plan(task_plan, response_language),
                response_language,
            )
            return localize_response(response, response_language), response.status, response.token
        command = None
        reply_text = not_understood(response_language)

    if command is not None and command.name == "start_board_game":
        command = None
        reply_text = t(msg.BOARD_GAMES_NEED_DESKTOP, response_language)

    if command is not None and command.name == "start_os_agent":
        command = None
        reply_text = t(msg.AGENT_NEEDS_DESKTOP, response_language)

    if command is not None and command.name in ("messaging_reply", "messaging_snooze"):
        command = None
        reply_text = t(msg.MESSAGING_NEEDS_DESKTOP, response_language)

    status: CommandStatus | None = None
    token: str | None = None

    if command is not None:
        if guessed and not dispatcher.is_dangerous(command.name):
            response = _ask_about_guess(dispatcher, command, response_language)
        else:
            response = await dispatcher.dispatch(command.name, command.params)
        reply_text = localize_response(response, response_language)
        status = response.status
        token = response.token
    elif reply_text is None:
        reply_text = not_understood(response_language)

    return reply_text, status, token


def _ask_about_guess(dispatcher: CommandDispatcher, command: Command, language: str) -> CommandResponse:
    action = step_name(command.name, command.params, language)
    return dispatcher.request_confirmation(
        command.name,
        command.params,
        t(msg.DID_YOU_MEAN_COMMAND, language, action=action),
        declined=t(msg.NOT_RUNNING, language),
    )


async def _ask_about_heard_reminder(
    dispatcher: CommandDispatcher, text: str, input_language: str, response_language: str
) -> tuple[str, CommandStatus | None, str | None] | None:
    """A reminder whose words had to be repaired is saved only after a
    "yes"; None when the text is not one."""
    heard = extract_heard_reminder(text, input_language)
    if heard is None:
        return None
    planned = await asyncio.to_thread(delayed_resolver.plan, heard, input_language, dispatcher)
    if not isinstance(planned, delayed_resolver.RunNow):
        return None
    command = planned.command
    when = delayed_msg.when_text(heard, response_language)
    response = dispatcher.request_confirmation(
        command.name,
        command.params,
        t(delayed_msg.CONFIRM_HEARD_REMINDER, response_language, when=when, title=command.params["title"]),
        declined=t(delayed_msg.NOT_REMINDING, response_language),
    )
    return localize_response(response, response_language), response.status, response.token


async def _with_installed_app(command: Command) -> Command:
    """Replaces a spoken name ("калькулятор") with the installed app it
    surely means; otherwise the command stays as it was said."""
    try:
        resolved = await app_resolver.resolve(command.params.get("target", ""))
    except Exception:
        logger.exception("App/game target resolution failed; using raw spoken text")
        return command
    if resolved is None or not resolved.is_confident:
        return command
    return Command(name=command.name, params={**command.params, "target": resolved.app.launch_target})


async def _schedule_delayed(
    dispatcher: CommandDispatcher,
    delay: delayed_command_parser.DelaySpec | delayed_command_parser.UnclearDelay,
    original_text: str,
    input_language: str,
    response_language: str,
) -> tuple[str, CommandStatus | None, str | None] | None:
    """Stores the non-time part of the request to run at delay.run_at. A
    dangerous command can't be pre-confirmed on this stateless endpoint (no
    place to hold the yes/no round-trip), so it's refused with a pointer to
    the desktop voice assistant, same as the other multi-turn commands. None
    when the time words belong to the command itself."""
    if isinstance(delay, delayed_command_parser.UnclearDelay):
        return t(delayed_msg.UNCLEAR_TIME, response_language, marker=delay.marker), None, None
    planned = await asyncio.to_thread(delayed_resolver.plan, delay, input_language, dispatcher)
    if isinstance(planned, delayed_resolver.NotDelayed):
        return None
    if isinstance(planned, delayed_resolver.Refused):
        return t(planned.message, response_language, command=delay.remainder), None, None
    if isinstance(planned, delayed_resolver.RunNow):
        response = await dispatcher.dispatch(planned.command.name, planned.command.params)
        return localize_response(response, response_language), response.status, response.token
    command = planned.command
    if command.name == "open_app":
        command = await _with_installed_app(command)
    if dispatcher.is_dangerous(command.name):
        return t(delayed_msg.DANGEROUS_NEEDS_DESKTOP, response_language, command=delay.remainder), None, None
    await asyncio.to_thread(
        delayed_service_layer.schedule,
        DelayedExecutionUnitOfWork(),
        command,
        delay.run_at,
        original_text,
        False,
    )
    when = delayed_msg.when_text(delay, response_language)
    return t(delayed_msg.SCHEDULED, response_language, command=delay.remainder, when=when), None, None


def _quoted(parts: list[str]) -> str:
    return ", ".join(f"«{part}»" for part in parts)


async def _resolve_and_dispatch_multi(
    dispatcher: CommandDispatcher,
    parts: list[str],
    input_language: str,
    response_language: str,
    *,
    match_custom: bool = True,
) -> tuple[str, CommandStatus | None, str | None]:
    """Runs each sub-command of a chained utterance through
    _resolve_and_dispatch in order and reports a combined result. A dangerous
    sub-command can't hold a pending confirmation on this stateless endpoint,
    so it's named as needing its own turn rather than executed; an unresolved
    sub-command is named too. Never recurses: each `part` has no separators
    left for split_commands to act on."""
    done: list[str] = []
    deferred: list[str] = []
    failed: list[str] = []
    for part in parts:
        reply_text, status, token = await _resolve_and_dispatch(
            dispatcher, part, input_language, response_language, match_custom=match_custom
        )
        if status == CommandStatus.CONFIRMATION_REQUIRED:
            if token:
                await dispatcher.confirm(token, approved=False)
            deferred.append(part)
        elif status == CommandStatus.EXECUTED:
            done.append(reply_text)
        else:
            failed.append(part)

    segments: list[str] = []
    if done:
        segments.append("; ".join(done))
    if failed:
        segments.append(t(msg.PARTS_NOT_UNDERSTOOD, response_language, parts=_quoted(failed)))
    if deferred:
        segments.append(t(msg.PARTS_NEED_CONFIRMATION, response_language, parts=_quoted(deferred)))
    combined = ". ".join(segment[:1].upper() + segment[1:] for segment in segments if segment)
    return combined or not_understood(response_language), None, None


async def process_voice_query(
    dispatcher: CommandDispatcher, audio_bytes: bytes, filename: str, language: str | None = None
) -> VoiceQueryResult:
    """The phone/browser thin-client counterpart of
    VoiceAssistantLoop._handle_command: takes an uploaded audio blob instead
    of a live microphone recording, but otherwise runs the exact same
    interpret -> plugin match -> ai_router -> dispatch pipeline, then
    synthesizes the reply to speech. Stateless per request; a
    confirmation_required response is resolved by the client calling the
    existing POST /api/command/confirm with the returned token, same as the
    desktop UI does for non-voice commands.

    `language`, when given (from the browser's language toggle), is passed
    straight to Whisper to pin decoding rather than relying on autodetect —
    see SpeechToText.transcribe and resolve_language."""
    suffix = Path(filename).suffix
    audio = await asyncio.to_thread(decode_uploaded_audio, audio_bytes, suffix)
    transcription = await asyncio.to_thread(_stt.transcribe, audio, language)
    text = transcription.text.strip()
    logger.info(
        "STT transcribed (web/phone client): %r (detected_language=%s, probability=%.2f)",
        text,
        transcription.detected_language,
        transcription.language_probability,
    )

    decision = resolve_language(
        transcription.detected_language, transcription.language_probability, voice_settings, override=language
    )
    response_language = resolve_response_language(decision.resolved, voice_settings)

    if not text:
        reply_text = not_understood(response_language)
        return VoiceQueryResult(
            transcribed_text="",
            reply_text=reply_text,
            language=response_language,
            audio_wav_base64=await asyncio.to_thread(synthesize_speech, reply_text, response_language),
            status=None,
            token=None,
        )

    with language_scope(response_language):
        reply_text, status, token = await _resolve_and_dispatch(dispatcher, text, decision.resolved, response_language)

    return VoiceQueryResult(
        transcribed_text=text,
        reply_text=reply_text,
        language=response_language,
        audio_wav_base64=await asyncio.to_thread(synthesize_speech, reply_text, response_language),
        status=status,
        token=token,
    )


async def process_voice_confirmation(
    dispatcher: CommandDispatcher, audio_bytes: bytes, filename: str, token: str, language: str | None = None
) -> VoiceQueryResult:
    """Voice counterpart of POST /api/command/confirm: the thin-client
    conversation loop (frontend/src/components/VoiceRecorder.tsx) calls this
    instead of process_voice_query for the turn right after a
    confirmation_required reply, so the spoken answer ("да"/"нет") is
    checked with is_affirmative and resolved against `token` directly.

    Without this, that recording used to go through process_voice_query like
    any other turn - a bare "да" doesn't match any rule-based command and
    isn't a real question either, so it came back as a generic "не поняла
    команду" instead of ever reaching the pending confirmation at all
    (which then just sat there until its TTL expired)."""
    suffix = Path(filename).suffix
    audio = await asyncio.to_thread(decode_uploaded_audio, audio_bytes, suffix)
    transcription = await asyncio.to_thread(_stt.transcribe, audio, language)
    text = transcription.text.strip()
    logger.info(
        "STT transcribed (voice confirmation turn): %r (detected_language=%s, probability=%.2f)",
        text,
        transcription.detected_language,
        transcription.language_probability,
    )

    decision = resolve_language(
        transcription.detected_language, transcription.language_probability, voice_settings, override=language
    )
    response_language = resolve_response_language(decision.resolved, voice_settings)

    approved = is_affirmative(text, decision.resolved)
    with language_scope(response_language):
        response = await dispatcher.confirm(token, approved)
    reply_text = localize_response(response, response_language)

    return VoiceQueryResult(
        transcribed_text=text,
        reply_text=reply_text,
        language=response_language,
        audio_wav_base64=await asyncio.to_thread(synthesize_speech, reply_text, response_language),
        status=response.status,
        token=response.token,
    )


async def process_text_query(
    dispatcher: CommandDispatcher, text: str, language: str | None = None, *, match_custom: bool = True
) -> VoiceQueryResult:
    """Typed-text counterpart of process_voice_query, for the desktop UI's
    keyboard input box: skips audio decoding and speech recognition
    entirely since the text is already known, but resolves it through the
    exact same interpret -> plugin match -> ai_router -> dispatch pipeline
    (see _resolve_and_dispatch) as a spoken query, so typing and speaking
    the same words produce the same result.

    No reply audio is synthesized — a typed question gets a typed answer
    back, not an unsolicited spoken interruption; `audio_wav_base64` is
    always None here (VoiceQueryResult's shape is reused as-is so the
    frontend can render both kinds of query with the same component)."""
    text = text.strip()
    preferred = language if language in voice_settings.supported_languages else voice_settings.fallback_language
    input_language = detect_text_language(text, preferred)
    response_language = resolve_response_language(input_language, voice_settings)

    if not text:
        return VoiceQueryResult(
            transcribed_text="",
            reply_text=not_understood(response_language),
            language=response_language,
            audio_wav_base64=None,
            status=None,
            token=None,
        )

    with language_scope(response_language):
        reply_text, status, token = await _resolve_and_dispatch(
            dispatcher, text, input_language, response_language, match_custom=match_custom
        )

    record_user(text, "text")
    record_assistant(reply_text, "text")

    return VoiceQueryResult(
        transcribed_text=text,
        reply_text=reply_text,
        language=response_language,
        audio_wav_base64=None,
        status=status,
        token=token,
    )
