import { BrowserWindow, shell } from "electron";
import { decideNavigation, decideWindowOpen, NavigationDecision } from "./navigationGuard";

function openExternally(url: string): void {
  shell.openExternal(url).catch((error: unknown) => {
    console.error("shell.openExternal failed:", error);
  });
}

export function applyWindowSecurity(window: BrowserWindow, appUrl: string): void {
  const contents: Electron.WebContents = window.webContents;
  contents.setWindowOpenHandler((details: Electron.HandlerDetails): Electron.WindowOpenHandlerResponse => {
    if (decideWindowOpen(details.url) === "open-external") {
      openExternally(details.url);
    }
    return { action: "deny" };
  });
  contents.on("will-navigate", (event: Electron.Event, url: string) => {
    const decision: NavigationDecision = decideNavigation(url, appUrl);
    if (decision === "allow") {
      return;
    }
    event.preventDefault();
    if (decision === "open-external") {
      openExternally(url);
    }
  });
  contents.on("will-redirect", (event: Electron.Event, url: string) => {
    if (decideNavigation(url, appUrl) !== "allow") {
      event.preventDefault();
    }
  });
}
