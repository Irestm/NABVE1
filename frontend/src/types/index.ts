export type AssistantState =
  | "idle"
  | "background_listening"
  | "listening"
  | "processing"
  | "thinking"
  | "speaking"
  | "error"
  | "paused"
  | "onboarding"
  | "critical_reminder"
  | "discussion";

export interface GestureCalibration {
  phase_index: number;
  total_phases: number;
  label: string;
  instruction: string;
  reps_done: number;
  reps_target: number;
  done: boolean;
  phase_key: "steady" | "corners" | "click" | "done";
}

export interface StatusResponse {
  state: AssistantState;
  detail: string;
  active_module_context: string | null;
  gesture_mode_active: boolean;
  gesture_calibration?: GestureCalibration | null;
}

export interface VoiceLoopSignalResult {
  accepted: boolean;
}

export type ProviderName = "gemini" | "chatgpt" | "deepseek" | "grok";

export interface AIBridgeStatus {
  active_provider: ProviderName;
  order: ProviderName[];
  last_reset_date: string;
  limit_reached: Record<string, boolean>;
  logged_in: Record<string, boolean>;
}

export interface UIVisibilityRequest {
  action: "show" | "hide" | null;
}

export interface ImageRequest {
  svg: string | null;
}

export type CommandStatus = "executed" | "confirmation_required" | "cancelled" | "failed";

export interface CommandResponse {
  status: CommandStatus;
  command: string;
  message: string;
  token: string | null;
  result: Record<string, unknown> | null;
}

export interface CommandDescriptor {
  name: string;
  dangerous: boolean;
  description: string;
}

export interface CommandParamField {
  name: string;
  type: "number" | "text" | "select";
  label: string;
  min: number | null;
  max: number | null;
  options: string[] | null;
  optional: boolean;
}

export interface CommandButtonDescriptor {
  name: string;
  label: string;
  icon: string;
  dangerous: boolean;
  description: string;
  group: string;
  params_schema: CommandParamField[] | null;
}

export interface CommunicationStyle {
  key: string;
  label: string;
  prosody_rate: number;
}

export type RecurrenceRule = "none" | "daily" | "weekly" | "monthly" | "yearly";

export interface CalendarEvent {
  id: number;
  title: string;
  event_time: string;
  remind_before_minutes: number;
  notified: boolean;
  color: string | null;
  category: string | null;
  recurrence: RecurrenceRule;
  critical?: boolean;
}

export interface PluginSuggestion {
  id: number;
  description: string;
  message: string;
  status: string;
  plugin_name: string | null;
  safety_flags: string[];
  requires_manual_review: boolean;
  created_at: string;
  last_seen: string;
}

export type CustomCommandActionType = "open_link" | "play_audio" | "open_media" | "launch_app" | "text_instruction";

export interface CustomCommand {
  id: string;
  trigger_phrase: string;
  action_type: CustomCommandActionType;
  action_payload: Record<string, string>;
  created_at: string;
}

export interface VoiceQueryResponse {
  transcribed_text: string;
  reply_text: string;
  language: string;
  audio_wav_base64: string | null;
  status: CommandStatus | null;
  token: string | null;
}

export interface SpeakResponse {
  audio_wav_base64: string | null;
}

export interface DelayedTask {
  id: number;
  original_text: string;
  command_name: string;
  run_at: string;
}

export interface ConversationTurn {
  timestamp: string;
  role: "user" | "assistant";
  text: string;
  source: "voice" | "text";
}

export interface LanUrlResponse {
  url: string;
}

export interface YouTubeStatus {
  key_configured: boolean;
  units_used: number;
  daily_limit: number;
  remaining_searches: number;
  near_limit: boolean;
  exhausted: boolean;
}

export interface GeminiKeyStatus {
  key_configured: boolean;
  requests_used_today: number;
  daily_limit: number;
}

export interface ClaudeKeyStatus {
  key_configured: boolean;
}

export interface SpotifyStatus {
  client_id_configured: boolean;
  connected: boolean;
  redirect_uri: string;
}

export interface GeneratedImage {
  id: number;
  prompt: string;
  source: string;
  created_at: string;
}

export interface GithubStatus {
  pat_configured: boolean;
}

export interface TelegramCredentialsStatus {
  configured: boolean;
}

export interface TelegramAccount {
  id: number;
  label: string;
  phone_number: string;
  connected: boolean;
}

export interface TelegramLoginCodeResult {
  needs_password: boolean;
  account: TelegramAccount | null;
}

export interface TelegramContact {
  id: number;
  identifier: string;
  note: string;
}

export interface PendingMessage {
  id: number;
  source: string;
  sender_label: string;
  text: string;
  received_at: string;
}

export interface VoiceOption {
  speaker: string;
  label: string;
  gender: "male" | "female";
}

export interface VoiceOptionsResponse {
  voices: VoiceOption[];
  selected: string;
}

export interface AssistantWindowAPI {
  backendBaseUrl: string;
  apiToken?: string;
  setRecordingActive?: (active: boolean) => void;
  pickExecutablePath?: () => Promise<string | null>;
  pickVideoPath?: () => Promise<string | null>;
  onWindowActiveChanged?: (callback: (active: boolean) => void) => () => void;
  getAutostart?: () => Promise<boolean>;
  setAutostart?: (enabled: boolean) => Promise<boolean>;
}

export type MeetingRecordingStatus = "uploading" | "processing" | "ready" | "error";
export type MeetingTranscriptStatus = "pending" | "transcribing" | "done" | "error";
export type MeetingSummaryStatus = "pending" | "generating" | "done" | "error" | "skipped";

export interface MeetingRecording {
  id: number;
  created_at: string;
  status: MeetingRecordingStatus;
  error: string | null;
  duration_seconds: number | null;
  size_bytes: number;
  mic_only: boolean;
  context_label: string | null;
  transcript_status: MeetingTranscriptStatus;
  transcript_progress: number;
  transcript_error: string | null;
  summary_status: MeetingSummaryStatus;
  summary_error: string | null;
}

export type BoardGameKind = "chess" | "checkers";

export type BoardGameDifficulty =
  | "very_easy"
  | "easy"
  | "easy_plus"
  | "medium"
  | "medium_plus"
  | "hard"
  | "hard_plus"
  | "very_hard"
  | "very_hard_plus"
  | "impossible";

export interface LegalMoveSquares {
  from_square: string;
  to_square: string;
  label: string;
}

export interface BoardGameState {
  kind: BoardGameKind;
  difficulty: BoardGameDifficulty | null;
  board_svg: string;
  legal_moves: string[];
  legal_move_squares: LegalMoveSquares[];
  is_over: boolean;
  is_check: boolean;
  result: string | null;
  last_player_move: string | null;
  last_engine_move: string | null;
  last_engine_move_from: string | null;
  last_engine_move_to: string | null;
  mistake_message: string | null;
}

export type FitnessSex = "male" | "female";
export type FitnessGoalType = "weight" | "strength" | "volume";
export type FitnessConfidence = "high" | "medium" | "low";
export type FitnessMealSource = "photo" | "text" | "manual";

export interface FitnessBioProfile {
  sex: FitnessSex | null;
  age: number | null;
  height_cm: number | null;
  weight_kg: number | null;
  bmi: number | null;
  bmi_category: string | null;
  updated_at: string;
}

export interface FitnessWeightHistoryEntry {
  weight_kg: number;
  recorded_at: string;
}

export interface FitnessMeasurement {
  id: number;
  body_part: string;
  value_cm: number;
  recorded_at: string;
}

export interface FitnessGoal {
  id: number;
  goal_type: FitnessGoalType;
  description: string;
  target_value: number | null;
  unit: string | null;
  deadline: string | null;
  created_at: string;
  achieved_at: string | null;
}

export interface FitnessMeal {
  id: number;
  description: string;
  estimated_calories: number | null;
  protein_g: number | null;
  fat_g: number | null;
  carbs_g: number | null;
  confidence: FitnessConfidence;
  source: FitnessMealSource;
  has_photo: boolean;
  logged_at: string;
}

export interface FitnessProgressPhoto {
  id: number;
  note: string | null;
  taken_at: string;
}

declare global {
  interface Window {
    assistantAPI?: AssistantWindowAPI;
  }
}
