import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { DiagnosticsPanel } from "./DiagnosticsPanel";

let reportBodies: unknown[] = [];
let reportResponse: () => Response;
let downloads: string[] = [];

beforeEach(() => {
  reportBodies = [];
  downloads = [];
  reportResponse = () => new Response(new Blob(["zip"]), { status: 200 });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input).endsWith("/report")) {
        reportBodies.push(JSON.parse(String(init?.body)));
        return reportResponse();
      }
      return new Response(
        JSON.stringify({
          app_version: "1.2.3",
          services: [
            { name: "voice_loop", state: "running", error: null },
            { name: "gmail_poller", state: "failed", error: "нет сети" },
            { name: "brand_new", state: "stopped", error: null },
          ],
        }),
        { status: 200 },
      );
    }),
  );
  vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: () => "blob:report", revokeObjectURL: () => undefined }));
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
    downloads.push(this.download);
  });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("DiagnosticsPanel", () => {
  it("показывает версию, состояние служб и причину сбоя", async () => {
    render(<DiagnosticsPanel />);
    expect(await screen.findByText(/версия 1\.2\.3/)).toBeTruthy();
    expect(screen.getByText("Голосовое управление")).toBeTruthy();
    expect(screen.getByText("сбой")).toBeTruthy();
    expect(screen.getByText("нет сети")).toBeTruthy();
    expect(screen.getByText("brand_new")).toBeTruthy();
  });

  it("по умолчанию собирает отчёт без фраз пользователя и сохраняет файл", async () => {
    render(<DiagnosticsPanel />);
    fireEvent.click(screen.getByRole("button", { name: "Собрать отчёт" }));
    await waitFor(() => expect(downloads).toHaveLength(1));
    expect(downloads[0]).toMatch(/^nabve-report-\d{8}-\d{6}\.zip$/);
    expect(reportBodies).toEqual([{ include_content: false }]);
    expect(await screen.findByText(/Отчёт собран/)).toBeTruthy();
  });

  it("включает фразы только по галочке и предупреждает об этом", async () => {
    render(<DiagnosticsPanel />);
    fireEvent.click(screen.getByRole("checkbox"));
    expect(screen.getByText(/попадёт всё, что вы говорили/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Собрать отчёт" }));
    await waitFor(() => expect(reportBodies).toEqual([{ include_content: true }]));
  });

  it("показывает ошибку с кодом, если отчёт не собрался", async () => {
    reportResponse = () =>
      new Response(JSON.stringify({ detail: "Внутренняя ошибка. Код для отчёта: http-1234abcd" }), { status: 500 });
    render(<DiagnosticsPanel />);
    fireEvent.click(screen.getByRole("button", { name: "Собрать отчёт" }));
    expect(await screen.findByText(/http-1234abcd/)).toBeTruthy();
    expect(downloads).toHaveLength(0);
  });
});
