from __future__ import annotations

from core.voice import messages as msg
from core.voice.flows.turn import FlowResult, VoiceTurn
from core.voice.intent import Command
from modules.app_catalog import resolver as app_resolver
from modules.media import query_correction, recommender, youtube


def open_app(command: Command, turn: VoiceTurn) -> FlowResult:
    """ "open_app": maps a possibly speech-garbled target ("дед селс") to
    something actually installed on this machine. A confident match replaces
    the target silently, a weaker one asks "вы имели в виду X?" first. With
    no match, a failure or a "no", the command goes on with the raw text
    unchanged."""
    resolved = turn.run_or_none(
        app_resolver.resolve(command.params.get("target", "")),
        "App/game target resolution failed; using raw spoken text",
    )
    if resolved is None:
        return command, False

    resolved_command = Command(name=command.name, params={**command.params, "target": resolved.app.launch_target})
    if resolved.is_confident:
        return resolved_command, False

    approved = turn.ask_yes_no(turn.text(msg.DID_YOU_MEAN_APP, name=resolved.app.display_name), turn.spoken_language)
    if approved is None:
        return None, True
    return (resolved_command if approved else command), False


def open_media(command: Command, turn: VoiceTurn) -> FlowResult:
    """ "open_media": builds a YouTube search for the named title, or, for a
    bare "включи музыку", asks about the user's mood and searches for what
    the AI recommends. Gives up if nothing usable came back: unlike
    open_app there is no raw target worth opening."""
    query = command.params.get("query", "").strip()
    if query:
        query = turn.run(query_correction.correct_query(query))
    else:
        mood = turn.ask_free_text(turn.text(msg.WHAT_MOOD))
        if mood is None:
            return None, True
        if not mood:
            return None, False
        query = turn.run_or_none(
            recommender.recommend(command.params.get("kind", "video"), mood),
            "Media recommendation failed; giving up on this request",
        )
        if not query:
            return None, turn.say_not_understood()

    target = youtube.build_search_url(query)
    return Command(name=command.name, params={**command.params, "target": target}), False
