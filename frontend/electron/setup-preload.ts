import { contextBridge, ipcRenderer } from "electron";
import type { SetupProgress } from "./setup";

contextBridge.exposeInMainWorld("setupAPI", {
  onProgress: (callback: (progress: SetupProgress) => void) => {
    ipcRenderer.on("setup-progress", (_event, progress: SetupProgress) => callback(progress));
  },
  onError: (callback: (message: string) => void) => {
    ipcRenderer.on("setup-error", (_event, message: string) => callback(message));
  },
  retry: () => ipcRenderer.send("setup-retry"),
  openLog: () => ipcRenderer.send("setup-open-log"),
});
