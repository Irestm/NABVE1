const EXTERNAL_PROTOCOLS: ReadonlySet<string> = new Set<string>(["http:", "https:"]);

export type NavigationDecision = "allow" | "open-external" | "deny";

function parseUrl(value: string): URL | null {
  try {
    return new URL(value);
  } catch {
    return null;
  }
}

function normalizeFilePath(url: URL): string {
  try {
    return decodeURIComponent(url.pathname).toLowerCase();
  } catch {
    return url.pathname.toLowerCase();
  }
}

export function isExternalWebUrl(value: string): boolean {
  const url: URL | null = parseUrl(value);
  return url !== null && EXTERNAL_PROTOCOLS.has(url.protocol) && url.hostname.length > 0;
}

export function isAppNavigation(target: string, appUrl: string): boolean {
  const targetUrl: URL | null = parseUrl(target);
  const appLocation: URL | null = parseUrl(appUrl);
  if (targetUrl === null || appLocation === null) {
    return false;
  }
  if (appLocation.protocol === "file:") {
    return targetUrl.protocol === "file:" && normalizeFilePath(targetUrl) === normalizeFilePath(appLocation);
  }
  if (!EXTERNAL_PROTOCOLS.has(appLocation.protocol)) {
    return false;
  }
  return targetUrl.origin === appLocation.origin;
}

export function decideNavigation(target: string, appUrl: string): NavigationDecision {
  if (isAppNavigation(target, appUrl)) {
    return "allow";
  }
  return isExternalWebUrl(target) ? "open-external" : "deny";
}

export function decideWindowOpen(target: string): NavigationDecision {
  return isExternalWebUrl(target) ? "open-external" : "deny";
}
