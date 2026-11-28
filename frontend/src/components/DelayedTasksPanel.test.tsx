import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { DelayedTask } from "../types";
import { DelayedTasksPanel } from "./DelayedTasksPanel";

interface RecordedRequest {
  url: string;
  method: string;
}

let requests: RecordedRequest[] = [];
let tasks: DelayedTask[] = [];
let listFails: boolean = false;
let cancelFails: boolean = false;

function jsonResponse(body: unknown, status: number = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

beforeEach(() => {
  requests = [];
  listFails = false;
  cancelFails = false;
  tasks = [
    { id: 1, original_text: "выключи свет", command_name: "lights_off", run_at: "2026-11-28T21:05:00" },
    { id: 2, original_text: "напомни про чай", command_name: "remind", run_at: "2026-12-01T07:30:15.123456" },
  ];
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      requests.push({ url, method });
      if (url === "/api/delayed") {
        return listFails ? jsonResponse({ detail: "db locked" }, 500) : jsonResponse(tasks);
      }
      const match = /^\/api\/delayed\/(\d+)\/cancel$/.exec(url);
      if (match) {
        if (cancelFails) {
          return jsonResponse({ detail: "нет такой задачи" }, 404);
        }
        tasks = tasks.filter((task) => task.id !== Number(match[1]));
        return jsonResponse({ status: "executed", command: "cancel", message: "", token: null, result: null });
      }
      return jsonResponse({}, 404);
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("DelayedTasksPanel", () => {
  it("показывает задачи с датой ДД.ММ ЧЧ:ММ", async () => {
    render(<DelayedTasksPanel />);
    expect(await screen.findByText("выключи свет")).toBeTruthy();
    expect(screen.getByText("28.11 21:05")).toBeTruthy();
    expect(screen.getByText("01.12 07:30")).toBeTruthy();
  });

  it("пустой список", async () => {
    tasks = [];
    render(<DelayedTasksPanel />);
    expect(await screen.findByText("Ничего не запланировано на потом.")).toBeTruthy();
  });

  it("ошибка загрузки вместо пустого состояния", async () => {
    listFails = true;
    render(<DelayedTasksPanel />);
    expect(await screen.findByText("Не удалось загрузить отложенные задачи")).toBeTruthy();
    expect(screen.queryByText("Ничего не запланировано на потом.")).toBeNull();
  });

  it("отмена шлёт POST и обновляет список", async () => {
    render(<DelayedTasksPanel />);
    await screen.findByText("выключи свет");
    const [firstCancel] = screen.getAllByRole("button", { name: "Отменить" });
    if (!firstCancel) {
      throw new Error("cancel button not found");
    }
    fireEvent.click(firstCancel);
    await waitFor(() => expect(screen.queryByText("выключи свет")).toBeNull());
    expect(requests).toContainEqual({ url: "/api/delayed/1/cancel", method: "POST" });
    expect(screen.getByText("напомни про чай")).toBeTruthy();
  });

  it("сбой отмены не ломает панель и всё равно перечитывает список", async () => {
    cancelFails = true;
    render(<DelayedTasksPanel />);
    await screen.findByText("выключи свет");
    const listsBefore = requests.filter((request) => request.url === "/api/delayed").length;
    const [firstCancel] = screen.getAllByRole("button", { name: "Отменить" });
    if (!firstCancel) {
      throw new Error("cancel button not found");
    }
    fireEvent.click(firstCancel);
    await waitFor(() =>
      expect(requests.filter((request) => request.url === "/api/delayed").length).toBe(listsBefore + 1),
    );
    expect(screen.getByText("выключи свет")).toBeTruthy();
    expect(console.error).toHaveBeenCalled();
  });
});
