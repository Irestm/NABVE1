from __future__ import annotations

from core import system_messages
from core.i18n import t
from core.logger import get_logger
from core.voice import gender as gender_module
from modules.figma_control import command_parser, screen_fallback
from modules.figma_control import messages as msg
from modules.figma_control.command_parser import session_state
from modules.figma_control.ws_server import FigmaPluginUnavailableError, figma_ws_server

logger = get_logger(__name__)

_SELECTS_A_LAYER = frozenset({"select_layer", "create_rectangle", "create_text", "create_frame"})


def _update_session_state(action: str, params: dict, plugin_result: dict | None) -> None:
    if action == "delete_layer":
        deleted_name = params.get("layer_name")
        if deleted_name and session_state.last_selected_layer == deleted_name:
            session_state.last_selected_layer = None
        return

    if action not in _SELECTS_A_LAYER:
        return

    name = None
    if plugin_result:
        name = plugin_result.get("name")
    if not name:
        name = params.get("layer_name")
    if name:
        session_state.last_selected_layer = name


async def _try_plugin(action: str, params: dict) -> str | None:
    """Returns the spoken result if the plugin handled `action`, or None if
    the caller should fall back to screen_fallback.py (plugin not
    connected, unreachable, or it replied {"status": "unsupported"})."""
    if not figma_ws_server.is_plugin_connected:
        return None

    try:
        response = await figma_ws_server.send_command(action, params)
    except FigmaPluginUnavailableError as exc:
        logger.info("Figma plugin unavailable mid-command ('%s'), falling back: %s", action, exc)
        return None

    status = response.get("status")
    message = response.get("message") or ""

    if status == "unsupported":
        logger.info("Figma plugin reported '%s' as unsupported, falling back", action)
        return None

    if status == "success":
        _update_session_state(
            action, params, response.get("result") if isinstance(response.get("result"), dict) else None
        )
        return message or t(system_messages.DONE)

    return message or t(msg.FAILED)


def _try_fallback(action: str, params: dict) -> str:
    try:
        message = screen_fallback.execute(action, params)
    except screen_fallback.FigmaNotFocusedError as exc:
        logger.info("Figma fallback refused: %s", exc)
        return t(msg.NOT_FOCUSED)
    except screen_fallback.FallbackActionUnsupportedError as exc:
        logger.info("Figma fallback has no way to do this: %s", exc)
        return t(msg.UNSUPPORTED)
    except RuntimeError as exc:
        logger.warning("Figma fallback dependency missing: %s", exc)
        return t(msg.MISSING_COMPONENT)
    except Exception:
        logger.exception("Figma screen fallback failed for action '%s'", action)
        return t(msg.FAILED)

    _update_session_state(action, params, None)
    return message


async def process_figma_command(text: str) -> str:
    """Entry point for the whole module (see modules/figma_control/handlers.py,
    which registers this behind the dispatcher, and core/voice/intent/creation.py's
    trigger phrases). Parses the voice text, tries the Figma plugin over
    WebSocket first, and falls back to screen_fallback.py's pyautogui/OCR
    path whenever the plugin isn't connected or can't handle this
    particular action. Always returns text meant to be spoken
    aloud, never raises."""
    parsed = await command_parser.parse_command(text)
    if parsed is None:
        return gender_module.pick(t(msg.NOT_UNDERSTOOD_MALE), t(msg.NOT_UNDERSTOOD_FEMALE))

    plugin_message = await _try_plugin(parsed.action, parsed.params)
    if plugin_message is not None:
        return plugin_message

    return _try_fallback(parsed.action, parsed.params)
