import { EventEmitter } from "node:events";
import path from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

type BackendModule = typeof import("./backend");

class FakeStream extends EventEmitter {}

class FakeChild extends EventEmitter {
  readonly stdout: FakeStream = new FakeStream();
  readonly stderr: FakeStream = new FakeStream();
  exitCode: number | null = null;
  signalCode: NodeJS.Signals | null = null;
  readonly pid: number;
  readonly kill = vi.fn((signal?: NodeJS.Signals | number) => {
    void signal;
    return true;
  });

  constructor(pid: number) {
    super();
    this.pid = pid;
  }

  exit(code: number): void {
    this.exitCode = code;
    this.emit("exit", code);
  }
}

interface SpawnCall {
  command: string;
  args: readonly string[];
  options: { cwd?: string; env?: NodeJS.ProcessEnv; detached?: boolean; stdio?: string };
}

const mocks = vi.hoisted(() => ({
  app: { isPackaged: false, getVersion: (): string => "1.2.3" },
  onBattery: false,
  stockfishPath: null as string | null,
  spawnCalls: [] as SpawnCall[],
  children: [] as unknown[],
  nextPid: 1000,
  makeChild: null as null | ((pid: number) => unknown),
}));

vi.mock("electron", () => ({ app: mocks.app, default: { app: mocks.app } }));

vi.mock("node:child_process", () => {
  const spawn = vi.fn((command: string, args: readonly string[], options: SpawnCall["options"]) => {
    mocks.spawnCalls.push({ command, args, options });
    mocks.nextPid += 1;
    const child = mocks.makeChild ? mocks.makeChild(mocks.nextPid) : null;
    mocks.children.push(child);
    return child;
  });
  return { spawn, default: { spawn } };
});

vi.mock("./powerSource", () => ({ isOnBatteryPower: () => mocks.onBattery }));

vi.mock("./setup", () => ({
  backendResourcesDir: () => "/opt/nabve1/resources/backend",
  packagedDataDir: () => "/home/u/.local/share/nabve1/data",
  packagedLogsDir: () => "/home/u/.local/share/nabve1/logs",
  venvPythonBin: () => "/home/u/.local/share/nabve1/venv/bin/python",
  readStockfishPath: async () => mocks.stockfishPath,
}));

const ENV_KEYS: readonly string[] = ["ASSISTANT_PYTHON_BIN", "ASSISTANT_EXTERNAL_BACKEND", "ASSISTANT_API_TOKEN"];
const savedEnv: Record<string, string | undefined> = {};

let aliveGroups: Set<number>;
let killCalls: Array<[number, string | number | undefined]>;
let fetchCalls: Array<{ url: string; init: RequestInit | undefined }>;
let fetchFails: boolean;

function child(index: number): FakeChild {
  const value = mocks.children[index];
  if (!(value instanceof FakeChild)) {
    throw new Error(`no child #${index}`);
  }
  return value;
}

async function loadBackend(): Promise<BackendModule> {
  vi.resetModules();
  return import("./backend");
}

beforeEach(() => {
  for (const key of ENV_KEYS) {
    savedEnv[key] = process.env[key];
    delete process.env[key];
  }
  mocks.app.isPackaged = false;
  mocks.onBattery = false;
  mocks.stockfishPath = null;
  mocks.spawnCalls = [];
  mocks.children = [];
  mocks.makeChild = (pid: number) => new FakeChild(pid);
  aliveGroups = new Set<number>();
  killCalls = [];
  fetchCalls = [];
  fetchFails = false;
  vi.spyOn(process.stdout, "write").mockImplementation(() => true);
  vi.spyOn(process.stderr, "write").mockImplementation(() => true);
  vi.spyOn(process, "kill").mockImplementation((pid: number, signal?: string | number) => {
    killCalls.push([pid, signal]);
    const group = -pid;
    if (!aliveGroups.has(group)) {
      const error: NodeJS.ErrnoException = new Error("kill ESRCH");
      error.code = "ESRCH";
      throw error;
    }
    if (signal === "SIGKILL") {
      aliveGroups.delete(group);
    }
    return true;
  });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      fetchCalls.push({ url: String(input), init });
      if (fetchFails) {
        throw new TypeError("fetch failed");
      }
      return new Response("{}", { status: 200 });
    }),
  );
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  for (const key of ENV_KEYS) {
    if (savedEnv[key] === undefined) {
      delete process.env[key];
    } else {
      process.env[key] = savedEnv[key];
    }
  }
});

describe("startBackend", () => {
  it("в dev запускает python3 -m core.watchdog из корня репозитория", async () => {
    mocks.onBattery = true;
    const backend = await loadBackend();
    const started = await backend.startBackend();
    expect(started).toBe(child(0));
    expect(mocks.spawnCalls).toHaveLength(1);
    const call = mocks.spawnCalls[0];
    expect(call?.command).toBe(process.platform === "win32" ? "python" : "python3");
    expect(call?.args).toEqual(["-m", "core.watchdog"]);
    expect(call?.options.cwd).toBe(path.resolve(__dirname, "..", ".."));
    expect(call?.options.stdio).toBe("pipe");
    expect(call?.options.detached).toBe(process.platform !== "win32");
    expect(call?.options.env?.ASSISTANT_ON_BATTERY).toBe("1");
    expect(call?.options.env?.ASSISTANT_DATA_DIR).toBeUndefined();
  });

  it("берёт интерпретатор из ASSISTANT_PYTHON_BIN", async () => {
    process.env.ASSISTANT_PYTHON_BIN = "/usr/bin/python3.12";
    const backend = await loadBackend();
    await backend.startBackend();
    expect(mocks.spawnCalls[0]?.command).toBe("/usr/bin/python3.12");
    expect(mocks.spawnCalls[0]?.options.env?.ASSISTANT_ON_BATTERY).toBe("0");
  });

  it("в собранном приложении использует venv, каталоги данных и Stockfish", async () => {
    mocks.app.isPackaged = true;
    mocks.stockfishPath = "/usr/games/stockfish";
    const backend = await loadBackend();
    await backend.startBackend();
    const call = mocks.spawnCalls[0];
    expect(call?.command).toBe("/home/u/.local/share/nabve1/venv/bin/python");
    expect(call?.options.cwd).toBe("/opt/nabve1/resources/backend");
    expect(call?.options.env?.ASSISTANT_DATA_DIR).toBe("/home/u/.local/share/nabve1/data");
    expect(call?.options.env?.ASSISTANT_LOGS_DIR).toBe("/home/u/.local/share/nabve1/logs");
    expect(call?.options.env?.ASSISTANT_APP_VERSION).toBe("1.2.3");
    expect(call?.options.env?.ASSISTANT_STOCKFISH_PATH).toBe("/usr/games/stockfish");
  });

  it("не задаёт ASSISTANT_STOCKFISH_PATH, если Stockfish не найден", async () => {
    mocks.app.isPackaged = true;
    const backend = await loadBackend();
    await backend.startBackend();
    expect(mocks.spawnCalls[0]?.options.env?.ASSISTANT_STOCKFISH_PATH).toBeUndefined();
  });

  it("с внешним бэкендом ничего не запускает", async () => {
    process.env.ASSISTANT_EXTERNAL_BACKEND = "1";
    const backend = await loadBackend();
    await expect(backend.startBackend()).resolves.toBeNull();
    expect(mocks.spawnCalls).toHaveLength(0);
    await expect(backend.stopBackend()).resolves.toBeUndefined();
    expect(fetchCalls).toHaveLength(0);
  });

  it("повторный вызов возвращает уже запущенный процесс, после выхода — запускает новый", async () => {
    const backend = await loadBackend();
    const first = await backend.startBackend();
    await expect(backend.startBackend()).resolves.toBe(first);
    expect(mocks.spawnCalls).toHaveLength(1);
    child(0).exit(1);
    const second = await backend.startBackend();
    expect(second).not.toBe(first);
    expect(mocks.spawnCalls).toHaveLength(2);
  });

  it("ошибка запуска не роняет процесс и позволяет перезапуск", async () => {
    const backend = await loadBackend();
    await backend.startBackend();
    expect(() => child(0).emit("error", new Error("spawn ENOENT"))).not.toThrow();
    expect(process.stderr.write).toHaveBeenCalledWith(expect.stringContaining("failed to start: Error: spawn ENOENT"));
    await backend.startBackend();
    expect(mocks.spawnCalls).toHaveLength(2);
  });

  it("пересылает вывод бэкенда с префиксом", async () => {
    const backend = await loadBackend();
    await backend.startBackend();
    child(0).stdout.emit("data", Buffer.from("ready\n"));
    child(0).stderr.emit("data", Buffer.from("warn\n"));
    expect(process.stdout.write).toHaveBeenCalledWith("[backend] ready\n");
    expect(process.stderr.write).toHaveBeenCalledWith("[backend] warn\n");
  });
});

describe.skipIf(process.platform === "win32")("stopBackend", () => {
  it("без процесса ничего не делает", async () => {
    const backend = await loadBackend();
    await expect(backend.stopBackend()).resolves.toBeUndefined();
    expect(fetchCalls).toHaveLength(0);
    expect(killCalls).toHaveLength(0);
  });

  it("просит бэкенд завершиться, шлёт SIGTERM группе и ждёт выхода", async () => {
    process.env.ASSISTANT_API_TOKEN = "secret";
    const backend = await loadBackend();
    await backend.startBackend();
    const proc = child(0);
    aliveGroups.add(proc.pid);
    vi.mocked(process.kill).mockImplementation((pid: number, signal?: string | number) => {
      killCalls.push([pid, signal]);
      if (signal === "SIGTERM") {
        aliveGroups.delete(proc.pid);
        queueMicrotask(() => proc.exit(0));
        return true;
      }
      const error: NodeJS.ErrnoException = new Error("kill ESRCH");
      error.code = "ESRCH";
      throw error;
    });
    await backend.stopBackend();
    expect(fetchCalls[0]?.url).toBe("http://127.0.0.1:8756/api/system/shutdown");
    expect(fetchCalls[0]?.init?.method).toBe("POST");
    expect(fetchCalls[0]?.init?.headers).toEqual({ "X-Assistant-Token": "secret" });
    expect(killCalls[0]).toEqual([-proc.pid, "SIGTERM"]);
    expect(killCalls.some(([, signal]) => signal === "SIGKILL")).toBe(false);
  });

  it("если процесс не вышел после SIGTERM — шлёт SIGKILL", async () => {
    vi.useFakeTimers();
    const backend = await loadBackend();
    await backend.startBackend();
    const proc = child(0);
    aliveGroups.add(proc.pid);
    const stopped = backend.stopBackend();
    await vi.advanceTimersByTimeAsync(3000);
    expect(killCalls.some(([pid, signal]) => pid === -proc.pid && signal === "SIGKILL")).toBe(true);
    await vi.advanceTimersByTimeAsync(2000);
    await expect(stopped).resolves.toBeUndefined();
    expect(process.stderr.write).toHaveBeenCalledWith("[backend] did not exit after SIGTERM, sending SIGKILL\n");
  });

  it("ждёт, пока выйдут и потомки в группе, и добивает их по таймауту", async () => {
    vi.useFakeTimers();
    const backend = await loadBackend();
    await backend.startBackend();
    const proc = child(0);
    aliveGroups.add(proc.pid);
    vi.mocked(process.kill).mockImplementation((pid: number, signal?: string | number) => {
      killCalls.push([pid, signal]);
      if (signal === "SIGTERM") {
        proc.exit(0);
      }
      if (signal === "SIGKILL") {
        aliveGroups.delete(proc.pid);
      }
      if (!aliveGroups.has(-pid)) {
        const error: NodeJS.ErrnoException = new Error("kill ESRCH");
        error.code = "ESRCH";
        throw error;
      }
      return true;
    });
    const stopped = backend.stopBackend();
    await vi.advanceTimersByTimeAsync(1500);
    expect(killCalls.filter(([, signal]) => signal === 0).length).toBeGreaterThan(5);
    expect(killCalls.some(([, signal]) => signal === "SIGKILL")).toBe(false);
    await vi.advanceTimersByTimeAsync(2000);
    await expect(stopped).resolves.toBeUndefined();
    expect(killCalls.some(([, signal]) => signal === "SIGKILL")).toBe(true);
  });

  it("сбой запроса завершения не мешает остановке", async () => {
    fetchFails = true;
    const backend = await loadBackend();
    await backend.startBackend();
    const proc = child(0);
    proc.exitCode = 0;
    await backend.stopBackend();
    expect(process.stderr.write).toHaveBeenCalledWith(expect.stringContaining("shutdown request failed"));
    expect(killCalls[0]).toEqual([-proc.pid, "SIGTERM"]);
  });

  it("повторные вызовы возвращают тот же промис, после остановки новый запуск запрещён", async () => {
    const backend = await loadBackend();
    await backend.startBackend();
    child(0).exitCode = 0;
    const first = backend.stopBackend();
    expect(backend.stopBackend()).toBe(first);
    await first;
    expect(fetchCalls).toHaveLength(1);
    await expect(backend.startBackend()).resolves.toBeNull();
    expect(mocks.spawnCalls).toHaveLength(1);
  });

  it("при EPERM на группу шлёт сигнал напрямую процессу", async () => {
    const backend = await loadBackend();
    await backend.startBackend();
    const proc = child(0);
    vi.mocked(process.kill).mockImplementation((pid: number, signal?: string | number) => {
      killCalls.push([pid, signal]);
      const error: NodeJS.ErrnoException = new Error("kill EPERM");
      error.code = signal === "SIGTERM" ? "EPERM" : "ESRCH";
      throw error;
    });
    proc.kill.mockImplementation(() => {
      proc.exitCode = 0;
      return true;
    });
    await backend.stopBackend();
    expect(proc.kill).toHaveBeenCalledWith("SIGTERM");
  });
});
