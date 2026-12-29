import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useTask } from "./useTask";

beforeEach(() => {
  vi.spyOn(console, "error").mockImplementation(() => undefined);
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("useTask", () => {
  it("не запускает вторую работу, пока идёт первая", async () => {
    const { result } = renderHook(() => useTask());
    let finish: () => void = () => undefined;
    const second = vi.fn(async () => undefined);
    act(() => {
      void result.current.run(
        () =>
          new Promise<void>((resolve) => {
            finish = resolve;
          }),
      );
      void result.current.run(second);
    });
    expect(result.current.busy).toBe(true);
    expect(second).not.toHaveBeenCalled();
    await act(async () => finish());
    expect(result.current.busy).toBe(false);
    await act(async () => result.current.run(second));
    expect(second).toHaveBeenCalledTimes(1);
  });

  it("показывает причину сбоя и убирает её при новой попытке", async () => {
    const { result } = renderHook(() => useTask());
    await act(async () => result.current.run(async () => Promise.reject(new Error("нет связи"))));
    expect(result.current).toMatchObject({ busy: false, error: "нет связи" });
    await act(async () => result.current.run(async () => Promise.reject("строка")));
    expect(result.current.error).toBe("Что-то пошло не так.");
    await act(async () => result.current.run(async () => undefined));
    expect(result.current.error).toBe("");
  });

  it("сбой до первого ожидания не оставляет занятость навсегда", async () => {
    const { result } = renderHook(() => useTask());
    await act(async () =>
      result.current.run(() => {
        throw new Error("сразу");
      }),
    );
    expect(result.current).toMatchObject({ busy: false, error: "сразу" });
  });
});
