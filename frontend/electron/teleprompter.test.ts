import { describe, expect, it, vi } from "vitest";

vi.mock("electron", () => {
  const api = { BrowserWindow: class {}, ipcMain: {}, powerSaveBlocker: {}, screen: {}, shell: {} };
  return { ...api, default: api };
});

import { parseOpenOptions, windowBounds } from "./teleprompter";

describe("окно суфлёра", () => {
  it("отбрасывает неверный запрос и чистит копии", () => {
    expect(parseOpenOptions(null)).toBeNull();
    expect(parseOpenOptions({ scriptId: "1" })).toBeNull();
    expect(parseOpenOptions({ scriptId: 0 })).toBeNull();
    expect(parseOpenOptions({ scriptId: 2, fullscreen: 1, copies: [null, { displayId: "x" }, { displayId: 5 }] })).toEqual({
      scriptId: 2,
      displayId: null,
      fullscreen: false,
      alwaysOnTop: false,
      copies: [{ displayId: 5, mirror: false }],
    });
  });

  it("окно встаёт сверху по центру нужного экрана", () => {
    const area = { x: 1920, y: 0, width: 1000, height: 1000 };
    expect(windowBounds(area, true)).toEqual(area);
    expect(windowBounds(area, false)).toEqual({ x: 2120, y: 0, width: 600, height: 600 });
  });
});
