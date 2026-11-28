import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ACTIVE_FRAME_RATE, startFrameLoop } from "./frameLoop";

let now: number = 0;
let nextId: number = 0;
let pending: Map<number, FrameRequestCallback>;

function frame(at: number): void {
  now = at;
  const callbacks = [...pending.values()];
  pending.clear();
  for (const callback of callbacks) {
    callback(at);
  }
}

beforeEach(() => {
  now = 1000;
  nextId = 0;
  pending = new Map<number, FrameRequestCallback>();
  vi.spyOn(performance, "now").mockImplementation(() => now);
  vi.stubGlobal(
    "requestAnimationFrame",
    vi.fn((callback: FrameRequestCallback) => {
      nextId += 1;
      pending.set(nextId, callback);
      return nextId;
    }),
  );
  vi.stubGlobal(
    "cancelAnimationFrame",
    vi.fn((id: number) => {
      pending.delete(id);
    }),
  );
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("startFrameLoop", () => {
  it("рисует сразу и затем не чаще заданной частоты", () => {
    const draw = vi.fn();
    startFrameLoop(draw, 30);
    expect(draw).toHaveBeenCalledTimes(1);
    frame(1016);
    expect(draw).toHaveBeenCalledTimes(1);
    frame(1032);
    expect(draw).toHaveBeenCalledTimes(2);
    frame(1048);
    expect(draw).toHaveBeenCalledTimes(2);
    frame(1065);
    expect(draw).toHaveBeenCalledTimes(3);
  });

  it("допускает дрожание кадра в 2 мс", () => {
    const draw = vi.fn();
    startFrameLoop(draw, 60);
    frame(1000 + 1000 / 60 - 1.5);
    expect(draw).toHaveBeenCalledTimes(2);
  });

  it("по умолчанию 30 кадров в секунду", () => {
    expect(ACTIVE_FRAME_RATE).toBe(30);
    const draw = vi.fn();
    startFrameLoop(draw);
    for (let index = 1; index <= 60; index += 1) {
      frame(1000 + (index * 1000) / 60);
    }
    expect(draw.mock.calls.length).toBeGreaterThanOrEqual(30);
    expect(draw.mock.calls.length).toBeLessThanOrEqual(32);
  });

  it("остановка отменяет запланированный кадр", () => {
    const draw = vi.fn();
    const stop = startFrameLoop(draw, 30);
    frame(1040);
    stop();
    expect(pending.size).toBe(0);
    frame(2000);
    expect(draw).toHaveBeenCalledTimes(2);
  });
});
