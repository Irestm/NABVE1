from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field

BrowserProviderName = Literal["gemini", "chatgpt", "deepseek", "grok"]
UIVisibilityAction = Literal["show", "hide"]
BoardGameKind = Literal["chess", "checkers"]
BoardGameDifficulty = Literal[
    "very_easy",
    "easy",
    "easy_plus",
    "medium",
    "medium_plus",
    "hard",
    "hard_plus",
    "very_hard",
    "very_hard_plus",
    "impossible",
]


class AssistantState(str, Enum):
    IDLE = "idle"
    LISTENING = "listening"
    PROCESSING = "processing"
    THINKING = "thinking"
    SPEAKING = "speaking"
    ERROR = "error"
    ONBOARDING = "onboarding"
    BACKGROUND_LISTENING = "background_listening"
    PAUSED = "paused"
    CRITICAL_REMINDER = "critical_reminder"
    DISCUSSION = "discussion"


class CommandRequest(BaseModel):
    command: str = Field(..., min_length=1)
    params: dict[str, Any] = Field(default_factory=dict)


class ConfirmRequest(BaseModel):
    token: str = Field(..., min_length=1)
    approved: bool = True


class CommandStatus(str, Enum):
    EXECUTED = "executed"
    CONFIRMATION_REQUIRED = "confirmation_required"
    CANCELLED = "cancelled"
    FAILED = "failed"


GENERIC_EXECUTED_MESSAGE = "Команда выполнена."

GENERIC_FAILED_MESSAGE = "Не удалось выполнить команду."


class CommandResponse(BaseModel):
    status: CommandStatus
    command: str
    message: str = ""
    token: str | None = None
    result: dict[str, Any] | None = None
    explained: bool = False


class GestureCalibrationState(BaseModel):
    phase_index: int
    total_phases: int
    label: str
    instruction: str
    reps_done: int
    reps_target: int
    done: bool
    phase_key: Literal["steady", "corners", "click", "done"] = "steady"


class ServiceHealthResponse(BaseModel):
    name: str
    state: Literal["running", "stopped", "degraded", "failed"]
    error: str | None = None


class StatusResponse(BaseModel):
    state: AssistantState
    detail: str = ""
    active_module_context: str | None = None
    gesture_mode_active: bool = False
    gesture_calibration: GestureCalibrationState | None = None
    services: list[ServiceHealthResponse] = Field(default_factory=list)


class DelayedTaskResponse(BaseModel):
    id: int
    original_text: str
    command_name: str
    run_at: str


class ConversationTurnResponse(BaseModel):
    timestamp: str
    role: Literal["user", "assistant"]
    text: str
    source: Literal["voice", "text"]


class CommandDescriptor(BaseModel):
    name: str
    dangerous: bool
    description: str


class CommandParamField(BaseModel):
    name: str
    type: Literal["number", "text", "select"]
    label: str
    min: float | None = None
    max: float | None = None
    options: list[str] | None = None
    optional: bool = False


class CommandButtonDescriptor(BaseModel):
    name: str
    label: str
    icon: str
    dangerous: bool
    description: str
    group: str
    params_schema: list[CommandParamField] | None = None


class VoiceLoopStatus(BaseModel):
    running: bool


class VoiceLoopSignalResult(BaseModel):
    accepted: bool


class AIBridgeStatus(BaseModel):
    active_provider: BrowserProviderName
    order: list[BrowserProviderName]
    last_reset_date: str
    limit_reached: dict[str, bool]
    logged_in: dict[str, bool] = {}


class UIVisibilityRequest(BaseModel):
    action: UIVisibilityAction | None = None


class ImageRequest(BaseModel):
    svg: str | None = None


class TextQueryRequest(BaseModel):
    text: str = Field(..., min_length=1)
    language: str | None = None


class VoiceQueryResponse(BaseModel):
    transcribed_text: str
    reply_text: str
    language: str
    audio_wav_base64: str | None = None
    status: CommandStatus | None = None
    token: str | None = None


class SpeakRequest(BaseModel):
    text: str = Field(..., min_length=1)
    language: str = "ru"
    speaker: str | None = None


class SpeakResponse(BaseModel):
    audio_wav_base64: str | None = None


class LanUrlResponse(BaseModel):
    url: str


class VoiceOption(BaseModel):
    speaker: str
    label: str
    gender: Literal["male", "female", "other"]


class VoiceOptionsResponse(BaseModel):
    voices: list[VoiceOption]
    selected: str


class SelectVoiceRequest(BaseModel):
    speaker: str = Field(..., min_length=1)


class RecordingStatus(str, Enum):
    UPLOADING = "uploading"
    PROCESSING = "processing"
    READY = "ready"
    ERROR = "error"


class TranscriptStatus(str, Enum):
    PENDING = "pending"
    TRANSCRIBING = "transcribing"
    DONE = "done"
    ERROR = "error"


class SummaryStatus(str, Enum):
    PENDING = "pending"
    GENERATING = "generating"
    DONE = "done"
    ERROR = "error"
    SKIPPED = "skipped"


class MeetingRecordingCreateRequest(BaseModel):
    context_label: str | None = None


class MeetingRecordingCreateResponse(BaseModel):
    id: int


class MeetingRecordingChunkResponse(BaseModel):
    size_bytes: int


class MeetingRecordingFinishRequest(BaseModel):
    mic_only: bool = False


class MeetingRecordingResponse(BaseModel):
    id: int
    created_at: str
    status: RecordingStatus
    error: str | None = None
    duration_seconds: float | None = None
    size_bytes: int
    mic_only: bool
    context_label: str | None = None
    transcript_status: TranscriptStatus
    transcript_progress: float
    transcript_error: str | None = None
    summary_status: SummaryStatus
    summary_error: str | None = None


class MeetingRecordingDeleteResponse(BaseModel):
    deleted: bool
    pending: bool = False


class MeetingTranscriptResponse(BaseModel):
    text: str


class MeetingSummaryResponse(BaseModel):
    text: str


class MessagingIncomingRequest(BaseModel):
    source: str
    sender_identifier: str
    sender_label: str
    text: str


class MessagingIncomingResponse(BaseModel):
    recorded: bool
    message_id: int | None = None


class MessagingOutboundItem(BaseModel):
    id: int
    source: str
    recipient_identifier: str
    text: str
    created_at: str


class MessagingOutboundAckRequest(BaseModel):
    status: str


class WordPressUploadResponse(BaseModel):
    job_id: str


class WordPressJobStatusResponse(BaseModel):
    job_id: str
    status: str
    message: str
    edit_url: str | None = None


class CustomCommandResponse(BaseModel):
    id: str
    trigger_phrase: str
    action_type: Literal["open_link", "play_audio", "open_media", "launch_app", "text_instruction"]
    action_payload: dict[str, str]
    created_at: str


class CustomCommandListResponse(BaseModel):
    commands: list[CustomCommandResponse]


class CustomCommandRunRequest(BaseModel):
    approved: bool = False
    language: str = "ru"


class BoardGameStartRequest(BaseModel):
    kind: str
    difficulty: str | None = None


class BoardGameMoveRequest(BaseModel):
    notation: str


class LegalMoveSquares(BaseModel):
    from_square: str
    to_square: str
    label: str


class BoardGameStateResponse(BaseModel):
    kind: BoardGameKind
    difficulty: BoardGameDifficulty | None
    board_svg: str
    legal_moves: list[str]
    legal_move_squares: list[LegalMoveSquares]
    is_over: bool
    is_check: bool
    result: str | None
    last_player_move: str | None = None
    last_engine_move: str | None = None
    last_engine_move_from: str | None = None
    last_engine_move_to: str | None = None
    mistake_message: str | None = None


class YouTubeApiKeyRequest(BaseModel):
    api_key: str = Field(..., min_length=1)


class YouTubeStatusResponse(BaseModel):
    key_configured: bool
    units_used: int
    daily_limit: int
    remaining_searches: int
    near_limit: bool
    exhausted: bool


class ApiKeyRequest(BaseModel):
    api_key: str = Field(..., min_length=1)


class GeminiKeyStatusResponse(BaseModel):
    key_configured: bool
    requests_used_today: int
    daily_limit: int


class ClaudeKeyStatusResponse(BaseModel):
    key_configured: bool


class SpotifyClientIdRequest(BaseModel):
    client_id: str = Field(..., min_length=1)


class SpotifyStatusResponse(BaseModel):
    client_id_configured: bool
    connected: bool
    redirect_uri: str


class SpotifyLoginResponse(BaseModel):
    authorize_url: str


class GeneratedImageResponse(BaseModel):
    id: int
    prompt: str
    source: str
    created_at: str


class TranscribeResponse(BaseModel):
    text: str


class GithubPatRequest(BaseModel):
    pat: str = Field(..., min_length=1)


class GithubStatusResponse(BaseModel):
    pat_configured: bool


class TelegramCredentialsRequest(BaseModel):
    api_id: int
    api_hash: str = Field(..., min_length=1)


class TelegramCredentialsStatusResponse(BaseModel):
    configured: bool


class TelegramAccountResponse(BaseModel):
    id: int
    label: str
    phone_number: str
    connected: bool


class TelegramLoginStartRequest(BaseModel):
    label: str = Field(..., min_length=1)
    phone_number: str = Field(..., min_length=1)


class TelegramLoginStartResponse(BaseModel):
    token: str


class TelegramLoginCodeRequest(BaseModel):
    token: str = Field(..., min_length=1)
    code: str = Field(..., min_length=1)


class TelegramLoginCodeResponse(BaseModel):
    needs_password: bool
    account: TelegramAccountResponse | None = None


class TelegramLoginPasswordRequest(BaseModel):
    token: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


class TelegramContactRequest(BaseModel):
    identifier: str = Field(..., min_length=1)
    note: str = ""


class TelegramContactResponse(BaseModel):
    id: int
    identifier: str
    note: str


class PendingMessageResponse(BaseModel):
    id: int
    source: str
    sender_label: str
    text: str
    received_at: str


class FitnessBioProfileResponse(BaseModel):
    sex: Literal["male", "female"] | None
    age: int | None
    height_cm: float | None
    weight_kg: float | None
    bmi: float | None
    bmi_category: str | None
    updated_at: str


class FitnessBioProfileUpdateRequest(BaseModel):
    sex: Literal["male", "female"] | None = None
    age: int | None = None
    height_cm: float | None = None
    weight_kg: float | None = None


class FitnessWeightHistoryEntryResponse(BaseModel):
    weight_kg: float
    recorded_at: str


class FitnessMeasurementResponse(BaseModel):
    id: int
    body_part: str
    value_cm: float
    recorded_at: str


class FitnessMeasurementCreateRequest(BaseModel):
    body_part: str = Field(..., min_length=1)
    value_cm: float


class FitnessGoalResponse(BaseModel):
    id: int
    goal_type: Literal["weight", "strength", "volume"]
    description: str
    target_value: float | None
    unit: str | None
    deadline: str | None
    created_at: str
    achieved_at: str | None


class FitnessGoalCreateRequest(BaseModel):
    goal_type: str
    description: str = Field(..., min_length=1)
    target_value: float | None = None
    unit: str | None = None
    deadline: str | None = None


class FitnessMealResponse(BaseModel):
    id: int
    description: str
    estimated_calories: float | None
    protein_g: float | None
    fat_g: float | None
    carbs_g: float | None
    confidence: Literal["high", "medium", "low"]
    source: Literal["photo", "text", "manual"]
    has_photo: bool
    logged_at: str


class FitnessMealTextRequest(BaseModel):
    description: str = Field(..., min_length=1)
    grams: float | None = None


class FitnessProgressPhotoResponse(BaseModel):
    id: int
    note: str | None
    taken_at: str


class FitnessChatRequest(BaseModel):
    text: str = Field(..., min_length=1)


class FitnessChatResponse(BaseModel):
    reply: str
