import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi, type Mock } from "vitest";
import type { GeneratedImage } from "../types";

interface RecordedCall {
  url: string;
  init: RequestInit;
}

const BACKEND: string = "http://127.0.0.1:8756";
const TOKEN: string = "secret-token";
const IMAGES: GeneratedImage[] = [{ id: 7, prompt: "кот в космосе", source: "test", created_at: "2026-11-28T10:00:00" }];
const BLOB_URL: string = "blob:http://127.0.0.1:8756/lightbox-7";

let calls: RecordedCall[] = [];
let imageStatus: number = 200;
let createObjectUrl: Mock<(blob: Blob) => string>;
let revokeObjectUrl: Mock<(url: string) => void>;

async function renderPanel(): Promise<void> {
  vi.resetModules();
  const { ImageGenerationPanel } = await import("./ImageGenerationPanel");
  render(<ImageGenerationPanel />);
  await screen.findByAltText("кот в космосе");
}

function imageFileCalls(): RecordedCall[] {
  return calls.filter((call) => call.url.includes("/api/images/7/file"));
}

beforeEach(() => {
  calls = [];
  imageStatus = 200;
  window.assistantAPI = { backendBaseUrl: BACKEND, apiToken: TOKEN };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url: string = String(input);
      calls.push({ url, init: init ?? {} });
      if (url.endsWith("/api/images")) {
        return new Response(JSON.stringify(IMAGES), { status: 200, headers: { "Content-Type": "application/json" } });
      }
      return new Response(new Blob(["png-bytes"], { type: "image/png" }), { status: imageStatus });
    }),
  );
  createObjectUrl = vi.fn((_blob: Blob) => BLOB_URL);
  revokeObjectUrl = vi.fn((_url: string) => undefined);
  Object.defineProperty(URL, "createObjectURL", { configurable: true, writable: true, value: createObjectUrl });
  Object.defineProperty(URL, "revokeObjectURL", { configurable: true, writable: true, value: revokeObjectUrl });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  delete window.assistantAPI;
});

describe("ImageGenerationPanel — открытие картинки", () => {
  it("нет ссылки в системный браузер с токеном в URL", async () => {
    await renderPanel();
    const externalLinks: HTMLAnchorElement[] = Array.from(document.querySelectorAll<HTMLAnchorElement>("a[target]"));
    expect(externalLinks).toHaveLength(0);
  });

  it("открывает лайтбокс: картинка грузится fetch с заголовком, без token в URL, показывается blob:", async () => {
    await renderPanel();
    fireEvent.click(screen.getByRole("button", { name: "Открыть: кот в космосе" }));
    const dialog: HTMLElement = await screen.findByRole("dialog", { name: "кот в космосе" });
    await waitFor(() => expect(dialog.querySelector("img")?.getAttribute("src")).toBe(BLOB_URL));
    const fileCalls: RecordedCall[] = imageFileCalls();
    expect(fileCalls).toHaveLength(1);
    expect(fileCalls[0]?.url).toBe(`${BACKEND}/api/images/7/file`);
    expect(fileCalls[0]?.url).not.toContain("token=");
    expect((fileCalls[0]?.init.headers as Record<string, string>)["X-Assistant-Token"]).toBe(TOKEN);
    expect(createObjectUrl).toHaveBeenCalledTimes(1);
  });

  it("Escape закрывает лайтбокс и освобождает blob-URL", async () => {
    await renderPanel();
    fireEvent.click(screen.getByRole("button", { name: "Открыть: кот в космосе" }));
    await waitFor(() => expect(createObjectUrl).toHaveBeenCalledTimes(1));
    act(() => {
      fireEvent.keyDown(window, { key: "Escape" });
    });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(revokeObjectUrl).toHaveBeenCalledWith(BLOB_URL);
  });

  it("клик по фону и кнопке «Закрыть» закрывает лайтбокс", async () => {
    await renderPanel();
    fireEvent.click(screen.getByRole("button", { name: "Открыть: кот в космосе" }));
    fireEvent.click(await screen.findByRole("button", { name: "Закрыть" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Открыть: кот в космосе" }));
    await screen.findByRole("dialog");
    const backdrop: Element | null = document.querySelector(".image-lightbox__backdrop");
    if (!backdrop) {
      throw new Error("backdrop not found");
    }
    fireEvent.click(backdrop);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("ошибка загрузки показывает сообщение", async () => {
    imageStatus = 404;
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    await renderPanel();
    fireEvent.click(screen.getByRole("button", { name: "Открыть: кот в космосе" }));
    expect(await screen.findByText("Не удалось открыть изображение.")).toBeTruthy();
    expect(createObjectUrl).not.toHaveBeenCalled();
  });
});
