import { app, BrowserWindow, desktopCapturer, dialog, ipcMain, session, shell } from "electron";
import { autoUpdater } from "electron-updater";
import { randomBytes } from "node:crypto";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { registerAutostartIpc } from "./autostart";
import { isExternalBackend, startBackend, stopBackend } from "./backend";
import { startPowerSourceSync } from "./powerSource";
import { isDesktopLanguage, message, setDesktopLanguage } from "./messages";
import { getSetupLogPath, needsSetup, runSetup } from "./setup";
import { createSetupWindow, sendSetupError, sendSetupProgress } from "./setupWindow";
import { registerTeleprompter } from "./teleprompter";
import { createTray, TrayHandle } from "./tray";
import { BACKEND_BASE_URL, BACKEND_HOST, BACKEND_PORT, DEV_SERVER_URL } from "./config";
import { isPortFree } from "./portCheck";
import { applyWindowSecurity } from "./windowSecurity";

app.setName("NABVE1");

if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  const isDev = !app.isPackaged;

  const apiToken = randomBytes(32).toString("hex");
  process.env.ASSISTANT_API_TOKEN = apiToken;

  const DEFAULT_WINDOW_WIDTH = 360;
  const DEFAULT_WINDOW_HEIGHT = 560;
  const MIN_WINDOW_WIDTH = 300;
  const MIN_WINDOW_HEIGHT = 420;
  const UI_VISIBILITY_POLL_INTERVAL_MS = 1000;

  let mainWindow: BrowserWindow | null = null;
  let trayHandle: TrayHandle | null = null;
  let visibilityPollTimer: NodeJS.Timeout | null = null;
  let isQuitting = false;
  let shutdownStarted = false;
  let backendStopped = false;
  let stopPowerSourceSync: (() => void) | null = null;
  let meetingRecordingActive = false;

  ipcMain.on("meeting-recording-active-changed", (_event, active: boolean) => {
    meetingRecordingActive = Boolean(active);
    if (mainWindow && !mainWindow.isDestroyed()) {
      mainWindow.webContents.setBackgroundThrottling(!meetingRecordingActive);
    }
  });

  ipcMain.on("interface-language-changed", (_event, language: unknown) => {
    if (isDesktopLanguage(language)) {
      setDesktopLanguage(language);
      trayHandle?.refreshLabels();
    }
  });

  ipcMain.handle("pick-executable", async () => {
    const options: Electron.OpenDialogOptions = { properties: ["openFile"] };
    const result = mainWindow
      ? await dialog.showOpenDialog(mainWindow, options)
      : await dialog.showOpenDialog(options);
    if (result.canceled || result.filePaths.length === 0) {
      return null;
    }
    return result.filePaths[0];
  });

  ipcMain.handle("pick-video", async () => {
    const options: Electron.OpenDialogOptions = {
      properties: ["openFile"],
      filters: [{ name: message("videoFiles"), extensions: ["mkv", "mp4", "avi", "mov", "webm", "m4v", "ts", "wmv", "flv"] }],
    };
    const result = mainWindow
      ? await dialog.showOpenDialog(mainWindow, options)
      : await dialog.showOpenDialog(options);
    if (result.canceled || result.filePaths.length === 0) {
      return null;
    }
    return result.filePaths[0];
  });

  registerAutostartIpc();

  registerTeleprompter({
    apiToken,
    appUrl: isDev ? DEV_SERVER_URL : pathToFileURL(path.join(__dirname, "..", "dist", "index.html")).href,
    getMainWindow: () => mainWindow,
  });

  function confirmQuitDuringActiveRecording(): boolean {
    const options: Electron.MessageBoxSyncOptions = {
      type: "warning",
      buttons: [message("cancel"), message("closeAnyway")],
      defaultId: 0,
      cancelId: 0,
      title: message("recordingTitle"),
      message: message("recordingMessage"),
    };
    const choice = mainWindow
      ? dialog.showMessageBoxSync(mainWindow, options)
      : dialog.showMessageBoxSync(options);
    return choice === 1;
  }

  async function confirmScreenAndAudioCapture(): Promise<boolean> {
    const options: Electron.MessageBoxOptions = {
      type: "question",
      buttons: [message("cancel"), message("allow")],
      defaultId: 1,
      cancelId: 0,
      title: message("captureTitle"),
      message: message("captureMessage"),
    };
    const { response } = mainWindow
      ? await dialog.showMessageBox(mainWindow, options)
      : await dialog.showMessageBox(options);
    return response === 1;
  }

  function registerMeetingDisplayMediaHandler(): void {
    session.defaultSession.setDisplayMediaRequestHandler(
      (_request, callback) => {
        void (async () => {
          const allowed = await confirmScreenAndAudioCapture();
          if (!allowed) {
            callback({});
            return;
          }
          try {
            const sources = await desktopCapturer.getSources({ types: ["window", "screen"] });
            callback(sources.length > 0 ? { video: sources[0], audio: "loopback" } : {});
          } catch (error) {
            console.error("desktopCapturer.getSources failed:", error);
            callback({});
          }
        })();
      },
      { useSystemPicker: true },
    );
  }

  function createStatusWindow(): BrowserWindow {
    const window = new BrowserWindow({
      width: DEFAULT_WINDOW_WIDTH,
      height: DEFAULT_WINDOW_HEIGHT,
      minWidth: MIN_WINDOW_WIDTH,
      minHeight: MIN_WINDOW_HEIGHT,
      resizable: true,
      fullscreenable: false,
      skipTaskbar: true,
      show: false,
      autoHideMenuBar: true,
      backgroundColor: "#0d1117",
      icon: path.join(__dirname, "..", "assets", "icons", "window.png"),
      webPreferences: {
        preload: path.join(__dirname, "preload.js"),
        contextIsolation: true,
        nodeIntegration: false,
        sandbox: true,
        backgroundThrottling: true,
        additionalArguments: [`--api-token=${apiToken}`],
      },
    });

    const productionIndexPath: string = path.join(__dirname, "..", "dist", "index.html");
    applyWindowSecurity(window, isDev ? DEV_SERVER_URL : pathToFileURL(productionIndexPath).href);
    if (isDev) {
      void window.loadURL(DEV_SERVER_URL);
    } else {
      void window.loadFile(productionIndexPath);
    }

    window.on("close", (event: Electron.Event) => {
      if (!isQuitting) {
        event.preventDefault();
        app.quit();
      }
    });

    const sendWindowActive = (active: boolean): void => {
      if (!window.isDestroyed()) {
        window.webContents.send("window-active-changed", active);
      }
    };
    window.on("hide", () => sendWindowActive(false));
    window.on("minimize", () => sendWindowActive(false));
    window.on("show", () => sendWindowActive(true));
    window.on("restore", () => sendWindowActive(true));

    window.webContents.on("before-input-event", (event: Electron.Event, input: Electron.Input) => {
      const quitShortcut =
        input.type === "keyDown" && (input.control || input.meta) && !input.alt && !input.shift && input.code === "KeyQ";
      if (quitShortcut) {
        event.preventDefault();
        app.quit();
      }
    });

    return window;
  }

  function waitForWindowPainted(window: BrowserWindow): Promise<void> {
    return new Promise((resolve) => {
      window.once("ready-to-show", () => resolve());
    });
  }

  const BACKEND_READY_POLL_INTERVAL_MS = 200;
  const BACKEND_READY_TIMEOUT_MS = 20000;

  async function waitForBackendReady(): Promise<void> {
    const deadline = Date.now() + BACKEND_READY_TIMEOUT_MS;
    while (Date.now() < deadline) {
      try {
        const response = await fetch(`${BACKEND_BASE_URL}/api/status`, {
          headers: { "X-Assistant-Token": apiToken },
        });
        if (response.ok) {
          return;
        }
      } catch {
      }
      await new Promise((resolve) => setTimeout(resolve, BACKEND_READY_POLL_INTERVAL_MS));
    }
    process.stderr.write(`[main] Backend did not become ready within ${BACKEND_READY_TIMEOUT_MS}ms\n`);
  }

  function setAlwaysOnTop(enabled: boolean): void {
    mainWindow?.setAlwaysOnTop(enabled);
  }

  function stopUiVisibilityPolling(): void {
    if (visibilityPollTimer) {
      clearInterval(visibilityPollTimer);
      visibilityPollTimer = null;
    }
  }

  function startUiVisibilityPolling(): void {
    visibilityPollTimer = setInterval(() => {
      void fetch(`${BACKEND_BASE_URL}/api/ui/visibility_request`, {
        headers: { "X-Assistant-Token": apiToken },
      })
        .then((response) => (response.ok ? response.json() : null))
        .then((raw: unknown) => {
          const body = raw as { action?: string | null } | null;
          if (!mainWindow || !body?.action) {
            return;
          }
          if (body.action === "show") {
            mainWindow.show();
            mainWindow.focus();
            trayHandle?.setHiddenIndicator(false);
          } else if (body.action === "hide") {
            mainWindow.hide();
            trayHandle?.setHiddenIndicator(true);
          }
        })
        .catch(() => {
        });
    }, UI_VISIBILITY_POLL_INTERVAL_MS);
  }

  async function waitForFreeBackendPort(): Promise<boolean> {
    while (!isExternalBackend() && !(await isPortFree(BACKEND_HOST, BACKEND_PORT))) {
      const { response } = await dialog.showMessageBox({
        type: "warning",
        title: message("portBusyTitle"),
        message: message("portBusyTitle"),
        detail: message("portBusyMessage"),
        buttons: [message("retry"), message("trayQuit")],
        defaultId: 0,
        cancelId: 1,
        noLink: true,
      });
      if (response !== 0) {
        return false;
      }
    }
    return true;
  }

  async function launchNormally(): Promise<void> {
    if (!(await waitForFreeBackendPort())) {
      app.quit();
      return;
    }
    await startBackend();
    if (shutdownStarted) {
      return;
    }
    mainWindow = createStatusWindow();
    trayHandle = createTray(mainWindow, setAlwaysOnTop);
    startUiVisibilityPolling();
    registerMeetingDisplayMediaHandler();

    const window = mainWindow;
    await Promise.all([waitForWindowPainted(window), waitForBackendReady()]);
    if (shutdownStarted) {
      return;
    }
    stopPowerSourceSync = startPowerSourceSync(apiToken);
    window.show();
  }

  async function runSetupFlow(): Promise<void> {
    const setupWindow = createSetupWindow();

    async function attempt(): Promise<void> {
      try {
        await runSetup((progress) => sendSetupProgress(setupWindow, progress));
        await launchNormally();
        setupWindow.close();
      } catch (error) {
        sendSetupError(setupWindow, error instanceof Error ? error.message : String(error));
      }
    }

    ipcMain.on("setup-retry", () => void attempt());
    ipcMain.on("setup-open-log", () => void shell.openPath(getSetupLogPath()));

    await attempt();
  }

  const AUTO_UPDATE_RECHECK_INTERVAL_MS = 6 * 60 * 60 * 1000;

  function initAutoUpdate(): void {
    if (!app.isPackaged) {
      return;
    }
    autoUpdater.autoDownload = true;
    autoUpdater.on("error", (error: Error) => {
      process.stderr.write(`[main] auto-update error: ${error?.message ?? String(error)}\n`);
    });
    autoUpdater.on("update-downloaded", (info: { version: string }) => {
      process.stderr.write(`[main] auto-update: ${info.version} downloaded, installs on quit\n`);
    });
    const check = (): void => {
      void autoUpdater.checkForUpdates().catch(() => {
      });
    };
    check();
    setInterval(check, AUTO_UPDATE_RECHECK_INTERVAL_MS);
  }

  app
    .whenReady()
    .then(async () => {
      if (app.isPackaged && (await needsSetup())) {
        await runSetupFlow();
      } else {
        await launchNormally();
      }
      initAutoUpdate();
    })
    .catch((error: unknown) => {
      const message = error instanceof Error ? error.message : String(error);
      process.stderr.write(`[main] Fatal error during startup: ${message}\n`);
      dialog.showErrorBox("NABVE1 failed to start", message);
      app.quit();
    });

  app.on("second-instance", () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) {
        mainWindow.restore();
      }
      mainWindow.show();
      mainWindow.focus();
    }
  });

  async function shutdownAndExit(): Promise<void> {
    if (shutdownStarted) {
      return;
    }
    shutdownStarted = true;
    isQuitting = true;
    stopUiVisibilityPolling();
    stopPowerSourceSync?.();
    stopPowerSourceSync = null;
    trayHandle?.tray.destroy();
    trayHandle = null;
    if (mainWindow && !mainWindow.isDestroyed()) {
      mainWindow.hide();
    }
    try {
      await stopBackend();
    } catch (error: unknown) {
      process.stderr.write(`[main] Backend shutdown failed: ${String(error)}\n`);
    }
    backendStopped = true;
    app.quit();
  }

  app.on("before-quit", (event: Electron.Event) => {
    if (backendStopped) {
      return;
    }
    event.preventDefault();
    if (shutdownStarted) {
      return;
    }
    if (meetingRecordingActive && !confirmQuitDuringActiveRecording()) {
      return;
    }
    void shutdownAndExit();
  });

  const terminationSignals: NodeJS.Signals[] = ["SIGTERM", "SIGINT", "SIGHUP"];
  for (const signal of terminationSignals) {
    process.on(signal, () => {
      process.stderr.write(`[main] Received ${signal}, shutting down\n`);
      void shutdownAndExit();
    });
  }

  app.on("window-all-closed", () => {
    app.quit();
  });

  app.on("activate", () => {
    if (mainWindow) {
      mainWindow.show();
    }
  });
}
