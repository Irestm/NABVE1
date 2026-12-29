import { contextBridge, ipcRenderer } from "electron";

const BACKEND_BASE_URL = "http://127.0.0.1:8756";

const API_TOKEN_ARG_PREFIX = "--api-token=";

function readApiToken(): string {
  const arg = process.argv.find((value) => value.startsWith(API_TOKEN_ARG_PREFIX));
  return arg ? arg.slice(API_TOKEN_ARG_PREFIX.length) : "";
}

const teleprompter = {
  displays: () => ipcRenderer.invoke("teleprompter-displays") as Promise<unknown>,
  open: (options: unknown) => ipcRenderer.invoke("teleprompter-open", options) as Promise<boolean>,
  close: () => ipcRenderer.send("teleprompter-close"),
  toggleFullscreen: () => ipcRenderer.send("teleprompter-fullscreen"),
  resize: (size: unknown) => ipcRenderer.send("teleprompter-resize", size),
  send: (payload: unknown) => ipcRenderer.send("teleprompter-message", payload),
  onMessage: (callback: (payload: unknown) => void): (() => void) => {
    const listener = (_event: Electron.IpcRendererEvent, payload: unknown): void => callback(payload);
    ipcRenderer.on("teleprompter-message", listener);
    return () => {
      ipcRenderer.removeListener("teleprompter-message", listener);
    };
  },
};

contextBridge.exposeInMainWorld("assistantAPI", {
  teleprompter,
  backendBaseUrl: BACKEND_BASE_URL,
  apiToken: readApiToken(),
  setRecordingActive: (active: boolean) => {
    ipcRenderer.send("meeting-recording-active-changed", active);
  },
  setInterfaceLanguage: (language: string) => {
    ipcRenderer.send("interface-language-changed", language);
  },
  pickExecutablePath: () => ipcRenderer.invoke("pick-executable") as Promise<string | null>,
  pickVideoPath: () => ipcRenderer.invoke("pick-video") as Promise<string | null>,
  getAutostart: () => ipcRenderer.invoke("autostart-get") as Promise<boolean>,
  setAutostart: (enabled: boolean) => ipcRenderer.invoke("autostart-set", enabled) as Promise<boolean>,
  onWindowActiveChanged: (callback: (active: boolean) => void): (() => void) => {
    const listener = (_event: Electron.IpcRendererEvent, active: boolean): void => callback(Boolean(active));
    ipcRenderer.on("window-active-changed", listener);
    return () => {
      ipcRenderer.removeListener("window-active-changed", listener);
    };
  },
});
