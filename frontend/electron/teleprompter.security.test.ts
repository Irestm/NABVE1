import { beforeEach, describe, expect, it, vi } from "vitest";

type Handler = (event: { sender: unknown }, value?: unknown) => unknown;

const mocks = vi.hoisted(() => ({
  handlers: new Map<string, (event: { sender: unknown }, value?: unknown) => unknown>(),
  windows: [] as { options: Electron.BrowserWindowConstructorOptions; url: string; bounds: unknown; events: string[] }[],
}));

vi.mock("electron", () => {
  class BrowserWindow {
    url = "";
    bounds: unknown = null;
    events: string[] = [];
    openHandler: ((details: { url: string }) => { action: string }) | null = null;
    webContents = {
      setWindowOpenHandler: (handler: (details: { url: string }) => { action: string }) => {
        this.openHandler = handler;
      },
      on: (name: string) => this.events.push(name),
      send: () => undefined,
    };
    constructor(public options: Electron.BrowserWindowConstructorOptions) {
      mocks.windows.push(this);
    }
    once(): void {}
    on(): void {}
    setAlwaysOnTop(): void {}
    isDestroyed(): boolean {
      return false;
    }
    destroy(): void {}
    isFullScreen(): boolean {
      return false;
    }
    getPosition(): number[] {
      return [0, 0];
    }
    setBounds(bounds: unknown): void {
      this.bounds = bounds;
    }
    loadURL(url: string): Promise<void> {
      this.url = url;
      return Promise.resolve();
    }
  }
  const area = { x: 0, y: 0, width: 1000, height: 1000 };
  const displays = [1, 2].map((id) => ({ id, workArea: area, size: area, label: "" }));
  const ipcMain = {
    handle: (channel: string, handler: Handler) => mocks.handlers.set(channel, handler),
    on: (channel: string, handler: Handler) => mocks.handlers.set(channel, handler),
  };
  const api = {
    BrowserWindow,
    ipcMain,
    powerSaveBlocker: { start: () => 1, stop: () => undefined },
    screen: { getAllDisplays: () => displays, getPrimaryDisplay: () => displays[0] },
    shell: { openExternal: () => Promise.resolve() },
  };
  return { ...api, default: api };
});

import { registerTeleprompter } from "./teleprompter";

function call(channel: string, value?: unknown): unknown {
  return mocks.handlers.get(channel)?.({ sender: null }, value);
}

beforeEach(() => {
  mocks.handlers.clear();
  mocks.windows.length = 0;
  registerTeleprompter({ apiToken: "t", appUrl: "file:///app/dist/index.html", getMainWindow: () => null });
});

describe("безопасность окна суфлёра", () => {
  it("все окна изолированы, без Node и с защитой навигации", () => {
    expect(call("teleprompter-open", { scriptId: 7, displayId: 1, copies: [{ displayId: 2 }] })).toBe(true);
    expect(mocks.windows).toHaveLength(2);
    for (const window of mocks.windows) {
      expect(window.options.webPreferences).toMatchObject({
        contextIsolation: true,
        nodeIntegration: false,
        sandbox: true,
      });
      expect(window.options.webPreferences?.webSecurity).not.toBe(false);
      expect(window.events).toEqual(expect.arrayContaining(["will-navigate", "will-redirect"]));
      expect((window as unknown as { openHandler: (d: { url: string }) => unknown }).openHandler({ url: "file:///x" })).toEqual({
        action: "deny",
      });
    }
  });

  it("адрес окна нельзя подменить через параметры", () => {
    call("teleprompter-open", { scriptId: 7, displayId: 1, url: "https://evil.test", appUrl: "https://evil.test" });
    expect(mocks.windows.map((window) => window.url)).toEqual(["file:///app/dist/index.html?view=teleprompter&script=7"]);
  });

  it.each([null, "x", { scriptId: "7&role=copy" }, { scriptId: 1.5 }, { scriptId: -1 }])("не открывает окно: %j", (value) => {
    expect(call("teleprompter-open", value)).toBe(false);
    expect(mocks.windows).toHaveLength(0);
  });

  it("размер окна ограничен, неверные значения пропускаются", () => {
    call("teleprompter-open", { scriptId: 7, displayId: 1 });
    for (const size of [null, { width: "9", height: 9 }, { width: NaN, height: 1 }, { width: Infinity, height: 1 }]) {
      call("teleprompter-resize", size);
    }
    expect(mocks.windows[0]?.bounds).toBeNull();
    call("teleprompter-resize", { width: 1e9, height: -5 });
    expect(mocks.windows[0]?.bounds).toEqual({ x: 0, y: 0, width: 16384, height: 200 });
  });
});
