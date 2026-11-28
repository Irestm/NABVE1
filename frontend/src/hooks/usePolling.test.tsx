import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { usePolling, type PollingOptions } from "./usePolling";

interface HookProps {
  callback: () => unknown;
  intervalMs: number;
  options: PollingOptions;
}

beforeEach(() => {
  vi.useFakeTimers();
  Object.defineProperty(document, "visibilityState", { configurable: true, get: () => "visible" });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

function renderPolling(initial: HookProps) {
  return renderHook((props: HookProps) => usePolling(props.callback, props.intervalMs, props.options), {
    initialProps: initial,
  });
}

describe("usePolling", () => {
  it("enabled=false не опрашивает, включение — сразу запускает", () => {
    const callback = vi.fn();
    const hook = renderPolling({ callback, intervalMs: 1000, options: { enabled: false } });
    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(callback).not.toHaveBeenCalled();
    hook.rerender({ callback, intervalMs: 1000, options: { enabled: true } });
    expect(callback).toHaveBeenCalledTimes(1);
    act(() => {
      vi.advanceTimersByTime(2000);
    });
    expect(callback).toHaveBeenCalledTimes(3);
  });

  it("вызывает свежий колбэк без перезапуска интервала", () => {
    const first = vi.fn();
    const second = vi.fn();
    const hook = renderPolling({ callback: first, intervalMs: 1000, options: {} });
    act(() => {
      vi.advanceTimersByTime(500);
    });
    hook.rerender({ callback: second, intervalMs: 1000, options: {} });
    act(() => {
      vi.advanceTimersByTime(500);
    });
    expect(first).toHaveBeenCalledTimes(1);
    expect(second).toHaveBeenCalledTimes(1);
  });

  it("смена интервала перезапускает таймер и опрашивает сразу", () => {
    const callback = vi.fn();
    const hook = renderPolling({ callback, intervalMs: 1000, options: {} });
    hook.rerender({ callback, intervalMs: 200, options: {} });
    expect(callback).toHaveBeenCalledTimes(2);
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(callback).toHaveBeenCalledTimes(7);
  });

  it("размонтирование останавливает опрос", () => {
    const callback = vi.fn();
    const hook = renderPolling({ callback, intervalMs: 1000, options: {} });
    hook.unmount();
    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(callback).toHaveBeenCalledTimes(1);
  });
});
