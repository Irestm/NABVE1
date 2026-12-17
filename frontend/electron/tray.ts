import { app, BrowserWindow, Menu, Tray } from "electron";
import path from "node:path";
import { message } from "./messages";

export interface TrayHandle {
  tray: Tray;
  setHiddenIndicator: (hidden: boolean) => void;
  refreshLabels: () => void;
}

const ICONS_DIR = path.join(__dirname, "..", "assets", "icons");

export function createTray(window: BrowserWindow, setAlwaysOnTop: (enabled: boolean) => void): TrayHandle {
  const idleIconPath = path.join(ICONS_DIR, "tray-idle.png");
  const hiddenIconPath = path.join(ICONS_DIR, "tray-hidden.png");
  const tray = new Tray(idleIconPath);
  tray.setToolTip("NABVE");

  function setHiddenIndicator(hidden: boolean): void {
    tray.setImage(hidden ? hiddenIconPath : idleIconPath);
  }

  let alwaysOnTop = false;

  function refreshLabels(): void {
    const contextMenu = Menu.buildFromTemplate([
      {
        label: message("trayShow"),
        click: () => {
          window.show();
          window.focus();
          setHiddenIndicator(false);
        },
      },
      {
        label: message("trayHide"),
        click: () => {
          window.hide();
          setHiddenIndicator(true);
        },
      },
      { type: "separator" },
      {
        label: message("trayOnTop"),
        type: "checkbox",
        checked: alwaysOnTop,
        click: (menuItem) => {
          alwaysOnTop = menuItem.checked;
          setAlwaysOnTop(alwaysOnTop);
        },
      },
      { type: "separator" },
      {
        label: message("trayQuit"),
        click: () => {
          app.quit();
        },
      },
    ]);
    tray.setContextMenu(contextMenu);
  }

  refreshLabels();
  tray.on("click", () => {
    if (window.isVisible()) {
      window.hide();
      setHiddenIndicator(true);
    } else {
      window.show();
      window.focus();
      setHiddenIndicator(false);
    }
  });

  return { tray, setHiddenIndicator, refreshLabels };
}
