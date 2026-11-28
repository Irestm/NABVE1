import { describe, expect, it } from "vitest";
import { decideNavigation, decideWindowOpen, isAppNavigation, isExternalWebUrl } from "./navigationGuard";

const DEV_APP_URL: string = "http://127.0.0.1:5173";
const PROD_APP_URL: string = "file:///opt/NABVE1/resources/app.asar/dist/index.html";

describe("isExternalWebUrl", () => {
  it("accepts http and https", () => {
    expect(isExternalWebUrl("https://example.com/path?q=1")).toBe(true);
    expect(isExternalWebUrl("http://example.com")).toBe(true);
  });

  it("rejects other schemes and garbage", () => {
    expect(isExternalWebUrl("javascript:alert(1)")).toBe(false);
    expect(isExternalWebUrl("file:///etc/passwd")).toBe(false);
    expect(isExternalWebUrl("data:text/html,<script>1</script>")).toBe(false);
    expect(isExternalWebUrl("vscode://open")).toBe(false);
    expect(isExternalWebUrl("mailto:a@b.c")).toBe(false);
    expect(isExternalWebUrl("not a url")).toBe(false);
    expect(isExternalWebUrl("")).toBe(false);
  });
});

describe("isAppNavigation", () => {
  it("allows the dev server origin only", () => {
    expect(isAppNavigation("http://127.0.0.1:5173/some/route", DEV_APP_URL)).toBe(true);
    expect(isAppNavigation("http://127.0.0.1:5174/", DEV_APP_URL)).toBe(false);
    expect(isAppNavigation("http://localhost:5173/", DEV_APP_URL)).toBe(false);
    expect(isAppNavigation("https://127.0.0.1:5173/", DEV_APP_URL)).toBe(false);
    expect(isAppNavigation("http://127.0.0.1.evil.tld:5173/", DEV_APP_URL)).toBe(false);
  });

  it("allows only the packaged index file", () => {
    expect(isAppNavigation(`${PROD_APP_URL}#settings`, PROD_APP_URL)).toBe(true);
    expect(isAppNavigation(`${PROD_APP_URL}?a=1`, PROD_APP_URL)).toBe(true);
    expect(isAppNavigation("file:///etc/passwd", PROD_APP_URL)).toBe(false);
    expect(isAppNavigation("https://evil.tld/opt/NABVE1/resources/app.asar/dist/index.html", PROD_APP_URL)).toBe(false);
  });

  it("matches percent-encoded and case-differing file paths", () => {
    const appUrl: string = "file:///C:/Users/%D0%94%D0%B0%D0%BD%D0%B8%D0%B8%D0%BB/app/dist/index.html";
    expect(isAppNavigation("file:///c:/Users/Даниил/app/dist/index.html", appUrl)).toBe(true);
  });

  it("rejects unparsable input", () => {
    expect(isAppNavigation("::::", DEV_APP_URL)).toBe(false);
    expect(isAppNavigation(DEV_APP_URL, "::::")).toBe(false);
  });
});

describe("decideNavigation", () => {
  it("allows the app, opens web links externally and denies the rest", () => {
    expect(decideNavigation("http://127.0.0.1:5173/", DEV_APP_URL)).toBe("allow");
    expect(decideNavigation("https://evil.tld/", DEV_APP_URL)).toBe("open-external");
    expect(decideNavigation("http://127.0.0.1:8756/api/status", PROD_APP_URL)).toBe("open-external");
    expect(decideNavigation("javascript:alert(1)", PROD_APP_URL)).toBe("deny");
    expect(decideNavigation("file:///home/user/.bashrc", PROD_APP_URL)).toBe("deny");
  });
});

describe("decideWindowOpen", () => {
  it("never allows in-app windows", () => {
    expect(decideWindowOpen("https://accounts.spotify.com/authorize?x=1")).toBe("open-external");
    expect(decideWindowOpen(PROD_APP_URL)).toBe("deny");
    expect(decideWindowOpen("about:blank")).toBe("deny");
    expect(decideWindowOpen("javascript:void(0)")).toBe("deny");
  });
});
