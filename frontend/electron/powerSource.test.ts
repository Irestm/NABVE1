import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

type PowerSourceModule = typeof import("./powerSource");
type PowerHandler = () => void;

const mocks = vi.hoisted(() => ({
  files: new Map<string, string>(),
  dirMissing: false,
  macOnBattery: false,
  handlers: new Map<string, Set<() => void>>(),
}));

vi.mock("electron", () => {
  const powerMonitor = {
    isOnBatteryPower: () => mocks.macOnBattery,
    on: (event: string, handler: PowerHandler) => {
      const set = mocks.handlers.get(event) ?? new Set<PowerHandler>();
      set.add(handler);
      mocks.handlers.set(event, set);
    },
    off: (event: string, handler: PowerHandler) => {
      mocks.handlers.get(event)?.delete(handler);
    },
  };
  return { powerMonitor, default: { powerMonitor } };
});

vi.mock("node:fs", () => {
  const readdirSync = (dir: string): string[] => {
    if (mocks.dirMissing) {
      throw new Error(`ENOENT: ${dir}`);
    }
    const prefix = `${dir}/`;
    const names = new Set<string>();
    for (const key of mocks.files.keys()) {
      if (key.startsWith(prefix)) {
        names.add(key.slice(prefix.length).split("/")[0] ?? "");
      }
    }
    return [...names];
  };
  const readFileSync = (file: string): string => {
    const value = mocks.files.get(file);
    if (value === undefined) {
      throw new Error(`ENOENT: ${file}`);
    }
    return value;
  };
  return { readdirSync, readFileSync, default: { readdirSync, readFileSync } };
});

const SUPPLY_DIR = "/sys/class/power_supply";
const originalPlatform: NodeJS.Platform = process.platform;

let fetchBodies: Array<{ url: string; body: unknown; headers: unknown }>;

function supply(name: string, attributes: Record<string, string>): void {
  for (const [key, value] of Object.entries(attributes)) {
    mocks.files.set(`${SUPPLY_DIR}/${name}/${key}`, `${value}\n`);
  }
}

function setPlatform(platform: NodeJS.Platform): void {
  Object.defineProperty(process, "platform", { configurable: true, value: platform });
}

async function loadPowerSource(): Promise<PowerSourceModule> {
  vi.resetModules();
  return import("./powerSource");
}

function emitPower(event: string): void {
  for (const handler of mocks.handlers.get(event) ?? []) {
    handler();
  }
}

beforeEach(() => {
  mocks.files.clear();
  mocks.handlers.clear();
  mocks.dirMissing = false;
  mocks.macOnBattery = false;
  fetchBodies = [];
  setPlatform("linux");
  vi.spyOn(process.stderr, "write").mockImplementation(() => true);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      fetchBodies.push({ url: String(input), body: JSON.parse(String(init?.body)), headers: init?.headers });
      return new Response("{}", { status: 200 });
    }),
  );
});

afterEach(() => {
  setPlatform(originalPlatform);
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("isOnBatteryPower на Linux", () => {
  it("батарея без сети — от батареи", async () => {
    supply("BAT0", { type: "Battery", scope: "System" });
    supply("AC", { type: "Mains", online: "0" });
    const { isOnBatteryPower } = await loadPowerSource();
    expect(isOnBatteryPower()).toBe(true);
  });

  it("подключённая сеть или USB-C — не от батареи", async () => {
    supply("BAT0", { type: "Battery" });
    supply("ucsi-source-psy-USBC000:001", { type: "USB", online: "1" });
    const { isOnBatteryPower } = await loadPowerSource();
    expect(isOnBatteryPower()).toBe(false);
  });

  it("батарея мыши (scope=Device) не считается батареей ноутбука", async () => {
    supply("hidpp_battery_0", { type: "Battery", scope: "Device" });
    const { isOnBatteryPower } = await loadPowerSource();
    expect(isOnBatteryPower()).toBe(false);
  });

  it("десктоп без батареи и без каталога — не от батареи", async () => {
    const { isOnBatteryPower } = await loadPowerSource();
    expect(isOnBatteryPower()).toBe(false);
    mocks.dirMissing = true;
    expect(isOnBatteryPower()).toBe(false);
  });

  it("на других ОС спрашивает powerMonitor", async () => {
    setPlatform("darwin");
    mocks.macOnBattery = true;
    const { isOnBatteryPower } = await loadPowerSource();
    expect(isOnBatteryPower()).toBe(true);
  });
});

describe("startPowerSourceSync", () => {
  it("на Linux сразу сообщает источник и опрашивает раз в 15 с, шлёт только изменения", async () => {
    vi.useFakeTimers();
    supply("BAT0", { type: "Battery" });
    supply("AC", { type: "Mains", online: "1" });
    const { startPowerSourceSync } = await loadPowerSource();
    const stop = startPowerSourceSync("tok");
    await vi.advanceTimersByTimeAsync(0);
    expect(fetchBodies).toEqual([
      { url: "http://127.0.0.1:8756/api/power/source", body: { on_battery: false }, headers: { "Content-Type": "application/json", "X-Assistant-Token": "tok" } },
    ]);
    await vi.advanceTimersByTimeAsync(15000);
    expect(fetchBodies).toHaveLength(1);
    supply("AC", { online: "0" });
    await vi.advanceTimersByTimeAsync(15000);
    expect(fetchBodies.map((item) => item.body)).toEqual([{ on_battery: false }, { on_battery: true }]);
    stop();
    supply("AC", { online: "1" });
    await vi.advanceTimersByTimeAsync(60000);
    expect(fetchBodies).toHaveLength(2);
  });

  it("на других ОС подписывается на события powerMonitor и отписывается", async () => {
    setPlatform("win32");
    const { startPowerSourceSync } = await loadPowerSource();
    const stop = startPowerSourceSync("tok");
    emitPower("on-battery");
    emitPower("on-ac");
    await vi.waitFor(() => expect(fetchBodies).toHaveLength(3));
    expect(fetchBodies.map((item) => item.body)).toEqual([{ on_battery: false }, { on_battery: true }, { on_battery: false }]);
    stop();
    expect(mocks.handlers.get("on-battery")?.size).toBe(0);
    expect(mocks.handlers.get("on-ac")?.size).toBe(0);
  });

  it("ошибка бэкенда только пишется в stderr", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(new Response("{}", { status: 503 }));
    const { startPowerSourceSync } = await loadPowerSource();
    const stop = startPowerSourceSync("tok");
    await vi.waitFor(() =>
      expect(process.stderr.write).toHaveBeenCalledWith("[power] PUT /api/power/source failed with status 503\n"),
    );
    stop();
  });

  it("сетевой сбой не выбрасывается наружу", async () => {
    vi.mocked(fetch).mockRejectedValueOnce(new TypeError("connect ECONNREFUSED"));
    const { startPowerSourceSync } = await loadPowerSource();
    const stop = startPowerSourceSync("tok");
    await vi.waitFor(() =>
      expect(process.stderr.write).toHaveBeenCalledWith(expect.stringContaining("connect ECONNREFUSED")),
    );
    stop();
  });
});
