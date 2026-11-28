export type MeetingCaptureState =
  | "idle"
  | "requesting"
  | "recording"
  | "stopping"
  | "processing"
  | "done"
  | "error";

export interface MeetingCaptureSnapshot {
  state: MeetingCaptureState;
  recordingId: number | null;
  elapsedMs: number;
  micOnly: boolean;
  uploadedBytes: number;
  audioSourceWarning: string | null;
  durationWarning: string | null;
  error: string | null;
}
