import { afterEach, describe, expect, it } from "vitest";
import { isDesktopLanguage, message, setDesktopLanguage } from "./messages";

afterEach(() => setDesktopLanguage("ru"));

describe("тексты приложения", () => {
  it("по умолчанию русские, меняются вместе с языком", () => {
    expect(message("trayQuit")).toBe("Выход");
    setDesktopLanguage("en");
    expect(message("trayQuit")).toBe("Quit");
  });

  it("принимает только известные языки", () => {
    expect(["ru", "uk", "en"].every(isDesktopLanguage)).toBe(true);
    expect([undefined, "de", 1].some(isDesktopLanguage)).toBe(false);
  });
});
