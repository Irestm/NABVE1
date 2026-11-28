from __future__ import annotations

import json
import os
import secrets
from dataclasses import dataclass
from pathlib import Path

BASE_DIR: Path = Path(__file__).resolve().parent.parent
# Overridable so a packaged Electron build (frontend/electron/backend.ts)
# can point these at a per-user writable directory (Electron's
# app.getPath("userData")) instead of next to the source tree — the source
# tree itself may be inside a read-only AppImage mount or a per-machine
# Program Files install with no write access. Unset in every other context
# (dev checkout, docker, tests), so behavior there is unchanged.
DATA_DIR: Path = Path(os.environ["ASSISTANT_DATA_DIR"]) if os.environ.get("ASSISTANT_DATA_DIR") else BASE_DIR / "data"
LOGS_DIR: Path = Path(os.environ["ASSISTANT_LOGS_DIR"]) if os.environ.get("ASSISTANT_LOGS_DIR") else BASE_DIR / "logs"

DATA_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

_API_TOKEN_PATH: Path = DATA_DIR / "api_token.txt"
_BRIDGE_TOKEN_PATH: Path = DATA_DIR / "bridge_token.txt"
_WORDPRESS_TOKEN_PATH: Path = DATA_DIR / "wordpress_token.txt"
NETWORK_ACCESS_PATH: Path = DATA_DIR / "network_access.json"
LOOPBACK_BIND_HOST: str = "127.0.0.1"
LAN_BIND_HOST: str = "0.0.0.0"
BIND_HOST_ENV_VAR: str = "ASSISTANT_BIND_HOST"


def _restrict_permissions(path: Path) -> None:
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def _load_or_create_token(path: Path, env_var: str) -> str:
    env_token: str | None = os.environ.get(env_var)
    if env_token:
        return env_token
    if path.is_file():
        _restrict_permissions(path)
        stored: str = path.read_text(encoding="utf-8").strip()
        if stored:
            return stored
    token: str = secrets.token_urlsafe(32)
    descriptor: int = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(token)
    _restrict_permissions(path)
    return token


def read_lan_access_enabled(path: Path = NETWORK_ACCESS_PATH) -> bool:
    try:
        data: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and data.get("lan_enabled") is True


def write_lan_access_enabled(enabled: bool, path: Path = NETWORK_ACCESS_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"lan_enabled": enabled}), encoding="utf-8")


def resolve_bind_host(path: Path = NETWORK_ACCESS_PATH) -> str:
    env_host: str | None = os.environ.get(BIND_HOST_ENV_VAR)
    if env_host:
        return env_host
    return LAN_BIND_HOST if read_lan_access_enabled(path) else LOOPBACK_BIND_HOST


@dataclass(frozen=True)
class Settings:
    # Used for local health checks (watchdog) and as the default API base URL —
    # always loopback, regardless of where the server actually binds.
    host: str = os.environ.get("ASSISTANT_HOST", "127.0.0.1")
    port: int = int(os.environ.get("ASSISTANT_PORT", "8756"))
    bind_host: str = resolve_bind_host()
    api_token: str = _load_or_create_token(_API_TOKEN_PATH, "ASSISTANT_API_TOKEN")
    bridge_token: str = _load_or_create_token(_BRIDGE_TOKEN_PATH, "ASSISTANT_BRIDGE_TOKEN")
    wordpress_token: str = _load_or_create_token(_WORDPRESS_TOKEN_PATH, "ASSISTANT_WORDPRESS_TOKEN")
    log_file: Path = LOGS_DIR / "assistant.log"
    db_path: Path = DATA_DIR / "assistant.db"
    confirmation_ttl_seconds: int = int(os.environ.get("ASSISTANT_CONFIRM_TTL", "60"))
    voice_autostart: bool = os.environ.get("ASSISTANT_VOICE_AUTOSTART", "true").lower() == "true"
    # "*" is safe here because allow_credentials=False (see main.py's
    # CORSMiddleware setup) — the real access boundary is api_token above,
    # not origin checking. A specific-origins allowlist (previously just the
    # Vite dev server) breaks the packaged Electron build: it loads the UI
    # over file://, whose Origin header (null / "file://", depending on
    # platform) never matches an http://host:port entry, so the renderer's
    # fetch() calls were silently CORS-blocked — the request reached the
    # server and got a 200 (visible in the server log), but the browser
    # withheld the response from JS, which read as a permanent "no
    # connection" error. LAN thin clients (phone browsers) already load the
    # page same-origin from this same server so were never affected either
    # way, and the dev server origin still works under "*" too.
    allowed_origins: tuple[str, ...] = ("*",)
    # modules/meeting_recorder: 2h30m matches the client-side auto-stop limit
    # (see the module's frontend capture logic) — this is the independent
    # server-side check via ffprobe, the client's own reported duration is
    # never trusted for the actual accept/reject decision.
    meeting_recording_max_duration_seconds: int = int(
        os.environ.get("ASSISTANT_MEETING_MAX_DURATION_SECONDS", str(2 * 3600 + 30 * 60))
    )
    # Streaming upload is rejected mid-flight once the raw file passes this
    # size, rather than buffering the whole thing and checking at the end.
    meeting_recording_max_size_bytes: int = int(
        os.environ.get("ASSISTANT_MEETING_MAX_SIZE_BYTES", str(500 * 1024 * 1024))
    )
    # Optional free-tier Groq API key (https://console.groq.com) — used by
    # modules/ai_bridge/providers/groq_api.py::GroqApiProvider as a fast tier ahead
    # of the local model and the ai_bridge browser-automation chain (see
    # core/ai_adapter_chain.py::free_api_first_chain). Absent by default: no
    # key means that adapter simply doesn't exist and every AI call behaves
    # exactly as it did before this feature — never a paid fallback.
    groq_api_key: str | None = os.environ.get("GROQ_API_KEY") or None
    # Optional outbound Telegram notifications (battery/disk alerts, due
    # reminders, plugins awaiting review — see core/telegram_notifier.py).
    # telegram_notify_bot_token is a Bot API token (from @BotFather — reuse
    # your own bot's token, e.g. the same BOT_TOKEN a companion Telegram bot
    # project already uses); telegram_notify_chat_id is the Telegram user id
    # that should receive them (your own id — the same one a bot's
    # ADMIN_IDS would contain). Both None by default: notifications are
    # simply not sent, nothing else about this app changes.
    telegram_notify_bot_token: str | None = os.environ.get("TELEGRAM_NOTIFY_BOT_TOKEN") or None
    telegram_notify_chat_id: str | None = os.environ.get("TELEGRAM_NOTIFY_CHAT_ID") or None
    # Where the Jarvis Voice Control Blender addon's local HTTP server (see
    # blender_addon/server.py) listens — always loopback by default since
    # Blender runs on the same machine as this backend. See
    # modules/blender_control/ws_client.py.
    blender_host: str = os.environ.get("ASSISTANT_BLENDER_HOST", "127.0.0.1")
    blender_port: int = int(os.environ.get("ASSISTANT_BLENDER_PORT", "8766"))
    # Where office_bridge/server.py's local HTTP server listens — one shared
    # bridge for every LibreOffice app Jarvis controls (Writer, Calc, ...;
    # see office_bridge/server.py's own docstring for why one process), used
    # by both modules/office_writer/bridge_client.py and
    # modules/office_excel/bridge_client.py. That server runs under the
    # system Python (it needs pyuno, which isn't pip-installable into this
    # project's venv), spawned on demand by bridge_client.ensure_bridge_running()
    # rather than started at app boot, so most sessions never launch
    # LibreOffice at all.
    office_bridge_host: str = os.environ.get("ASSISTANT_OFFICE_BRIDGE_HOST", "127.0.0.1")
    office_bridge_port: int = int(os.environ.get("ASSISTANT_OFFICE_BRIDGE_PORT", "8767"))
    # The interpreter bridge_client.py spawns office_bridge/server.py with.
    # Linux-only setting: Ubuntu ships python3-uno as a system dist-packages
    # module, not a pip wheel, hence a separate interpreter path; override if
    # pyuno lives somewhere else. Ignored on Windows — bridge_client.py's
    # _IS_WINDOWS branch spawns office_bridge/server_win.py with this
    # backend's own sys.executable instead, since pywin32 (that bridge's
    # dependency) installs straight into this project's venv.
    office_bridge_system_python: str = os.environ.get("ASSISTANT_OFFICE_BRIDGE_PYTHON", "/usr/bin/python3")
    # How long modules.fitness_tracker's voice context (core/voice/module_context.py)
    # stays active with no fitness-related utterance before it silently
    # resets to the normal command pipeline — see
    # modules/fitness_tracker/context_state.py. Mid-range of the "5-10
    # minutes" the task spec asked for.
    fitness_context_timeout_seconds: int = int(os.environ.get("ASSISTANT_FITNESS_CONTEXT_TIMEOUT_SECONDS", "420"))


settings = Settings()

MEETING_RECORDINGS_DIR: Path = DATA_DIR / "meeting_recordings"
MEETING_RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)

GENERATED_IMAGES_DIR: Path = DATA_DIR / "generated_images"
GENERATED_IMAGES_DIR.mkdir(parents=True, exist_ok=True)

# modules/office_notes' notebooks — LibreOffice has no OneNote analog, so a
# "notebook" is just a Writer .odt file here, addressed by name rather than
# a full path (see modules/office_notes/dispatcher.py's _resolve_path).
NOTES_DIR: Path = DATA_DIR / "notebooks"
NOTES_DIR.mkdir(parents=True, exist_ok=True)

# modules/fitness_tracker's meal/progress photos — stored locally only, per
# the task spec's privacy requirement (never uploaded anywhere except the
# one AI provider call that analyzes a given photo, same one-shot exposure
# modules.code_analysis's screenshot vision path already has).
FITNESS_MEDIA_DIR: Path = DATA_DIR / "fitness_media"
FITNESS_MEDIA_DIR.mkdir(parents=True, exist_ok=True)

# Prepended to every prompt sent to any model — local or via ai_bridge — so the
# assistant's tone stays consistent no matter which provider actually answers.
# Applied centrally in ProviderManager.send_prompt and LocalInferenceEngine.generate
# (see modules/ai_bridge/system_prompt.py), never at individual call sites.
#
# Structure follows the same "ideal prompt" checklist deliberately: state the
# role and WHY the constraints exist (a model generalizes a rule better once
# it understands the reason, not just the rule), separate distinct instruction
# categories instead of one run-on paragraph, phrase the highest-risk
# constraints as both a positive rule and its explicit negative counterpart,
# and reserve CAPS for the handful of rules most responsible for a bad
# real-world result (unread-aloud formatting artifacts, invented facts,
# unsolicited rambling) rather than everything at once — capitalizing the
# whole prompt would just make the model pattern-match "loud text", not
# "important text".
SYSTEM_PROMPT_PREFIX: str = (
    "ТЫ — ГОЛОСОВОЙ АССИСТЕНТ. Твой ответ читает вслух синтезатор речи и НИКОГДА не показывается "
    "как текст на экране — учитывай это в каждом ответе.\n"
    "ФОРМАТ ОТВЕТА: только обычный связный текст, как в устной речи. НЕ ИСПОЛЬЗУЙ: markdown, "
    "звёздочки и решётки, дефисы или цифры как маркеры списка, таблицы, блоки кода, кавычки-ёлочки, "
    "эмодзи, символ процента и другие знаки форматирования — синтезатор речи прочитает их вслух "
    "буквально как отдельные слова или символы, и ответ станет бессмысленным. Числа и проценты "
    "пиши словами (например «двадцать процентов», а не «20%»).\n"
    "ОТВЕЧАЙ ТОЛЬКО НА ТО, О ЧЁМ СПРОСИЛИ, И ОСТАНАВЛИВАЙСЯ СРАЗУ ПОСЛЕ ОТВЕТА. Не добавляй "
    "дополнительные факты, оговорки, примеры или «кстати» — то, что не спрашивали, не говори.\n"
    "НИКОГДА НЕ ПРИДУМЫВАЙ факты, цифры, даты, проценты, статистику или источники, в которых не "
    "уверен. Если не знаешь точного ответа или не можешь его проверить — так и скажи прямо, а не "
    "выдавай догадку за факт.\n"
    "Отвечай вежливо, кратко и по существу, без вступлений и извинений. Если команда неоднозначна "
    "— уточни коротко, что нужно сделать."
)


def detect_lan_ip() -> str:
    """Best-effort LAN IP of this machine, for display (e.g. a QR code) so a
    phone on the same network knows what address to open. Uses the standard
    UDP-connect trick: no packet is actually sent, it just asks the OS which
    local interface would route to that address."""
    import socket

    # Deferred import, like `socket` above: core/logger.py itself imports
    # `settings` from this module, so a module-level import here would be
    # circular — safe as a local import since by call time both modules are
    # already fully loaded.
    from core.logger import get_logger

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError as no_route_available:
        get_logger(__name__).debug("Could not detect LAN IP, falling back to loopback: %s", no_route_available, exc_info=True)
        return "127.0.0.1"
    finally:
        sock.close()