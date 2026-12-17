from __future__ import annotations

import re

from core.voice import messages as msg
from core.voice.flows.turn import FlowResult, VoiceTurn
from core.voice.intent import Command
from core.voice.phrase_matching import fuzzy_contains_phrase
from modules.messaging import service_layer, text_cleanup
from modules.messaging.domain import PendingMessage
from modules.messaging.duration import parse_duration_minutes
from modules.messaging.uow import MessagingUnitOfWork

_TELEGRAM_SUFFIX_PATTERN = re.compile(r"\s*(?:в\s+телеграм[е]?|in\s+telegram)\s*$", re.IGNORECASE)

_GMAIL_SUFFIX_PATTERN = re.compile(r"\s*(?:на\s+почте|в\s+gmail|на\s+email|in\s+gmail)\s*$", re.IGNORECASE)


def has_pending_messages() -> bool:
    return bool(service_layer.list_pending(MessagingUnitOfWork()))


def _match_sender(text: str, pending: list[PendingMessage]) -> PendingMessage | None:
    text = text.strip()
    if not text:
        return None
    candidates = [message for message in pending if fuzzy_contains_phrase(text, message.sender_label)]
    return candidates[0] if len(candidates) == 1 else None


def resolve_target(raw_target: str, turn: VoiceTurn) -> tuple[PendingMessage | None, bool]:
    """Which pending watched-contact message "ответь"/"отложи"/"измени"
    refers to.

    A single pending message is used regardless of `raw_target`, which
    often isn't a name at all (snooze passes "на 10 минут"); a wrong guess
    in `reply` is still caught when it reads the recipient back before
    sending. With several, `raw_target` must fuzzy-match exactly one sender,
    otherwise the user is asked "от кого?" once.

    Returns (None, interrupted) if nothing is pending or the answer didn't
    settle it."""
    pending = service_layer.list_pending(MessagingUnitOfWork())
    if not pending:
        turn.say(turn.text(msg.NO_PENDING_MESSAGES))
        return None, False
    if len(pending) == 1:
        return pending[0], False

    target = _match_sender(raw_target, pending)
    if target is not None:
        return target, False

    names = ", ".join(message.sender_label for message in pending)
    answer = turn.ask_free_text(turn.text(msg.FROM_WHOM, names=names))
    if answer is None:
        return None, True
    if not answer:
        return None, False
    target = _match_sender(answer, pending)
    if target is not None:
        return target, False
    return None, turn.say_not_understood()


def reply(command: Command, turn: VoiceTurn) -> FlowResult:
    """ "messaging_reply": dictate, clean up, read back, confirm, send.

    The command is registered dangerous=True to protect raw /api/command
    calls, but the generic confirmation can't say what is about to be sent.
    The "Ира: «…». Отправить?" question here is the real confirmation, so
    the send is dispatched from here with no second prompt."""
    target, interrupted = resolve_target(command.params.get("raw_target", ""), turn)
    if target is None:
        return None, interrupted

    dictated = turn.ask_free_text(turn.text(msg.WHAT_TO_REPLY), detail="Слушаю ответ")
    if dictated is None:
        return None, True
    if not dictated:
        return None, False

    cleaned = turn.run_or_none(
        text_cleanup.clean_dictated_text(dictated), "Dictated reply cleanup failed; using the raw transcription"
    )
    text = dictated if cleaned is None else cleaned

    approved = turn.ask_yes_no(turn.text(msg.SEND_REPLY, sender=target.sender_label, text=text), turn.spoken_language)
    if approved is None:
        return None, True
    if not approved:
        return None, turn.say(turn.text(msg.NOT_SENDING))

    params = {
        "message_id": target.id,
        "text": text,
        "expected_received_at": target.received_at.isoformat() if target.received_at else None,
    }
    return None, turn.say_response(turn.dispatch_announced(command.name, params))


def snooze(command: Command, turn: VoiceTurn) -> FlowResult:
    """ "messaging_snooze": takes the duration from the command itself
    ("отложи Иру на 10 минут") and asks only if there is none. No AI
    escalation for an answer that doesn't parse — see
    modules/messaging/duration.py."""
    raw_text = command.params.get("raw_text", "")
    target, interrupted = resolve_target(raw_text, turn)
    if target is None:
        return None, interrupted

    minutes = parse_duration_minutes(raw_text)
    if minutes is None:
        answer = turn.ask_free_text(turn.text(msg.SNOOZE_FOR_HOW_LONG))
        if answer is None:
            return None, True
        minutes = parse_duration_minutes(answer) if answer else None
    if minutes is None:
        return None, turn.say_not_understood()
    return Command(name=command.name, params={"message_id": target.id, "minutes": minutes}), False


def edit_pending(command: Command, turn: VoiceTurn) -> FlowResult:
    """ "edit_pending_message": settles which message and what to do with
    it; the edit itself happens in modules.text_editing's handler. Always
    asks for the instruction — it can't be guessed from the command."""
    target, interrupted = resolve_target(command.params.get("raw_target", ""), turn)
    if target is None:
        return None, interrupted

    instruction = turn.ask_free_text(turn.text(msg.WHICH_INSTRUCTION), detail="Слушаю инструкцию")
    if instruction is None:
        return None, True
    if not instruction:
        return None, turn.say_not_understood()
    return Command(name=command.name, params={"message_id": target.id, "instruction": instruction}), False


def watch_contact(command: Command, turn: VoiceTurn) -> FlowResult:
    """ "messaging_watch_contact": strips a trailing "в телеграме"/"на
    почте" and uses the rest literally as the identifier — no AI, no
    follow-up question. The suffix decides the source; with neither it is
    Telegram."""
    raw_text = command.params.get("raw_text", "").strip()
    without_gmail = _GMAIL_SUFFIX_PATTERN.sub("", raw_text).strip()
    if without_gmail != raw_text:
        source, identifier = "gmail", without_gmail
    else:
        source, identifier = "telegram", _TELEGRAM_SUFFIX_PATTERN.sub("", raw_text).strip()
    if not identifier:
        return None, turn.say_not_understood()
    return Command(name=command.name, params={"source": source, "identifier": identifier}), False
