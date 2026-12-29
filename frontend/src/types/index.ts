import type { InterfaceLanguage } from "../i18n/types";
import type { Schema } from "../api/schema";
import type { PrompterDesktopAPI } from "../teleprompter/desktop";

export type AssistantState = Schema<"AssistantState">;
export type GestureCalibration = Schema<"GestureCalibrationState">;
export type StatusResponse = Schema<"StatusResponse">;
export type VoiceLoopSignalResult = Schema<"VoiceLoopSignalResult">;
export type ProviderName = AIBridgeStatus["active_provider"];
export type AIBridgeStatus = Schema<"AIBridgeStatus">;
export type UIVisibilityRequest = Schema<"UIVisibilityRequest">;
export type ImageRequest = Schema<"ImageRequest">;
export type CommandStatus = Schema<"CommandStatus">;
export type CommandResponse = Schema<"CommandResponse">;
export type CommandDescriptor = Schema<"CommandDescriptor">;
export type CommandParamField = Schema<"CommandParamField">;
export type CommandButtonDescriptor = Schema<"CommandButtonDescriptor">;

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

export type CustomCommandActionType = CustomCommand["action_type"];
export type CustomCommand = Schema<"CustomCommandResponse">;
export type VoiceQueryResponse = Schema<"VoiceQueryResponse">;
export type SpeakResponse = Schema<"SpeakResponse">;
export type DelayedTask = Schema<"DelayedTaskResponse">;
export type ConversationTurn = Schema<"ConversationTurnResponse">;
export type LanUrlResponse = Schema<"LanUrlResponse">;
export type YouTubeStatus = Schema<"YouTubeStatusResponse">;
export type GeminiKeyStatus = Schema<"GeminiKeyStatusResponse">;
export type ClaudeKeyStatus = Schema<"ClaudeKeyStatusResponse">;
export type SpotifyStatus = Schema<"SpotifyStatusResponse">;
export type GeneratedImage = Schema<"GeneratedImageResponse">;
export type GithubStatus = Schema<"GithubStatusResponse">;
export type TelegramCredentialsStatus = Schema<"TelegramCredentialsStatusResponse">;
export type TelegramAccount = Schema<"TelegramAccountResponse">;
export type TelegramLoginCodeResult = Schema<"TelegramLoginCodeResponse">;
export type TelegramContact = Schema<"TelegramContactResponse">;
export type PendingMessage = Schema<"PendingMessageResponse">;
export type VoiceOption = Schema<"VoiceOption">;
export type VoiceOptionsResponse = Schema<"VoiceOptionsResponse">;

export interface AssistantWindowAPI {
  backendBaseUrl: string;
  apiToken?: string;
  setRecordingActive?: (active: boolean) => void;
  pickExecutablePath?: () => Promise<string | null>;
  pickVideoPath?: () => Promise<string | null>;
  onWindowActiveChanged?: (callback: (active: boolean) => void) => () => void;
  getAutostart?: () => Promise<boolean>;
  setInterfaceLanguage?: (language: InterfaceLanguage) => void;
  setAutostart?: (enabled: boolean) => Promise<boolean>;
  teleprompter?: PrompterDesktopAPI;
}

export type MeetingRecordingStatus = Schema<"RecordingStatus">;
export type MeetingTranscriptStatus = Schema<"TranscriptStatus">;
export type MeetingSummaryStatus = Schema<"SummaryStatus">;
export type MeetingRecording = Schema<"MeetingRecordingResponse">;
export type BoardGameKind = BoardGameState["kind"];
export type BoardGameDifficulty = NonNullable<BoardGameState["difficulty"]>;
export type LegalMoveSquares = Schema<"LegalMoveSquares">;
export type BoardGameState = Schema<"BoardGameStateResponse">;
export type FitnessSex = NonNullable<FitnessBioProfile["sex"]>;
export type FitnessGoalType = FitnessGoal["goal_type"];
export type FitnessConfidence = FitnessMeal["confidence"];
export type FitnessMealSource = FitnessMeal["source"];
export type FitnessBioProfile = Schema<"FitnessBioProfileResponse">;
export type FitnessWeightHistoryEntry = Schema<"FitnessWeightHistoryEntryResponse">;
export type FitnessMeasurement = Schema<"FitnessMeasurementResponse">;
export type FitnessGoal = Schema<"FitnessGoalResponse">;
export type FitnessMeal = Schema<"FitnessMealResponse">;
export type FitnessProgressPhoto = Schema<"FitnessProgressPhotoResponse">;

declare global {
  interface Window {
    assistantAPI?: AssistantWindowAPI;
  }
}
