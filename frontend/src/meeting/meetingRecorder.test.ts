import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { MeetingRecording } from "../types";
import { MeetingRecorderController } from "./meetingRecorder";
import type { MeetingCaptureSnapshot, MeetingCaptureState } from "./types";

const mocks = vi.hoisted(() => ({
  create: vi.fn(async (label?: string | null): Promise<number> => {
    void label;
    return 42;
  }),
  upload: vi.fn(async (id: number, chunk: Blob): Promise<number> => {
    void id;
    return chunk.size;
  }),
  finish: vi.fn(async (id: number, micOnly: boolean): Promise<MeetingRecording> => {
    void id;
    void micOnly;
    return {} as MeetingRecording;
  }),
  get: vi.fn(async (id: number): Promise<MeetingRecording> => {
    void id;
    return { status: "processing" } as MeetingRecording;
  }),
}));

vi.mock("../api/client", () => ({
  createMeetingRecording: mocks.create,
  uploadMeetingRecordingChunk: mocks.upload,
  finishMeetingRecording: mocks.finish,
  getMeetingRecording: mocks.get,
}));

interface FakeTrack {
  stop: ReturnType<typeof vi.fn>;
}

class FakeStream {
  readonly tracks: FakeTrack[];

  constructor(tracks: FakeTrack[] = [{ stop: vi.fn() }]) {
    this.tracks = tracks;
  }

  getTracks(): FakeTrack[] {
    return this.tracks;
  }

  getAudioTracks(): FakeTrack[] {
    return this.tracks;
  }

  getVideoTracks(): FakeTrack[] {
    return [];
  }
}

class FakeNode {
  readonly gain: { value: number } = { value: 0 };

  connect<T>(target: T): T {
    return target;
  }
}

let audioContexts: FakeAudioContext[] = [];

class FakeAudioContext {
  readonly close = vi.fn(async () => undefined);
  readonly sources: unknown[] = [];

  constructor() {
    audioContexts.push(this);
  }

  createMediaStreamDestination(): { stream: FakeStream; connect: () => void } {
    return { stream: new FakeStream(), connect: () => undefined };
  }

  createDynamicsCompressor(): FakeNode {
    return new FakeNode();
  }

  createGain(): FakeNode {
    return new FakeNode();
  }

  createMediaStreamSource(stream: unknown): FakeNode {
    this.sources.push(stream);
    return new FakeNode();
  }
}

let recorders: FakeMediaRecorder[] = [];

class FakeMediaRecorder {
  state: "inactive" | "recording" = "inactive";
  timeslice: number | undefined;
  ondataavailable: ((event: { data: Blob }) => void) | null = null;
  onstop: (() => void) | null = null;

  constructor() {
    recorders.push(this);
  }

  start(timeslice?: number): void {
    this.timeslice = timeslice;
    this.state = "recording";
  }

  emitChunk(text: string): void {
    this.ondataavailable?.({ data: new Blob([text]) });
  }

  stop(): void {
    this.state = "inactive";
    this.onstop?.();
  }
}

let micStream: FakeStream;
let systemStream: FakeStream;
let getUserMedia: ReturnType<typeof vi.fn>;
let getDisplayMedia: ReturnType<typeof vi.fn>;
let setRecordingActive: ReturnType<typeof vi.fn>;

function recorder(): FakeMediaRecorder {
  const value = recorders[0];
  if (!value) {
    throw new Error("no MediaRecorder created");
  }
  return value;
}

function states(snapshots: MeetingCaptureSnapshot[]): MeetingCaptureState[] {
  const result: MeetingCaptureState[] = [];
  for (const snapshot of snapshots) {
    if (result[result.length - 1] !== snapshot.state) {
      result.push(snapshot.state);
    }
  }
  return result;
}

beforeEach(() => {
  vi.useFakeTimers();
  audioContexts = [];
  recorders = [];
  micStream = new FakeStream();
  systemStream = new FakeStream();
  getUserMedia = vi.fn(async () => micStream);
  getDisplayMedia = vi.fn(async () => systemStream);
  Object.defineProperty(navigator, "mediaDevices", {
    configurable: true,
    value: { getUserMedia, getDisplayMedia },
  });
  vi.stubGlobal("AudioContext", FakeAudioContext);
  vi.stubGlobal("MediaRecorder", FakeMediaRecorder);
  vi.stubGlobal("MediaStream", FakeStream);
  setRecordingActive = vi.fn();
  window.assistantAPI = { backendBaseUrl: "", setRecordingActive };
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  mocks.create.mockReset().mockResolvedValue(42);
  mocks.upload.mockReset().mockImplementation(async (_id: number, chunk: Blob) => chunk.size);
  mocks.finish.mockReset().mockResolvedValue({} as MeetingRecording);
  mocks.get.mockReset().mockResolvedValue({ status: "processing" } as MeetingRecording);
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  delete window.assistantAPI;
});

describe("MeetingRecorderController", () => {
  it("полный цикл: запись, загрузка частей, завершение и ожидание обработки", async () => {
    const snapshots: MeetingCaptureSnapshot[] = [];
    const controller = new MeetingRecorderController((snapshot) => snapshots.push(snapshot));
    await controller.start("Планёрка");
    expect(mocks.create).toHaveBeenCalledWith("Планёрка");
    expect(recorder().timeslice).toBe(5000);
    expect(controller.getSnapshot()).toMatchObject({ state: "recording", recordingId: 42, micOnly: false });
    expect(audioContexts[0]?.sources).toEqual([micStream, expect.any(FakeStream)]);

    recorder().emitChunk("abc");
    recorder().emitChunk("defg");
    await vi.advanceTimersByTimeAsync(0);
    expect(mocks.upload.mock.calls.map(([id]) => id)).toEqual([42, 42]);
    expect(controller.getSnapshot().uploadedBytes).toBe(4);

    await vi.advanceTimersByTimeAsync(3000);
    expect(controller.getSnapshot().elapsedMs).toBeGreaterThanOrEqual(3000);

    await controller.stop();
    await vi.advanceTimersByTimeAsync(0);
    expect(mocks.finish).toHaveBeenCalledWith(42, false);
    expect(controller.getSnapshot().state).toBe("processing");
    expect(micStream.tracks[0]?.stop).toHaveBeenCalled();
    expect(systemStream.tracks[0]?.stop).toHaveBeenCalled();
    expect(audioContexts[0]?.close).toHaveBeenCalled();

    await vi.advanceTimersByTimeAsync(2000);
    expect(controller.getSnapshot().state).toBe("processing");
    mocks.get.mockResolvedValue({ status: "ready" } as MeetingRecording);
    await vi.advanceTimersByTimeAsync(2000);
    expect(controller.getSnapshot().state).toBe("done");
    const pollsAfterDone = mocks.get.mock.calls.length;
    await vi.advanceTimersByTimeAsync(10000);
    expect(mocks.get.mock.calls.length).toBe(pollsAfterDone);

    expect(states(snapshots)).toEqual(["requesting", "recording", "stopping", "processing", "done"]);
    expect(setRecordingActive.mock.calls.map(([active]) => active)).toEqual([false, true, true, false, false]);
  });

  it("без звука встречи пишет только микрофон и предупреждает", async () => {
    getDisplayMedia.mockRejectedValueOnce(new DOMException("cancelled", "NotAllowedError"));
    const controller = new MeetingRecorderController();
    await controller.start();
    const snapshot = controller.getSnapshot();
    expect(snapshot.micOnly).toBe(true);
    expect(snapshot.audioSourceWarning).toContain("только с микрофона");
    expect(audioContexts[0]?.sources).toEqual([micStream]);
    await controller.stop();
    await vi.advanceTimersByTimeAsync(0);
    expect(mocks.finish).toHaveBeenCalledWith(42, true);
  });

  it("без доступа к микрофону — ошибка, бэкенд не вызывается", async () => {
    getUserMedia.mockRejectedValueOnce(new DOMException("denied", "NotAllowedError"));
    const controller = new MeetingRecorderController();
    await controller.start();
    expect(controller.getSnapshot()).toMatchObject({ state: "error", error: "Доступ к микрофону не предоставлен." });
    expect(mocks.create).not.toHaveBeenCalled();
  });

  it("без mediaDevices — понятная ошибка", async () => {
    Object.defineProperty(navigator, "mediaDevices", { configurable: true, value: undefined });
    const controller = new MeetingRecorderController();
    await controller.start();
    expect(controller.getSnapshot().error).toBe("Микрофон недоступен в этом окружении.");
  });

  it("если бэкенд недоступен — ошибка и освобождение потоков", async () => {
    mocks.create.mockRejectedValueOnce(new Error("Failed to fetch"));
    const controller = new MeetingRecorderController();
    await controller.start();
    expect(controller.getSnapshot()).toMatchObject({
      state: "error",
      error: "Нет связи с ядром ассистента — не удалось начать запись.",
    });
    expect(micStream.tracks[0]?.stop).toHaveBeenCalled();
    expect(systemStream.tracks[0]?.stop).toHaveBeenCalled();
    expect(recorders).toHaveLength(0);
  });

  it("сбой загрузки части останавливает запись с ошибкой и не завершает её", async () => {
    mocks.upload.mockRejectedValueOnce(new Error("Chunk upload failed with status 507"));
    const controller = new MeetingRecorderController();
    await controller.start();
    recorder().emitChunk("abc");
    await vi.advanceTimersByTimeAsync(0);
    expect(controller.getSnapshot()).toMatchObject({
      state: "error",
      error: "Не удалось передать часть записи на сервер.",
    });
    expect(recorder().state).toBe("inactive");
    expect(micStream.tracks[0]?.stop).toHaveBeenCalled();
    expect(mocks.finish).not.toHaveBeenCalled();
    expect(setRecordingActive).toHaveBeenLastCalledWith(false);
  });

  it("сбой завершения на сервере — ошибка", async () => {
    mocks.finish.mockRejectedValueOnce(new Error("500"));
    const controller = new MeetingRecorderController();
    await controller.start();
    await controller.stop();
    await vi.advanceTimersByTimeAsync(0);
    expect(controller.getSnapshot()).toMatchObject({ state: "error", error: "Не удалось завершить запись на сервере." });
  });

  it("ошибка обработки на сервере приходит в snapshot, сетевые сбои опроса игнорируются", async () => {
    const controller = new MeetingRecorderController();
    await controller.start();
    await controller.stop();
    await vi.advanceTimersByTimeAsync(0);
    mocks.get.mockRejectedValueOnce(new Error("offline"));
    await vi.advanceTimersByTimeAsync(2000);
    expect(controller.getSnapshot().state).toBe("processing");
    mocks.get.mockResolvedValue({ status: "error", error: "Whisper упал" } as MeetingRecording);
    await vi.advanceTimersByTimeAsync(2000);
    expect(controller.getSnapshot()).toMatchObject({ state: "error", error: "Whisper упал" });
  });

  it("предупреждает за 5 минут и сам останавливается на 2.5 часах", async () => {
    const controller = new MeetingRecorderController();
    await controller.start();
    await vi.advanceTimersByTimeAsync((2 * 3600 + 24 * 60) * 1000);
    expect(controller.getSnapshot().durationWarning).toBeNull();
    await vi.advanceTimersByTimeAsync(60 * 1000);
    expect(controller.getSnapshot().durationWarning).toContain("5 минут");
    expect(controller.getSnapshot().state).toBe("recording");
    await vi.advanceTimersByTimeAsync(5 * 60 * 1000);
    expect(["processing", "stopping"]).toContain(controller.getSnapshot().state);
    expect(mocks.finish).toHaveBeenCalledTimes(1);
    expect(controller.getSnapshot().elapsedMs).toBe(2.5 * 3600 * 1000);
  });

  it("повторный start во время записи игнорируется, stop вне записи — тоже", async () => {
    const controller = new MeetingRecorderController();
    await controller.stop();
    expect(controller.getSnapshot().state).toBe("idle");
    await controller.start();
    await controller.start();
    expect(mocks.create).toHaveBeenCalledTimes(1);
    expect(recorders).toHaveLength(1);
  });

  it("после ошибки можно начать заново", async () => {
    mocks.create.mockRejectedValueOnce(new Error("offline"));
    const controller = new MeetingRecorderController();
    await controller.start();
    expect(controller.getSnapshot().state).toBe("error");
    await controller.start();
    expect(controller.getSnapshot()).toMatchObject({ state: "recording", error: null });
  });

  it("dispose останавливает всё без сохранения", async () => {
    const controller = new MeetingRecorderController();
    await controller.start();
    controller.dispose();
    await vi.advanceTimersByTimeAsync(10000);
    expect(recorder().state).toBe("inactive");
    expect(micStream.tracks[0]?.stop).toHaveBeenCalled();
    expect(mocks.finish).not.toHaveBeenCalled();
  });
});
