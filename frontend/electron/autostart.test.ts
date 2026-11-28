import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

type AutostartModule = typeof import("./autostart");
type IpcHandler = (event: unknown, ...args: unknown[]) => unknown;

const mocks = vi.hoisted(() => ({
  files: new Map<string, { content: string; mode: number | undefined }>(),
  dirs: new Set<string>(),
  app: {
    isPackaged: false,
    openAtLogin: false,
  },
  handlers: new Map<string, (event: unknown, ...args: unknown[]) => unknown>(),
  setLoginItemSettings: vi.fn(),
}));

vi.mock("electron", () => {
  const app = {
    get isPackaged(): boolean {
      return mocks.app.isPackaged;
    },
    getAppPath: () => "/repo/frontend",
    getLoginItemSettings: () => ({ openAtLogin: mocks.app.openAtLogin }),
    setLoginItemSettings: (settings: { openAtLogin: boolean }) => {
      mocks.setLoginItemSettings(settings);
      mocks.app.openAtLogin = settings.openAtLogin;
    },
  };
  const ipcMain = {
    handle: (channel: string, handler: IpcHandler) => {
      mocks.handlers.set(channel, handler);
    },
  };
  return { app, ipcMain, default: { app, ipcMain } };
});

vi.mock("node:fs", () => {
  const promises = {
    access: async (file: string): Promise<void> => {
      if (!mocks.files.has(file)) {
        throw new Error(`ENOENT: ${file}`);
      }
    },
    mkdir: async (dir: string, options: { recursive: boolean }): Promise<void> => {
      void options;
      mocks.dirs.add(dir);
    },
    writeFile: async (file: string, content: string, options: { encoding: string; mode: number }): Promise<void> => {
      mocks.files.set(file, { content, mode: options.mode });
    },
    rm: async (file: string, options: { force: boolean }): Promise<void> => {
      if (!mocks.files.has(file) && !options.force) {
        throw new Error(`ENOENT: ${file}`);
      }
      mocks.files.delete(file);
    },
  };
  return { promises, default: { promises } };
});

const AUTOSTART_FILE = "/home/u/.config-test/autostart/nabve1.desktop";
const originalPlatform: NodeJS.Platform = process.platform;
const ENV_KEYS: readonly string[] = ["XDG_CONFIG_HOME", "APPIMAGE"];
const savedEnv: Record<string, string | undefined> = {};

function setPlatform(platform: NodeJS.Platform): void {
  Object.defineProperty(process, "platform", { configurable: true, value: platform });
}

async function loadAutostart(): Promise<AutostartModule> {
  vi.resetModules();
  return import("./autostart");
}

function execLine(): string {
  const content = mocks.files.get(AUTOSTART_FILE)?.content ?? "";
  return content.split("\n").find((line) => line.startsWith("Exec=")) ?? "";
}

beforeEach(() => {
  for (const key of ENV_KEYS) {
    savedEnv[key] = process.env[key];
    delete process.env[key];
  }
  process.env.XDG_CONFIG_HOME = "/home/u/.config-test";
  mocks.files.clear();
  mocks.dirs.clear();
  mocks.handlers.clear();
  mocks.app.isPackaged = false;
  mocks.app.openAtLogin = false;
  mocks.setLoginItemSettings.mockClear();
  setPlatform("linux");
});

afterEach(() => {
  setPlatform(originalPlatform);
  for (const key of ENV_KEYS) {
    if (savedEnv[key] === undefined) {
      delete process.env[key];
    } else {
      process.env[key] = savedEnv[key];
    }
  }
});

describe("автозапуск на Linux", () => {
  it("включение пишет .desktop в XDG autostart, выключение удаляет", async () => {
    const autostart = await loadAutostart();
    await expect(autostart.getAutostart()).resolves.toBe(false);
    await expect(autostart.setAutostart(true)).resolves.toBe(true);
    expect(mocks.dirs.has("/home/u/.config-test/autostart")).toBe(true);
    const entry = mocks.files.get(AUTOSTART_FILE);
    expect(entry?.mode).toBe(0o644);
    expect(entry?.content.startsWith("[Desktop Entry]\nType=Application\nName=NABVE1\n")).toBe(true);
    expect(entry?.content).toContain("Terminal=false");
    await expect(autostart.setAutostart(false)).resolves.toBe(false);
    expect(mocks.files.has(AUTOSTART_FILE)).toBe(false);
    await expect(autostart.setAutostart(false)).resolves.toBe(false);
  });

  it("в dev запускает electron с путём к приложению", async () => {
    const autostart = await loadAutostart();
    await autostart.setAutostart(true);
    expect(execLine()).toBe(`Exec="${process.execPath}" "/repo/frontend"`);
  });

  it("в собранном приложении — только исполняемый файл", async () => {
    mocks.app.isPackaged = true;
    const autostart = await loadAutostart();
    await autostart.setAutostart(true);
    expect(execLine()).toBe(`Exec="${process.execPath}"`);
  });

  it("для AppImage экранирует спецсимволы по спецификации Desktop Entry", async () => {
    process.env.APPIMAGE = '/opt/My "App" $HOME `x` 100%\\a.AppImage';
    const autostart = await loadAutostart();
    await autostart.setAutostart(true);
    expect(execLine()).toBe('Exec="/opt/My \\\\"App\\\\" \\\\$HOME \\\\`x\\\\` 100%%\\\\\\\\a.AppImage"');
  });

  it("без XDG_CONFIG_HOME использует ~/.config", async () => {
    delete process.env.XDG_CONFIG_HOME;
    const os = await import("node:os");
    const autostart = await loadAutostart();
    await autostart.setAutostart(true);
    expect(mocks.files.has(`${os.homedir()}/.config/autostart/nabve1.desktop`)).toBe(true);
  });
});

describe("автозапуск на других ОС", () => {
  it("использует login item settings", async () => {
    setPlatform("win32");
    const autostart = await loadAutostart();
    await expect(autostart.setAutostart(true)).resolves.toBe(true);
    expect(mocks.setLoginItemSettings).toHaveBeenCalledWith({ openAtLogin: true });
    await expect(autostart.getAutostart()).resolves.toBe(true);
    expect(mocks.files.size).toBe(0);
  });
});

describe("registerAutostartIpc", () => {
  it("регистрирует каналы и приводит аргумент к boolean", async () => {
    const autostart = await loadAutostart();
    autostart.registerAutostartIpc();
    expect([...mocks.handlers.keys()].sort()).toEqual(["autostart-get", "autostart-set"]);
    await expect(mocks.handlers.get("autostart-set")?.({}, "yes")).resolves.toBe(true);
    await expect(mocks.handlers.get("autostart-get")?.({})).resolves.toBe(true);
    await expect(mocks.handlers.get("autostart-set")?.({}, 0)).resolves.toBe(false);
  });
});
