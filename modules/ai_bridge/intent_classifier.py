from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from difflib import SequenceMatcher

from core.ai_adapter_chain import LOCAL_PROVIDER_NAMES
from core.logger import get_logger
from core.models import CommandDescriptor
from core.ports import PromptProviderPort
from modules.hardware_adaptive.local_commands import shortlist

logger = get_logger(__name__)

_DIRECT_MATCH_SIMILARITY_THRESHOLD = 0.82

_JSON_OBJECT_PATTERN = re.compile(r"\{.*\}", re.DOTALL)


_NOT_A_COMMAND_HINT = (
    "Приветствие, благодарность, просьба рассказать или объяснить и вопрос о мире — не команда: "
    '"matched_command": null, "is_direct_question": true.'
)


@dataclass(frozen=True)
class ClassificationResult:
    matched_command: str | None
    is_direct_question: bool
    params: dict[str, str]
    classification_failed: bool = False
    guessed: bool = False


def _normalize(text: str) -> str:
    return re.sub(r"[^\w\s']", "", text, flags=re.UNICODE).strip().lower()


def _best_direct_match(text: str, commands: list[CommandDescriptor]) -> tuple[str | None, float]:
    normalized = _normalize(text)
    if not normalized:
        return None, 0.0
    best_name: str | None = None
    best_score = 0.0
    for command in commands:
        for candidate in (command.name, command.name.replace("_", " ")):
            score = SequenceMatcher(None, normalized, candidate.lower()).ratio()
            if score > best_score:
                best_score = score
                best_name = command.name
    return best_name, best_score


_CONTEXT_FEW_SHOT_EXAMPLES = (
    "Пример 1: контекст разговора — "
    '"пользователь спросил про погоду в Одессе на завтра, была вызвана команда '
    'weather_get(city=Одесса, when=tomorrow)". Новая фраза пользователя: "а послезавтра?". '
    'Правильный ответ: {"matched_command": "weather_get", "params": {"city": "Одесса", '
    '"when": "day_after_tomorrow"}, "is_direct_question": false} — потому что город не '
    "назван заново в новой фразе, значит он берётся из контекста, а сама фраза меняет только "
    "один параметр (when).\n"
    "Пример 2: контекст разговора — "
    '"пользователь сказал: «подними громкость». Ассистент выполнил команду change_volume с '
    "параметрами {'delta_percent': '10'}.\" Новая фраза пользователя: \"ладно, на 50\". "
    'Правильный ответ: {"matched_command": "set_volume", "params": {"percent": "50"}, '
    '"is_direct_question": false} — потому что фраза называет конкретное значение громкости, '
    "а не просит изменить её ещё на сколько-то, значит нужна другая команда из той же тематики "
    "(абсолютная установка, а не относительное изменение), хотя в контексте была указана "
    "предыдущая команда."
)


def _build_prompt(text: str, commands: list[CommandDescriptor], context_hint: str | None = None) -> str:
    command_list = "; ".join(f"{c.name} — {c.description}" for c in commands)
    context_section = (
        f"{_CONTEXT_FEW_SHOT_EXAMPLES}\n\n"
        f"Контекст этого же разговора (предыдущая реплика): {context_hint} "
        "Если новая фраза пользователя — это уточнение или продолжение той же темы без явного "
        "повторения предмета (например спросил про погоду в городе N, потом спросил только "
        '"а вчера?" или "а сколько градусов?") — по аналогии с примером выше используй этот '
        "контекст, чтобы понять, о чём речь, и подставь недостающие параметры из него. "
        if context_hint
        else ""
    )
    return (
        f"{context_section}Пользователь сказал: '{text}'. Вот список доступных команд системы: {command_list}. "
        "Определи, что хотел пользователь и какая команда из списка подходит, либо ответь, что "
        "это обычный вопрос, требующий ответа, а не команда. Если команда подходит и в её описании "
        "названы параметры (в скобках или по тексту) — извлеки их значения из фразы пользователя и "
        'верни в объекте "params" с ключами ровно такими же, как названы в описании; если значение '
        "какого-то параметра не удаётся определить из фразы, не включай этот ключ вовсе. "
        "Ответь ТОЛЬКО JSON-объектом без пояснений, строго в формате "
        '{"matched_command": "<имя_команды_или_null>", "params": {}, '
        '"is_direct_question": true|false}.'
    )


def _parse_classification(raw: str, commands: list[CommandDescriptor]) -> ClassificationResult:
    match = _JSON_OBJECT_PATTERN.search(raw)
    if not match:
        logger.warning("AI intent classification returned no JSON object; treating as unclassified")
        return ClassificationResult(
            matched_command=None, is_direct_question=True, params={}, classification_failed=True
        )

    try:
        parsed = json.loads(match.group(0))
    except json.JSONDecodeError:
        logger.warning("AI intent classification returned invalid JSON; treating as unclassified")
        return ClassificationResult(
            matched_command=None, is_direct_question=True, params={}, classification_failed=True
        )

    matched = parsed.get("matched_command")
    valid_names = {c.name for c in commands}
    if matched not in valid_names:
        matched = None

    raw_params = parsed.get("params")
    params = {str(key): str(value) for key, value in raw_params.items()} if isinstance(raw_params, dict) else {}

    is_question = bool(parsed.get("is_direct_question", matched is None))
    return ClassificationResult(matched_command=matched, is_direct_question=is_question, params=params)


async def classify(
    text: str,
    commands: list[CommandDescriptor],
    provider_manager: PromptProviderPort,
    *,
    similarity_threshold: float = _DIRECT_MATCH_SIMILARITY_THRESHOLD,
    context_hint: str | None = None,
) -> ClassificationResult:
    """Classify free-text `text` (from voice or typed input) that didn't match
    any of the system's rule-based command patterns. A near-verbatim match
    against a registered command name is accepted directly, as a cheap
    optimization; otherwise the currently active AI provider is asked to pick
    between a command match and an ordinary question, via `provider_manager`
    using its fastest available mode.

    `context_hint`, if given, is a one-line summary of the previous
    exchange within the same active voice session (see
    core/voice/flows/turn.py's DialogMemory) — lets an
    elliptical follow-up ("а сегодня какая была?" with no "погода" at all)
    resolve against the same command/params as the turn before it, instead
    of every utterance being classified in total isolation. Skipped
    entirely for the cheap direct-name-match path above, which doesn't
    need it.
    """
    best_name, score = _best_direct_match(text, commands)
    if best_name is not None and score >= similarity_threshold:
        return ClassificationResult(matched_command=best_name, is_direct_question=False, params={})

    local = getattr(provider_manager, "name", "") in LOCAL_PROVIDER_NAMES
    if local:
        commands = shortlist(commands)
    prompt = _build_prompt(text, commands, context_hint)
    if local:
        prompt = f"{prompt} {_NOT_A_COMMAND_HINT}"
    try:
        raw = await provider_manager.send_prompt(prompt, fast_mode=True)
    except Exception:
        logger.exception("AI intent classification failed")
        return ClassificationResult(
            matched_command=None, is_direct_question=True, params={}, classification_failed=True
        )

    return replace(_parse_classification(raw, commands), guessed=local)
