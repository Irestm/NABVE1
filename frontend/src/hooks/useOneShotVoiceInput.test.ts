import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useOneShotVoiceInput } from "./useOneShotVoiceInput";

const mocks = vi.hoisted(() => ({
  transcribe: vi.fn(async (audio: Blob, filename?: string, language?: string | null): Promise<string> => {
    void audio;
    void filename;
    void language;
    return "";
  }),
}));

vi.mock("../api/client", () => ({ transcribeAudio: mocks.transcribe }));

let level: number = 0;
let recorders: FakeMediaRecorder[] = [];
let contexts: FakeAudioContext[] = [];
let recorderChunk: Blob = new Blob(["audio"]);
let track: { stop: ReturnType<typeof vi.fn> };

class FakeMediaRecorder {
  state: "inactive" | "recording" = "inactive";
  ondataavailable: ((event: { data: Blob }) => void) | null = null;
  onstop: (() => void) | null = null;
  readonly stream: MediaStream;

  constructor(stream: MediaStream) {
    this.stream = stream;
    recorders.push(this);
  }

  start(): void {
    this.state = "recording";
  }

  stop(): void {
    this.state = "inactive";
    this.ondataavailable?.({ data: recorderChunk });
    this.onstop?.();
  }
}

class FakeAudioContext {
  readonly close = vi.fn(async () => undefined);

  constructor() {
    contexts.push(this);
  }

  createMediaStreamSource(): { connect: () => void } {
    return { connect: () => undefined };
  }

  createAnalyser(): { fftSize: number; getByteTimeDomainData: (data: Uint8Array) => void } {
    return {
      fftSize: 2048,
      getByteTimeDomainData: (data: Uint8Array) => {
        for (let index = 0; index < data.length; index += 1) {
          data[index] = index % 2 === 0 ? 128 + level : 128 - level;
        }
      },
    };
  }
}

let getUserMedia: ReturnType<typeof vi.fn>;

beforeEach(() => {
  vi.useFakeTimers();
  level = 0;
  recorders = [];
  contexts = [];
  recorderChunk = new Blob(["audio"]);
  track = { stop: vi.fn() };
  mocks.transcribe.mockReset();
  mocks.transcribe.mockResolvedValue("");
  getUserMedia = vi.fn(async () => ({ getTracks: () => [track] }) as unknown as MediaStream);
  Object.defineProperty(navigator, "mediaDevices", { configurable: true, value: { getUserMedia } });
  vi.stubGlobal("MediaRecorder", FakeMediaRecorder);
  vi.stubGlobal("AudioContext", FakeAudioContext);
  vi.spyOn(console, "error").mockImplementation(() => undefined);
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

async function startRecording(onResult: (text: string) => void, language?: string | null) {
  const hook = renderHook(() => useOneShotVoiceInput(onResult, language));
  await act(async () => {
    hook.result.current.start();
    await vi.advanceTimersByTimeAsync(0);
  });
  return hook;
}

describe("useOneShotVoiceInput", () => {
  it("пишет до паузы после речи и отдаёт распознанный текст", async () => {
    mocks.transcribe.mockResolvedValue("  открой почту ");
    const onResult = vi.fn();
    const hook = await startRecording(onResult, "ru");
    expect(hook.result.current.recording).toBe(true);
    expect(getUserMedia).toHaveBeenCalledWith({ audio: true });
    level = 60;
    await act(async () => {
      await vi.advanceTimersByTimeAsync(500);
    });
    expect(recorders[0]?.state).toBe("recording");
    level = 0;
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1300);
    });
    expect(recorders[0]?.state).toBe("inactive");
    expect(hook.result.current.recording).toBe(false);
    expect(mocks.transcribe).toHaveBeenCalledTimes(1);
    const [blob, filename, language] = mocks.transcribe.mock.calls[0] ?? [];
    expect(blob?.type).toBe("audio/webm");
    expect(filename).toBe("input.webm");
    expect(language).toBe("ru");
    expect(onResult).toHaveBeenCalledWith("открой почту");
    expect(track.stop).toHaveBeenCalled();
    expect(contexts[0]?.close).toHaveBeenCalled();
  });

  it("тишина без речи не останавливает запись до максимума в 15 с", async () => {
    const hook = await startRecording(vi.fn());
    await act(async () => {
      await vi.advanceTimersByTimeAsync(14000);
    });
    expect(recorders[0]?.state).toBe("recording");
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1100);
    });
    expect(recorders[0]?.state).toBe("inactive");
    expect(hook.result.current.recording).toBe(false);
  });

  it("пустой текст не передаётся", async () => {
    mocks.transcribe.mockResolvedValue("   ");
    const onResult = vi.fn();
    await startRecording(onResult);
    level = 60;
    await act(async () => {
      await vi.advanceTimersByTimeAsync(200);
    });
    level = 0;
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1500);
    });
    expect(mocks.transcribe).toHaveBeenCalled();
    expect(onResult).not.toHaveBeenCalled();
  });

  it("пустую запись не отправляет на распознавание", async () => {
    recorderChunk = new Blob([]);
    await startRecording(vi.fn());
    await act(async () => {
      await vi.advanceTimersByTimeAsync(15100);
    });
    expect(mocks.transcribe).not.toHaveBeenCalled();
  });

  it("сообщает об ошибке распознавания", async () => {
    mocks.transcribe.mockRejectedValue(new Error("500"));
    const hook = await startRecording(vi.fn());
    await act(async () => {
      await vi.advanceTimersByTimeAsync(15100);
    });
    expect(hook.result.current.error).toBe("Не удалось распознать речь.");
  });

  it("сообщает об отказе в доступе к микрофону", async () => {
    getUserMedia.mockRejectedValueOnce(new DOMException("denied", "NotAllowedError"));
    const hook = await startRecording(vi.fn());
    expect(hook.result.current.recording).toBe(false);
    expect(hook.result.current.error).toBe("Не удалось получить доступ к микрофону.");
    expect(recorders).toHaveLength(0);
  });

  it("размонтирование во время записи освобождает микрофон и не вызывает колбэки", async () => {
    mocks.transcribe.mockResolvedValue("текст");
    const onResult = vi.fn();
    const hook = await startRecording(onResult);
    const clearInterval = vi.spyOn(window, "clearInterval");
    hook.unmount();
    expect(track.stop).toHaveBeenCalled();
    expect(contexts[0]?.close).toHaveBeenCalled();
    expect(clearInterval).toHaveBeenCalled();
    expect(recorders[0]?.state).toBe("inactive");
    await vi.advanceTimersByTimeAsync(16000);
    expect(mocks.transcribe).not.toHaveBeenCalled();
    expect(onResult).not.toHaveBeenCalled();
  });

  it("размонтирование до получения доступа к микрофону сразу его освобождает", async () => {
    let resolveStream: (stream: MediaStream) => void = () => undefined;
    getUserMedia.mockImplementationOnce(
      () => new Promise<MediaStream>((resolve) => {
        resolveStream = resolve;
      }),
    );
    const hook = renderHook(() => useOneShotVoiceInput(vi.fn()));
    act(() => {
      hook.result.current.start();
    });
    hook.unmount();
    await act(async () => {
      resolveStream({ getTracks: () => [track] } as unknown as MediaStream);
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(track.stop).toHaveBeenCalled();
    expect(recorders).toHaveLength(0);
    expect(contexts).toHaveLength(0);
  });

  it("новый старт сбрасывает прошлую ошибку", async () => {
    getUserMedia.mockRejectedValueOnce(new Error("denied"));
    const hook = await startRecording(vi.fn());
    expect(hook.result.current.error).not.toBe("");
    await act(async () => {
      hook.result.current.start();
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(hook.result.current.error).toBe("");
    expect(hook.result.current.recording).toBe(true);
  });
});
