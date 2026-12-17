import {
  createMeetingRecording,
  finishMeetingRecording,
  getMeetingRecording,
  uploadMeetingRecordingChunk,
} from "../api/client";
import type { MeetingRecording } from "../types";
import type { MeetingCaptureSnapshot, MeetingCaptureState } from "./types";
import { t } from "../i18n";

const MAX_DURATION_MS = (2 * 3600 + 30 * 60) * 1000;
const DURATION_WARNING_LEAD_MS = 5 * 60 * 1000;
const CHUNK_TIMESLICE_MS = 5000;
const STATUS_POLL_INTERVAL_MS = 2000;

export class MicrophoneAccessError extends Error {}

interface MixResult {
  stream: MediaStream;
  micOnly: boolean;
  cleanup: () => void;
}

async function acquireMicStream(): Promise<MediaStream> {
  if (!navigator.mediaDevices?.getUserMedia) {
    throw new MicrophoneAccessError(t("Микрофон недоступен в этом окружении."));
  }
  try {
    return await navigator.mediaDevices.getUserMedia({ audio: true });
  } catch (error) {
    console.error("Failed to acquire the microphone stream:", error);
    throw new MicrophoneAccessError(t("Доступ к микрофону не предоставлен."));
  }
}

async function acquireSystemAudioStream(): Promise<MediaStream | null> {
  if (!navigator.mediaDevices?.getDisplayMedia) {
    return null;
  }
  try {
    const displayStream = await navigator.mediaDevices.getDisplayMedia({
      video: true,
      audio: true,
    });
    displayStream.getVideoTracks().forEach((track) => track.stop());
    const audioTracks = displayStream.getAudioTracks();
    if (audioTracks.length === 0) {
      return null;
    }
    return new MediaStream(audioTracks);
  } catch (error) {
    console.error("Failed to acquire system/meeting audio; falling back to mic-only:", error);
    return null;
  }
}

function mixStreams(micStream: MediaStream, systemStream: MediaStream | null): MixResult {
  const audioContext = new AudioContext();
  const destination = audioContext.createMediaStreamDestination();
  const compressor = audioContext.createDynamicsCompressor();
  compressor.connect(destination);

  const micGain = audioContext.createGain();
  micGain.gain.value = 1.0;
  audioContext.createMediaStreamSource(micStream).connect(micGain).connect(compressor);

  if (systemStream) {
    const systemGain = audioContext.createGain();
    systemGain.gain.value = 0.85;
    audioContext.createMediaStreamSource(systemStream).connect(systemGain).connect(compressor);
  }

  return {
    stream: destination.stream,
    micOnly: systemStream === null,
    cleanup: () => {
      void audioContext.close();
    },
  };
}

export class MeetingRecorderController {
  private state: MeetingCaptureState = "idle";
  private recordingId: number | null = null;
  private micStream: MediaStream | null = null;
  private systemStream: MediaStream | null = null;
  private mix: MixResult | null = null;
  private mediaRecorder: MediaRecorder | null = null;
  private uploadedBytes = 0;
  private micOnly = false;
  private audioSourceWarning: string | null = null;
  private durationWarning: string | null = null;
  private errorMessage: string | null = null;
  private startedAt = 0;
  private frozenElapsedMs = 0;
  private elapsedTimer: ReturnType<typeof setInterval> | null = null;
  private statusPollTimer: ReturnType<typeof setInterval> | null = null;
  private uploadQueue: Promise<void> = Promise.resolve();

  constructor(private readonly onSnapshot?: (snapshot: MeetingCaptureSnapshot) => void) {}

  getSnapshot(): MeetingCaptureSnapshot {
    return {
      state: this.state,
      recordingId: this.recordingId,
      elapsedMs: this.state === "recording" ? Date.now() - this.startedAt : this.frozenElapsedMs,
      micOnly: this.micOnly,
      uploadedBytes: this.uploadedBytes,
      audioSourceWarning: this.audioSourceWarning,
      durationWarning: this.durationWarning,
      error: this.errorMessage,
    };
  }

  async start(contextLabel?: string | null): Promise<void> {
    if (this.state !== "idle" && this.state !== "done" && this.state !== "error") {
      return;
    }
    this.errorMessage = null;
    this.audioSourceWarning = null;
    this.durationWarning = null;
    this.uploadedBytes = 0;
    this.frozenElapsedMs = 0;
    this.setState("requesting");

    let micStream: MediaStream;
    try {
      micStream = await acquireMicStream();
    } catch (error) {
      this.errorMessage =
        error instanceof MicrophoneAccessError
          ? error.message
          : t("Не удалось получить доступ к микрофону.");
      this.setState("error");
      return;
    }
    this.micStream = micStream;

    const systemStream = await acquireSystemAudioStream();
    this.systemStream = systemStream;
    if (!systemStream) {
      this.audioSourceWarning =
        t("Не удалось захватить звук встречи — запись продолжится только с микрофона.");
    }

    let recordingId: number;
    try {
      recordingId = await createMeetingRecording(contextLabel);
    } catch (error) {
      console.error("Failed to create a meeting recording:", error);
      this.errorMessage = t("Нет связи с ядром ассистента — не удалось начать запись.");
      this.cleanupStreams();
      this.setState("error");
      return;
    }
    this.recordingId = recordingId;

    this.mix = mixStreams(micStream, systemStream);
    this.micOnly = this.mix.micOnly;

    const recorder = new MediaRecorder(this.mix.stream);
    this.mediaRecorder = recorder;

    recorder.ondataavailable = (event) => {
      if (event.data.size > 0) {
        this.enqueueChunkUpload(event.data);
      }
    };
    recorder.onstop = () => {
      void this.handleRecorderStopped();
    };

    recorder.start(CHUNK_TIMESLICE_MS);
    this.startedAt = Date.now();
    this.setState("recording");
    this.startElapsedTimer();
  }

  async stop(): Promise<void> {
    if (this.state !== "recording") {
      return;
    }
    this.frozenElapsedMs = Date.now() - this.startedAt;
    this.stopElapsedTimer();
    this.setState("stopping");
    this.mediaRecorder?.stop();
  }

  dispose(): void {
    this.stopElapsedTimer();
    this.stopStatusPolling();
    if (this.mediaRecorder && this.mediaRecorder.state !== "inactive") {
      this.mediaRecorder.onstop = null;
      this.mediaRecorder.stop();
    }
    this.cleanupStreams();
  }

  private enqueueChunkUpload(chunk: Blob): void {
    if (this.recordingId === null) {
      return;
    }
    const recordingId = this.recordingId;
    this.uploadQueue = this.uploadQueue
      .then(() => uploadMeetingRecordingChunk(recordingId, chunk))
      .then((sizeBytes) => {
        this.uploadedBytes = sizeBytes;
        this.emit();
      })
      .catch((error: unknown) => {
        console.error("Meeting recording chunk upload failed:", error);
        this.errorMessage = t("Не удалось передать часть записи на сервер.");
        this.forceStopIntoError();
      });
  }

  private startElapsedTimer(): void {
    this.elapsedTimer = setInterval(() => {
      const elapsed = Date.now() - this.startedAt;
      if (elapsed >= MAX_DURATION_MS) {
        void this.stop();
        return;
      }
      if (elapsed >= MAX_DURATION_MS - DURATION_WARNING_LEAD_MS) {
        this.durationWarning = t("До достижения максимальной длительности записи осталось 5 минут.");
      }
      this.emit();
    }, 1000);
  }

  private stopElapsedTimer(): void {
    if (this.elapsedTimer !== null) {
      clearInterval(this.elapsedTimer);
      this.elapsedTimer = null;
    }
  }

  private async handleRecorderStopped(): Promise<void> {
    this.cleanupStreams();
    try {
      await this.uploadQueue;
    } catch {
    }
    if (this.state === "error") {
      return;
    }
    if (this.recordingId === null) {
      this.errorMessage = t("Внутренняя ошибка: у записи нет идентификатора.");
      this.setState("error");
      return;
    }

    this.setState("processing");
    try {
      await finishMeetingRecording(this.recordingId, this.micOnly);
    } catch (error) {
      console.error("Failed to finish a meeting recording:", error);
      this.errorMessage = t("Не удалось завершить запись на сервере.");
      this.setState("error");
      return;
    }
    this.pollUntilFinished(this.recordingId);
  }

  private pollUntilFinished(recordingId: number): void {
    this.statusPollTimer = setInterval(() => {
      void (async () => {
        let recording: MeetingRecording;
        try {
          recording = await getMeetingRecording(recordingId);
        } catch {
          return;
        }
        if (recording.status === "ready") {
          this.stopStatusPolling();
          this.setState("done");
        } else if (recording.status === "error") {
          this.stopStatusPolling();
          this.errorMessage = recording.error ?? t("Не удалось обработать запись.");
          this.setState("error");
        }
      })();
    }, STATUS_POLL_INTERVAL_MS);
  }

  private stopStatusPolling(): void {
    if (this.statusPollTimer !== null) {
      clearInterval(this.statusPollTimer);
      this.statusPollTimer = null;
    }
  }

  private cleanupStreams(): void {
    this.mix?.cleanup();
    this.mix = null;
    this.micStream?.getTracks().forEach((track) => track.stop());
    this.micStream = null;
    this.systemStream?.getTracks().forEach((track) => track.stop());
    this.systemStream = null;
    this.mediaRecorder = null;
  }

  private forceStopIntoError(): void {
    if (this.state === "recording") {
      this.frozenElapsedMs = Date.now() - this.startedAt;
    }
    this.stopElapsedTimer();
    this.stopStatusPolling();
    if (this.mediaRecorder && this.mediaRecorder.state !== "inactive") {
      this.mediaRecorder.onstop = null;
      this.mediaRecorder.stop();
    }
    this.cleanupStreams();
    this.setState("error");
  }

  private setState(state: MeetingCaptureState): void {
    this.state = state;
    this.emit();
    const active = state === "recording" || state === "stopping";
    window.assistantAPI?.setRecordingActive?.(active);
  }

  private emit(): void {
    this.onSnapshot?.(this.getSnapshot());
  }
}
