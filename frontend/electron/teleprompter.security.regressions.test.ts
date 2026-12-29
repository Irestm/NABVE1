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

describe("ограничение копий суфлёра", () => {
  it("на один экран открывается не больше одной копии", () => {
    const copies = Array.from({ length: 50 }, () => ({ displayId: 2, mirror: false }));
    call("teleprompter-open", { scriptId: 7, displayId: 1, copies });
    expect(mocks.windows).toHaveLength(2);
  });
});
