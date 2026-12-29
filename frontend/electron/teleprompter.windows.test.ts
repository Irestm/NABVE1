import { beforeEach, describe, expect, it, vi } from "vitest";

type Listener = (...args: unknown[]) => unknown;

const fake = vi.hoisted(() => {
  class FakeWindow {
    readonly events = new Map<string, Listener[]>();
    readonly log: string[] = [];
    readonly messages: unknown[] = [];
    readonly webContents = {
      setWindowOpenHandler: vi.fn(),
      on: vi.fn(),
      send: (channel: string, payload: unknown): void => {
        this.messages.push([channel, payload]);
      },
    };
    url = "";
    topmost: unknown[] = [];
    fullscreen = false;
    destroyed = false;
    bounds: Record<string, number> = {};

    constructor(readonly options: Record<string, unknown>) {
      state.windows.push(this);
    }
    on(name: string, listener: Listener): void {
      this.events.set(name, [...(this.events.get(name) ?? []), listener]);
    }
    once(name: string, listener: Listener): void {
      this.on(name, listener);
    }
    fire(name: string): void {
      (this.events.get(name) ?? []).forEach((listener) => listener());
    }
    async loadURL(url: string): Promise<void> {
      this.url = url;
    }
    setAlwaysOnTop(...args: unknown[]): void {
      this.topmost = args;
    }
    setFullScreen(on: boolean): void {
      this.fullscreen = on;
      this.log.push(`fullscreen ${on}`);
    }
    isFullScreen(): boolean {
      return this.fullscreen;
    }
    show(): void {
      this.log.push("show");
    }
    getPosition(): number[] {
      return [10, 20];
    }
    setBounds(bounds: Record<string, number>): void {
      this.bounds = bounds;
    }
    isDestroyed(): boolean {
      return this.destroyed;
    }
    destroy(): void {
      this.destroyed = true;
      this.fire("closed");
    }
  }
  const state = {
    windows: [] as FakeWindow[],
    displays: [] as Record<string, unknown>[],
    handlers: new Map<string, Listener>(),
    blockers: new Set<number>(),
    nextBlocker: 0,
  };
  return { FakeWindow, state };
});

vi.mock("electron", () => {
  const { FakeWindow, state } = fake;
  const register = (channel: string, listener: Listener): void => void state.handlers.set(channel, listener);
  const api = {
    BrowserWindow: FakeWindow,
    ipcMain: { handle: register, on: register },
    powerSaveBlocker: {
      start: (): number => {
        state.blockers.add(state.nextBlocker);
        state.nextBlocker += 1;
        return state.nextBlocker - 1;
      },
      stop: (id: number): boolean => state.blockers.delete(id),
    },
    screen: { getAllDisplays: () => state.displays, getPrimaryDisplay: () => state.displays[0] },
    shell: { openExternal: vi.fn() },
  };
  return { ...api, default: api };
});

import type { BrowserWindow } from "electron";
import { registerTeleprompter } from "./teleprompter";

type FakeWindow = InstanceType<typeof fake.FakeWindow>;

const { state } = fake;
let app: FakeWindow;

function display(id: number, x: number): Record<string, unknown> {
  const area = { x, y: 0, width: 1000, height: 800 };
  return { id, label: `Экран ${id}`, size: { width: 1000, height: 800 }, workArea: area };
}

function call(channel: string, payload?: unknown, sender: unknown = null): unknown {
  return state.handlers.get(channel)?.({ sender }, payload);
}

function open(options: Record<string, unknown> = {}): FakeWindow[] {
  const before = state.windows.length;
  expect(call("teleprompter-open", { scriptId: 3, displayId: 1, copies: [], ...options })).toBe(true);
  return state.windows.slice(before);
}

function query(window: FakeWindow | undefined): Record<string, string> {
  return Object.fromEntries(new URL(window?.url ?? "").searchParams);
}

beforeEach(() => {
  state.windows.length = 0;
  state.handlers.clear();
  state.blockers.clear();
  state.displays = [display(1, 0), display(2, 1000), display(3, 2000)];
  app = new fake.FakeWindow({});
  registerTeleprompter({
    apiToken: "ключ",
    appUrl: "http://127.0.0.1:5173",
    getMainWindow: () => app as unknown as BrowserWindow,
  });
});

describe("окна суфлёра", () => {
  it("копии встают на выбранные экраны и не дублируют главный", () => {
    const [main, ...copies] = open({
      displayId: 2,
      copies: [{ displayId: 1, mirror: true }, { displayId: 2 }, { displayId: 3 }, { displayId: 99 }],
    });
    expect(main?.options).toMatchObject({ x: 1200, show: false, frame: false });
    expect(query(main)).toEqual({ view: "teleprompter", script: "3" });
    expect(copies.map((window) => window.options.x)).toEqual([200, 2200]);
    expect(copies.map(query)).toEqual([
      { view: "teleprompter", script: "3", role: "copy", mirror: "1" },
      { view: "teleprompter", script: "3", role: "copy", mirror: "0" },
    ]);
  });

  it("если экран исчез, показывает на основном и не кладёт туда копию", () => {
    const windows = open({ displayId: 77, copies: [{ displayId: 1 }, { displayId: 3 }] });
    expect(windows.map((window) => window.options.x)).toEqual([200, 2200]);
  });

  it("полный экран включается до показа, а копии всегда на весь экран", () => {
    const [main, copy] = open({ fullscreen: true, copies: [{ displayId: 2 }] });
    expect(main?.log).toEqual([]);
    main?.fire("ready-to-show");
    copy?.fire("ready-to-show");
    expect(main?.log).toEqual(["fullscreen true", "show"]);
    expect(copy?.log).toEqual(["fullscreen true", "show"]);
    const [windowed] = open({ fullscreen: false, alwaysOnTop: true });
    windowed?.fire("ready-to-show");
    expect(windowed?.log).toEqual(["show"]);
    expect(windowed?.topmost).toEqual([true, "screen-saver"]);
  });

  it("окна открываются в песочнице и получают ключ", () => {
    const [main] = open();
    expect(main?.options.webPreferences).toMatchObject({
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      additionalArguments: ["--api-token=ключ"],
    });
  });

  it("закрытие главного окна закрывает копии, снимает блокировку сна и сообщает один раз", () => {
    const [main, copy] = open({ copies: [{ displayId: 2 }] });
    expect(state.blockers.size).toBe(1);
    main?.destroy();
    expect(copy?.destroyed).toBe(true);
    expect(state.blockers.size).toBe(0);
    expect(app.messages).toEqual([["teleprompter-message", { type: "closed" }]]);
    call("teleprompter-close");
    expect(app.messages).toHaveLength(1);
  });

  it("закрытие по кнопке делает то же самое", () => {
    const windows = open({ copies: [{ displayId: 2 }] });
    call("teleprompter-close");
    expect(windows.every((window) => window.destroyed)).toBe(true);
    expect(state.blockers.size).toBe(0);
    expect(app.messages).toHaveLength(1);
  });

  it("повторное открытие убирает старые окна и не шлёт закрытие", () => {
    const old = open({ copies: [{ displayId: 2 }, { displayId: 3 }] });
    const fresh = open({ copies: [{ displayId: 2 }] });
    expect(old.every((window) => window.destroyed)).toBe(true);
    expect(fresh.some((window) => window.destroyed)).toBe(false);
    expect(state.blockers.size).toBe(1);
    expect(app.messages).toEqual([]);
  });

  it("закрытая отдельно копия не ломает показ", () => {
    const [main, copy] = open({ copies: [{ displayId: 2 }] });
    copy?.destroy();
    expect(main?.destroyed).toBe(false);
    call("teleprompter-message", { type: "frame" }, main?.webContents);
    expect(copy?.messages).toEqual([]);
    expect(app.messages).toEqual([["teleprompter-message", { type: "frame" }]]);
  });

  it("сообщение уходит всем, кроме отправителя", () => {
    const [main, copy] = open({ copies: [{ displayId: 2 }] });
    call("teleprompter-message", { type: "settings" }, app.webContents);
    expect([app, main, copy].map((window) => window?.messages.length)).toEqual([0, 1, 1]);
  });

  it("неверный запрос не трогает открытый показ", () => {
    const [main] = open();
    expect(call("teleprompter-open", { scriptId: "x" })).toBe(false);
    expect(main?.destroyed).toBe(false);
  });

  it("размер меняется в границах, а на весь экран не меняется", () => {
    call("teleprompter-resize", { width: 500, height: 500 });
    const [main] = open();
    for (const size of [null, { width: 500.5, height: 400 }, { width: Number.NaN, height: 400 }]) {
      call("teleprompter-resize", size);
    }
    expect(main?.bounds).toEqual({});
    call("teleprompter-resize", { width: 0, height: 99999 });
    expect(main?.bounds).toEqual({ x: 10, y: 20, width: 320, height: 16384 });
    call("teleprompter-fullscreen");
    expect(main?.fullscreen).toBe(true);
    call("teleprompter-resize", { width: 700, height: 700 });
    expect(main?.bounds.width).toBe(320);
    call("teleprompter-fullscreen");
    expect(main?.fullscreen).toBe(false);
  });

  it("список экранов отмечает основной", () => {
    expect(call("teleprompter-displays")).toEqual([
      { id: 1, label: "Экран 1", width: 1000, height: 800, primary: true },
      { id: 2, label: "Экран 2", width: 1000, height: 800, primary: false },
      { id: 3, label: "Экран 3", width: 1000, height: 800, primary: false },
    ]);
  });
});
