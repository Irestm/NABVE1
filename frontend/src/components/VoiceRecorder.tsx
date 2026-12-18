import { useEffect, useRef, useState } from "react";
import { confirmCommand, pauseVoiceLoop, sendVoiceConfirmation, sendVoiceQuery, speak, triggerVoiceLoop } from "../api/client";
import { isElectron } from "../platform/electronAdapter";
import type { AssistantState, VoiceQueryResponse } from "../types";
import { phrase, t, useInterfaceLanguage } from "../i18n";

interface VoiceRecorderProps {
  onRecordingChange?: (recording: boolean) => void;
  onSpeakingChange?: (speaking: boolean) => void;
  assistantState: AssistantState;
  detail: string;
}

export function VoiceRecorder(props: VoiceRecorderProps): JSX.Element {
  return isElectron() ? <ElectronVoiceRecorder {...props} /> : <BrowserVoiceRecorder {...props} />;
}

const ELECTRON_ACTIVE_STATES: ReadonlySet<AssistantState> = new Set([
  "listening",
  "processing",
  "thinking",
  "speaking",
]);

function ElectronVoiceRecorder({ assistantState, detail }: VoiceRecorderProps): JSX.Element {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const conversationActive = ELECTRON_ACTIVE_STATES.has(assistantState);

  async function handleClick(): Promise<void> {
    setBusy(true);
    setError("");
    try {
      const result = conversationActive ? await pauseVoiceLoop() : await triggerVoiceLoop();
      if (!result.accepted) {
        setError(t("Голосовой цикл ассистента сейчас не запущен."));
      }
    } catch (error) {
      console.error("Failed to signal the voice loop:", error);
      setError(t("Нет связи с ядром ассистента."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="section voice-recorder">
      <h3>{t("Голосовой ввод")}</h3>

      <div className="row">
        <button className={conversationActive ? "danger" : ""} disabled={busy} onClick={() => void handleClick()}>
          {conversationActive ? t("Завершить разговор") : t("Начать разговор")}
        </button>
      </div>

      {conversationActive && detail && <p className="status-detail">{detail}</p>}
      {error && <p className="status-error">{error}</p>}
    </div>
  );
}


const SILENCE_RMS_THRESHOLD = 0.02;
const SILENCE_DURATION_MS = 1200;
const MAX_RECORDING_MS = 30000;
const CONFIRM_MAX_SPEECH_MS = 2500;
const CONFIRM_SILENCE_MS = 800;

const FILLER_PHRASES = [phrase("Секунду, обрабатываю…"), phrase("Сейчас посмотрю…"), phrase("Одну минуту…"), phrase("Думаю…")];

export const VOICE_LANGUAGE_STORAGE_KEY = "voiceLanguage";

export function readStoredVoiceLanguage(): string | null {
  try {
    return window.localStorage.getItem(VOICE_LANGUAGE_STORAGE_KEY) ?? "ru";
  } catch (error) {
    console.error("Failed to read the stored voice language from localStorage:", error);
    return "ru";
  }
}

function rms(data: Uint8Array): number {
  let sumSquares = 0;
  for (let i = 0; i < data.length; i += 1) {
    const normalized = (data[i] - 128) / 128;
    sumSquares += normalized * normalized;
  }
  return Math.sqrt(sumSquares / data.length);
}

function BrowserVoiceRecorder({ onRecordingChange, onSpeakingChange }: VoiceRecorderProps): JSX.Element {
  const [active, setActive] = useState(false);
  const [recording, setRecording] = useState(false);
  const [busy, setBusy] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [micLevel, setMicLevel] = useState(0);
  const [result, setResult] = useState<VoiceQueryResponse | null>(null);
  const [error, setError] = useState<string>("");
  const [note, setNote] = useState<string>("");

  const activeRef = useRef(false);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const inputContextRef = useRef<AudioContext | null>(null);
  const silenceWatcherRef = useRef<number | null>(null);
  const currentAudioRef = useRef<HTMLAudioElement | null>(null);
  const hadSpeechRef = useRef(false);
  const pendingConfirmTokenRef = useRef<string | null>(null);
  const language = useInterfaceLanguage();
  const fillerCacheRef = useRef<string[]>([]);
  const fillerAudioRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const clips = await Promise.all(FILLER_PHRASES.map((filler) => speak(t(filler), language)));
        if (!cancelled) {
          fillerCacheRef.current = clips
            .map((clip) => clip.audio_wav_base64)
            .filter((base64): base64 is string => Boolean(base64));
        }
      } catch (error) {
        console.error("Failed to pre-synthesize filler phrases:", error);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [language]);

  useEffect(() => {
    onRecordingChange?.(recording);
  }, [recording, onRecordingChange]);

  useEffect(() => {
    onSpeakingChange?.(speaking);
  }, [speaking, onSpeakingChange]);

  useEffect(() => {
    return () => {
      activeRef.current = false;
      stopSilenceWatcher();
      stopPlayback();
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
        mediaRecorderRef.current.stop();
      }
      releaseStream();
    };
  }, []);

  function stopSilenceWatcher(): void {
    if (silenceWatcherRef.current !== null) {
      window.clearInterval(silenceWatcherRef.current);
      silenceWatcherRef.current = null;
    }
    void inputContextRef.current?.close();
    inputContextRef.current = null;
    setMicLevel(0);
  }

  function startSilenceWatcher(stream: MediaStream): void {
    const audioContext = new AudioContext();
    const source = audioContext.createMediaStreamSource(stream);
    const analyser = audioContext.createAnalyser();
    analyser.fftSize = 512;
    source.connect(analyser);
    inputContextRef.current = audioContext;

    const data = new Uint8Array(analyser.fftSize);
    let hasSpoken = false;
    let firstVoiceAt = 0;
    let lastVoiceAt = Date.now();
    const startedAt = Date.now();
    const confirming = pendingConfirmTokenRef.current !== null;
    const silenceLimit = confirming ? CONFIRM_SILENCE_MS : SILENCE_DURATION_MS;
    hadSpeechRef.current = false;

    silenceWatcherRef.current = window.setInterval(() => {
      analyser.getByteTimeDomainData(data);
      const level = rms(data);
      setMicLevel(level);
      const now = Date.now();

      if (level > SILENCE_RMS_THRESHOLD) {
        if (!hasSpoken) {
          firstVoiceAt = now;
        }
        hasSpoken = true;
        hadSpeechRef.current = true;
        lastVoiceAt = now;
      }

      if (confirming && hasSpoken && now - firstVoiceAt > CONFIRM_MAX_SPEECH_MS) {
        stopSilenceWatcher();
        mediaRecorderRef.current?.stop();
      } else if (hasSpoken && now - lastVoiceAt > silenceLimit) {
        stopSilenceWatcher();
        mediaRecorderRef.current?.stop();
      } else if (now - startedAt > MAX_RECORDING_MS) {
        stopSilenceWatcher();
        mediaRecorderRef.current?.stop();
      }
    }, 100);
  }

  function stopFiller(): void {
    if (fillerAudioRef.current) {
      fillerAudioRef.current.onended = null;
      fillerAudioRef.current.pause();
      fillerAudioRef.current = null;
    }
  }

  function playFiller(): void {
    const clips = fillerCacheRef.current;
    if (clips.length === 0) {
      return;
    }
    const base64 = clips[Math.floor(Math.random() * clips.length)];
    const audio = new Audio(`data:audio/wav;base64,${base64}`);
    fillerAudioRef.current = audio;
    audio.onended = () => {
      if (fillerAudioRef.current === audio) {
        fillerAudioRef.current = null;
      }
    };
    void audio.play();
  }

  function stopPlayback(): void {
    if (currentAudioRef.current) {
      currentAudioRef.current.onended = null;
      currentAudioRef.current.pause();
      currentAudioRef.current = null;
    }
    setSpeaking(false);
  }

  function playReply(base64: string): void {
    stopFiller();
    stopPlayback();
    const audio = new Audio(`data:audio/wav;base64,${base64}`);
    currentAudioRef.current = audio;
    audio.onended = () => {
      stopPlayback();
      if (activeRef.current) {
        void startTurn();
      }
    };
    setSpeaking(true);
    void audio.play();
  }

  function releaseStream(): void {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
  }

  async function ensureStream(): Promise<MediaStream | null> {
    if (streamRef.current) {
      return streamRef.current;
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      setError(t("Микрофон недоступен в этом браузере."));
      return null;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      return stream;
    } catch (error) {
      console.error("Failed to acquire the microphone stream:", error);
      setError(t("Не удалось получить доступ к микрофону."));
      return null;
    }
  }

  async function startTurn(): Promise<void> {
    if (!activeRef.current) {
      return;
    }
    setError("");
    const stream = await ensureStream();
    if (!stream) {
      endConversation();
      return;
    }
    if (!activeRef.current) {
      return;
    }
    const recorder = new MediaRecorder(stream);
    chunksRef.current = [];
    recorder.ondataavailable = (event) => {
      if (event.data.size > 0) {
        chunksRef.current.push(event.data);
      }
    };
    recorder.onstop = () => {
      stopSilenceWatcher();
      setRecording(false);
      if (!activeRef.current) {
        return;
      }
      if (!hadSpeechRef.current) {
        pauseForSilence();
        return;
      }
      void handleRecordingComplete(new Blob(chunksRef.current, { type: recorder.mimeType }));
    };
    mediaRecorderRef.current = recorder;
    recorder.start();
    setRecording(true);
    startSilenceWatcher(stream);
  }

  function startConversation(): void {
    setError("");
    setNote("");
    setResult(null);
    pendingConfirmTokenRef.current = null;
    activeRef.current = true;
    setActive(true);
    void startTurn();
  }

  function endConversation(): void {
    activeRef.current = false;
    setActive(false);
    pendingConfirmTokenRef.current = null;
    stopSilenceWatcher();
    stopPlayback();
    stopFiller();
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
    }
    releaseStream();
    setRecording(false);
  }

  function pauseForSilence(): void {
    activeRef.current = false;
    setActive(false);
    releaseStream();
    setNote(t("Не услышал речь — разговор на паузе."));
  }

  async function handleRecordingComplete(blob: Blob): Promise<void> {
    setBusy(true);
    setError("");
    setNote("");
    playFiller();
    const pendingToken = pendingConfirmTokenRef.current;
    try {
      const voiceLanguage = readStoredVoiceLanguage();
      const response = pendingToken
        ? await sendVoiceConfirmation(blob, pendingToken, "confirm.webm", voiceLanguage)
        : await sendVoiceQuery(blob, "query.webm", voiceLanguage);
      pendingConfirmTokenRef.current =
        response.status === "confirmation_required" && response.token ? response.token : null;
      setResult(response);
      if (response.audio_wav_base64) {
        playReply(response.audio_wav_base64);
      } else if (activeRef.current) {
        stopFiller();
        void startTurn();
      }
    } catch (error) {
      console.error("Failed to process a voice turn:", error);
      stopFiller();
      setError(t("Нет связи с ядром ассистента."));
      endConversation();
    } finally {
      setBusy(false);
    }
  }

  async function handleConfirm(approved: boolean): Promise<void> {
    if (!result?.token) {
      return;
    }
    pendingConfirmTokenRef.current = null;
    setBusy(true);
    try {
      const response = await confirmCommand(result.token, approved);
      setResult({ ...result, reply_text: response.message, status: response.status, token: response.token });
      pendingConfirmTokenRef.current =
        response.status === "confirmation_required" && response.token ? response.token : null;
      const spoken = await speak(response.message, result.language);
      if (spoken.audio_wav_base64) {
        playReply(spoken.audio_wav_base64);
      }
    } catch (error) {
      console.error("Failed to confirm a pending voice command:", error);
      setError(t("Нет связи с ядром ассистента."));
    } finally {
      setBusy(false);
    }
  }

  const meterFraction = Math.min(1, Math.sqrt(micLevel) * 2.2);

  return (
    <div className="section voice-recorder">
      <h3>{t("Голосовой ввод")}</h3>

      {recording && (
        <div className="voice-level" aria-hidden="true">
          <div className="voice-level__ring" style={{ transform: `scale(${1 + meterFraction * 1.6})` }} />
          <div className="voice-level__core" style={{ transform: `scale(${1 + meterFraction * 0.9})` }} />
        </div>
      )}

      <div className="row">
        <button className={active ? "danger" : ""} onClick={() => (active ? endConversation() : startConversation())}>
          {active ? t("Завершить разговор") : t("Начать разговор")}
        </button>
      </div>

      {recording && <p className="status-detail">{t("Слушаю — отправлю, как только вы замолчите")}</p>}
      {busy && <p className="status-detail">{t("Обрабатываю…")}</p>}
      {speaking && <p className="status-detail">{t("Ассистент отвечает…")}</p>}
      {note && <p className="status-detail">{note}</p>}

      {error && <p className="status-error">{error}</p>}
      {result && (
        <div className="voice-result">
          {result.transcribed_text && <p className="voice-transcript">«{result.transcribed_text}»</p>}
          <p className="last-message">{result.reply_text}</p>
          {result.status === "confirmation_required" && result.token && (
            <div className="row">
              <button className="danger" disabled={busy} onClick={() => void handleConfirm(true)}>
                {t("Подтвердить")}
              </button>
              <button disabled={busy} onClick={() => void handleConfirm(false)}>
                {t("Отмена")}
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
