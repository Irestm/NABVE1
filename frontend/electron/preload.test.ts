import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { BACKEND_BASE_URL } from "./config";

type Listener = (event: unknown, ...args: unknown[]) => void;

interface ExposedApi {
  backendBaseUrl: string;
  apiToken: string;
  setRecordingActive: (active: boolean) => void;
  pickExecutablePath: () => Promise<string | null>;
  pickVideoPath: () => Promise<string | null>;
  getAutostart: () => Promise<boolean>;
  setAutostart: (enabled: boolean) => Promise<boolean>;
  onWindowActiveChanged: (callback: (active: boolean) => void) => () => void;
}

const mocks = vi.hoisted(() => ({
  exposed: new Map<string, unknown>(),
  listeners: new Map<string, Set<(event: unknown, ...args: unknown[]) => void>>(),
  send: vi.fn(),
  invoke: vi.fn(async (channel: string, ...args: unknown[]): Promise<unknown> => ({ channel, args })),
}));

vi.mock("electron", () => {
  const contextBridge = {
    exposeInMainWorld: (key: string, value: unknown) => {
      mocks.exposed.set(key, value);
    },
  };
  const ipcRenderer = {
    send: mocks.send,
    invoke: mocks.invoke,
    on: (channel: string, listener: Listener) => {
      const set = mocks.listeners.get(channel) ?? new Set<Listener>();
      set.add(listener);
      mocks.listeners.set(channel, set);
    },
    removeListener: (channel: string, listener: Listener) => {
      mocks.listeners.get(channel)?.delete(listener);
    },
  };
  return { contextBridge, ipcRenderer, default: { contextBridge, ipcRenderer } };
});

const originalArgv: string[] = [...process.argv];

async function loadPreload(argv: string[]): Promise<ExposedApi> {
  process.argv = [...originalArgv, ...argv];
  vi.resetModules();
  mocks.exposed.clear();
  await import("./preload");
  const api = mocks.exposed.get("assistantAPI");
  if (!api) {
    throw new Error("assistantAPI was not exposed");
  }
  return api as ExposedApi;
}

function emit(channel: string, ...args: unknown[]): void {
  for (const listener of mocks.listeners.get(channel) ?? []) {
    listener({}, ...args);
  }
}

beforeEach(() => {
  mocks.listeners.clear();
  mocks.send.mockClear();
  mocks.invoke.mockClear();
});

afterEach(() => {
  process.argv = [...originalArgv];
});

describe("preload", () => {
  it("публикует только assistantAPI с адресом бэкенда, совпадающим с config.ts", async () => {
    const api = await loadPreload([]);
    expect([...mocks.exposed.keys()]).toEqual(["assistantAPI"]);
    expect(api.backendBaseUrl).toBe(BACKEND_BASE_URL);
  });

  it("читает токен из --api-token=", async () => {
    const api = await loadPreload(["--foo", "--api-token=abc=def"]);
    expect(api.apiToken).toBe("abc=def");
  });

  it("без аргумента токен пустой", async () => {
    const api = await loadPreload(["--other=1"]);
    expect(api.apiToken).toBe("");
  });

  it("пробрасывает вызовы в IPC на нужные каналы", async () => {
    const api = await loadPreload([]);
    api.setRecordingActive(true);
    expect(mocks.send).toHaveBeenCalledWith("meeting-recording-active-changed", true);
    await api.pickExecutablePath();
    await api.pickVideoPath();
    await api.getAutostart();
    await api.setAutostart(false);
    expect(mocks.invoke.mock.calls).toEqual([["pick-executable"], ["pick-video"], ["autostart-get"], ["autostart-set", false]]);
  });

  it("подписка на активность окна приводит значение к boolean и отписывается", async () => {
    const api = await loadPreload([]);
    const seen: boolean[] = [];
    const unsubscribe = api.onWindowActiveChanged((active) => seen.push(active));
    emit("window-active-changed", 0);
    emit("window-active-changed", "yes");
    unsubscribe();
    emit("window-active-changed", true);
    expect(seen).toEqual([false, true]);
    expect(mocks.listeners.get("window-active-changed")?.size).toBe(0);
  });
});
