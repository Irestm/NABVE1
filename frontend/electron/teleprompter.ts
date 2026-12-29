import { BrowserWindow, ipcMain, powerSaveBlocker, screen } from "electron";
import path from "node:path";
import { applyWindowSecurity } from "./windowSecurity";

const WINDOW_SHARE = 0.6;
const MIN_WIDTH = 320;
const MIN_HEIGHT = 200;
const MAX_SIDE = 16384;

interface TeleprompterContext {
  apiToken: string;
  appUrl: string;
  getMainWindow: () => BrowserWindow | null;
}

interface CopyOptions {
  displayId: number;
  mirror: boolean;
}

interface OpenOptions {
  scriptId: number;
  displayId: number | null;
  fullscreen: boolean;
  alwaysOnTop: boolean;
  copies: CopyOptions[];
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

export function parseOpenOptions(value: unknown): OpenOptions | null {
  if (!isRecord(value) || !Number.isInteger(value.scriptId) || Number(value.scriptId) <= 0) {
    return null;
  }
  const copies = new Map<number, CopyOptions>();
  for (const copy of Array.isArray(value.copies) ? (value.copies as unknown[]) : []) {
    if (isRecord(copy) && typeof copy.displayId === "number") {
      copies.set(copy.displayId, { displayId: copy.displayId, mirror: copy.mirror === true });
    }
  }
  return {
    scriptId: Number(value.scriptId),
    displayId: typeof value.displayId === "number" ? value.displayId : null,
    fullscreen: value.fullscreen === true,
    alwaysOnTop: value.alwaysOnTop === true,
    copies: [...copies.values()],
  };
}

export function windowBounds(area: Electron.Rectangle): Electron.Rectangle {
  const width = Math.max(MIN_WIDTH, Math.round(area.width * WINDOW_SHARE));
  const height = Math.max(MIN_HEIGHT, Math.round(area.height * WINDOW_SHARE));
  return { x: area.x + Math.round((area.width - width) / 2), y: area.y, width, height };
}

export function registerTeleprompter({ apiToken, appUrl, getMainWindow }: TeleprompterContext): void {
  let mainPrompter: BrowserWindow | null = null;
  let copies: BrowserWindow[] = [];
  let blocker: number | null = null;

  function broadcast(payload: unknown, sender: Electron.WebContents | null): void {
    for (const window of [getMainWindow(), mainPrompter, ...copies]) {
      if (window && !window.isDestroyed() && window.webContents !== sender) {
        window.webContents.send("teleprompter-message", payload);
      }
    }
  }

  function createWindow(display: Electron.Display, fullscreen: boolean, query: Record<string, string>): BrowserWindow {
    const window = new BrowserWindow({
      ...windowBounds(display.workArea),
      frame: false,
      transparent: true,
      backgroundColor: "#00000000",
      show: false,
      fullscreenable: true,
      icon: path.join(__dirname, "..", "assets", "icons", "window.png"),
      webPreferences: {
        preload: path.join(__dirname, "preload.js"),
        contextIsolation: true,
        nodeIntegration: false,
        sandbox: true,
        backgroundThrottling: false,
        additionalArguments: [`--api-token=${apiToken}`],
      },
    });
    applyWindowSecurity(window, appUrl);
    window.once("ready-to-show", () => {
      if (fullscreen) {
        window.setFullScreen(true);
      }
      window.show();
    });
    const url = new URL(appUrl);
    url.search = new URLSearchParams({ view: "teleprompter", ...query }).toString();
    window.loadURL(url.href).catch((error: unknown) => {
      if (!window.isDestroyed()) {
        console.error("Failed to load the teleprompter window:", error);
      }
    });
    return window;
  }

  function closeAll(): void {
    const windows = [mainPrompter, ...copies];
    mainPrompter = null;
    copies = [];
    for (const window of windows) {
      if (window && !window.isDestroyed()) {
        window.destroy();
      }
    }
    if (blocker !== null) {
      powerSaveBlocker.stop(blocker);
      blocker = null;
    }
  }

  function open(options: OpenOptions): void {
    closeAll();
    const displays = screen.getAllDisplays();
    const find = (id: number | null): Electron.Display | undefined => displays.find((display) => display.id === id);
    const target = find(options.displayId) ?? screen.getPrimaryDisplay();
    const script = String(options.scriptId);
    const prompter = createWindow(target, options.fullscreen, { script });
    prompter.setAlwaysOnTop(options.alwaysOnTop, "screen-saver");
    prompter.on("closed", () => {
      if (mainPrompter === prompter) {
        closeAll();
        broadcast({ type: "closed" }, null);
      }
    });
    mainPrompter = prompter;
    copies = options.copies.flatMap((copy) => {
      const display = find(copy.displayId);
      return display && display.id !== target.id
        ? [createWindow(display, true, { script, role: "copy", mirror: copy.mirror ? "1" : "0" })]
        : [];
    });
    blocker = powerSaveBlocker.start("prevent-display-sleep");
  }

  ipcMain.handle("teleprompter-displays", () => {
    const primary = screen.getPrimaryDisplay().id;
    return screen.getAllDisplays().map((display) => ({
      id: display.id,
      label: display.label,
      width: display.size.width,
      height: display.size.height,
      primary: display.id === primary,
    }));
  });

  ipcMain.handle("teleprompter-open", (_event, value: unknown): boolean => {
    const options = parseOpenOptions(value);
    if (options) {
      open(options);
    }
    return options !== null;
  });

  ipcMain.on("teleprompter-close", () => {
    if (mainPrompter) {
      closeAll();
      broadcast({ type: "closed" }, null);
    }
  });

  ipcMain.on("teleprompter-fullscreen", () => {
    mainPrompter?.setFullScreen(!mainPrompter.isFullScreen());
  });

  ipcMain.on("teleprompter-resize", (_event, size: unknown) => {
    if (!mainPrompter || mainPrompter.isFullScreen() || !isRecord(size)) {
      return;
    }
    const { width, height } = size;
    if (Number.isInteger(width) && Number.isInteger(height)) {
      const [x, y] = mainPrompter.getPosition();
      mainPrompter.setBounds({
        x,
        y,
        width: Math.min(Math.max(Number(width), MIN_WIDTH), MAX_SIDE),
        height: Math.min(Math.max(Number(height), MIN_HEIGHT), MAX_SIDE),
      });
    }
  });

  ipcMain.on("teleprompter-message", (event, payload: unknown) => broadcast(payload, event.sender));
}
