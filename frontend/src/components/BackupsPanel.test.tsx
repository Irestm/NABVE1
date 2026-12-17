import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Backup, RestoreResult } from "../api/backups";
import { BackupsPanel } from "./BackupsPanel";

const BACKUP: Backup = {
  name: "assistant--1--manual.db",
  database: "assistant",
  created_at: "2026-12-17T10:00:00+02:00",
  size_bytes: 2048,
  kind: "manual",
};

let backups: Backup[] = [];
let lastRestore: RestoreResult | null = null;
let restarting = true;
let backendDown = false;
let restoreBodies: unknown[] = [];

beforeEach(() => {
  vi.useFakeTimers();
  backups = [BACKUP];
  lastRestore = { restore_id: "older", backup: BACKUP.name, finished_at: BACKUP.created_at, error: null };
  restarting = true;
  backendDown = false;
  restoreBodies = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (backendDown) {
        throw new TypeError("connection refused");
      }
      if (String(input).endsWith("/restore")) {
        restoreBodies.push(JSON.parse(String(init?.body)));
        return new Response(JSON.stringify({ restore_id: "new", restarting }), { status: 202 });
      }
      if (init?.method === "POST") {
        backups = [BACKUP, { ...BACKUP, name: "english_learning--1--manual.db", database: "english_learning" }];
      }
      return new Response(JSON.stringify({ backups, last_restore: lastRestore }), { status: 200 });
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

async function advance(ms: number): Promise<void> {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
  });
}

async function confirmRestore(): Promise<void> {
  render(<BackupsPanel />);
  await advance(0);
  fireEvent.click(screen.getByRole("button", { name: "Восстановить" }));
  const dialog = screen.getByRole("alertdialog");
  const buttons = dialog.querySelectorAll("button");
  fireEvent.click(buttons[buttons.length - 1]);
  await advance(0);
}

describe("BackupsPanel", () => {
  it("создаёт копию и показывает её в списке", async () => {
    backups = [];
    render(<BackupsPanel />);
    await advance(0);
    expect(screen.getByText("Копий пока нет.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Создать копию" }));
    await advance(0);
    expect(screen.getByText(/Основная база/)).toBeTruthy();
    expect(screen.getByText(/Обучение/)).toBeTruthy();
  });

  it("без подтверждения ничего не восстанавливает", async () => {
    render(<BackupsPanel />);
    await advance(0);
    fireEvent.click(screen.getByRole("button", { name: "Восстановить" }));
    fireEvent.click(screen.getByRole("button", { name: "Отмена" }));
    await advance(0);
    expect(restoreBodies).toEqual([]);
  });

  it("ждёт перезапуска и не путает результат с прошлым восстановлением", async () => {
    await confirmRestore();
    expect(restoreBodies).toEqual([{ name: BACKUP.name }]);
    await advance(2000);
    expect(screen.getByText(/перезапускается/)).toBeTruthy();
    backendDown = true;
    await advance(4000);
    expect(screen.getByText(/перезапускается/)).toBeTruthy();
    backendDown = false;
    lastRestore = { restore_id: "new", backup: BACKUP.name, finished_at: BACKUP.created_at, error: null };
    await advance(2000);
    expect(screen.getByText(/База восстановлена/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Обновить окно" })).toBeTruthy();
  });

  it("показывает причину, если восстановить не удалось", async () => {
    await confirmRestore();
    lastRestore = { restore_id: "new", backup: BACKUP.name, finished_at: BACKUP.created_at, error: "диск полон" };
    await advance(2000);
    expect(screen.getByText("База не восстановлена: диск полон")).toBeTruthy();
  });

  it("просит перезапустить приложение, если это некому сделать", async () => {
    restarting = false;
    await confirmRestore();
    expect(screen.getByText(/Перезапустите приложение/)).toBeTruthy();
  });

  it("сообщает, если ассистент так и не запустился", async () => {
    await confirmRestore();
    backendDown = true;
    await advance(130000);
    expect(screen.getByText(/ещё не запустился/)).toBeTruthy();
  });
});
