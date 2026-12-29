import { StrictMode, useState } from "react";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { StoredPin } from "../api/quickPanel";
import { FeatureCard } from "./FeatureCard";
import { QuickPanel } from "./QuickPanel";
import { QuickPanelProvider } from "./QuickPanelProvider";
import { CARDS } from "./catalog";
import type { Page } from "./catalog";
import { usePinTarget, useSyncPins } from "./context";

let stored: StoredPin[] = [];
let failSave = false;
let saves: StoredPin[][] = [];
let commands: string[] = [];
const opened = vi.fn();

function pin(id: string, title = id): StoredPin {
  return { id, title, icon: null };
}

function reply(url: string, init?: RequestInit): [unknown, number] {
  if (url === "/api/quick-panel/pins") {
    if (init?.method !== "PUT") {
      return [stored, 200];
    }
    if (failSave) {
      return [{}, 500];
    }
    stored = JSON.parse(String(init.body)) as StoredPin[];
    saves.push(stored);
    return [stored, 200];
  }
  if (url === "/api/commands/ui") {
    const base = { icon: "VolumeX", description: "", group: "sound", params_schema: null };
    return [
      [
        { ...base, name: "mute", label: "Без звука", dangerous: false },
        { ...base, name: "shutdown", label: "Выключить ПК", dangerous: true },
      ],
      200,
    ];
  }
  if (url === "/api/command") {
    commands.push((JSON.parse(String(init?.body)) as { command: string }).command);
    return [{ status: "executed", command: "", message: "Звук выключен", token: null, result: null, explained: false }, 200];
  }
  return [{}, 404];
}

function Games(): JSX.Element {
  usePinTarget("game:", opened);
  return <p>игры</p>;
}

const SETS = [{ id: 7, title: "Новое имя" }];

function Sets(): JSX.Element {
  useSyncPins("set", SETS);
  return <p>наборы</p>;
}

function Shell(): JSX.Element {
  const [page, setPage] = useState<Page>("commands");
  return (
    <QuickPanelProvider onNavigate={setPage}>
      <QuickPanel />
      <output>{page}</output>
      {page === "learning" && <Sets />}
      {page === "assistant" && (
        <FeatureCard feature={CARDS.games} contains="game:">
          <Games />
        </FeatureCard>
      )}
    </QuickPanelProvider>
  );
}

function show(): void {
  render(
    <StrictMode>
      <Shell />
    </StrictMode>,
  );
}

function order(): (string | null)[] {
  return screen.queryAllByRole("listitem").map((item) => item.textContent);
}

beforeEach(() => {
  stored = [];
  saves = [];
  commands = [];
  failSave = false;
  opened.mockClear();
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const [body, status] = reply(String(input), init);
      return new Response(JSON.stringify(body), { status });
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("быстрый доступ", () => {
  it("закрепляет через плюс и сохраняет", async () => {
    show();
    await screen.findByText(/Нажмите «\+»/);
    fireEvent.click(screen.getByRole("button", { name: "Добавить в быстрый доступ" }));
    const dialog = screen.getByRole("dialog");
    fireEvent.change(within(dialog).getByRole("searchbox"), { target: { value: "сап" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Сапёр" }));
    await waitFor(() => expect(saves).toEqual([[pin("game:minesweeper", "Сапёр")]]));
    expect(order()).toEqual(["Сапёр"]);
    fireEvent.click(within(dialog).getByRole("button", { name: "Сапёр" }));
    await waitFor(() => expect(stored).toEqual([]));
  });

  it("закреплённая игра открывается один раз и раскрывает карточку", async () => {
    stored = [pin("game:chess")];
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Шахматы" }));
    await waitFor(() => expect(opened).toHaveBeenCalledWith("chess"));
    expect(opened).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: /Настольные игры ›|^Настольные игры$/ }).getAttribute("aria-expanded")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "Шахматы" }));
    await waitFor(() => expect(opened).toHaveBeenCalledTimes(2));
  });

  it("команда выполняется на месте, опасная спрашивает подтверждение", async () => {
    stored = [pin("command:mute", "Без звука"), pin("command:shutdown", "Выключить ПК"), pin("command:gone", "Нет такой")];
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Без звука" }));
    expect(await screen.findByText("Звук выключен")).toBeTruthy();
    expect(screen.getByText("commands")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Выключить ПК" }));
    expect(await screen.findByRole("alertdialog")).toBeTruthy();
    expect(commands).toEqual(["mute"]);
    fireEvent.click(screen.getByRole("button", { name: "Отмена" }));
    fireEvent.click(screen.getByRole("button", { name: "Нет такой" }));
    expect(await screen.findByText("Эта команда сейчас недоступна.")).toBeTruthy();
  });

  it("меняет порядок и убирает", async () => {
    stored = [pin("page:fitness"), pin("page:learning"), pin("page:providers")];
    show();
    fireEvent.keyDown(await screen.findByRole("button", { name: "Фитнес" }), { key: "ArrowDown", altKey: true });
    expect(order()).toEqual(["Обучение", "Фитнес", "Провайдеры ИИ"]);
    fireEvent.click(screen.getByRole("button", { name: "Убрать из быстрого доступа: Обучение" }));
    await waitFor(() => expect(stored.map((item) => item.id)).toEqual(["page:fitness", "page:providers"]));
  });

  it("при ошибке сохранения возвращает прежний список", async () => {
    stored = [pin("page:fitness")];
    failSave = true;
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Убрать из быстрого доступа: Фитнес" }));
    expect((await screen.findByRole("alert")).textContent).toContain("Не удалось сохранить");
    await waitFor(() => expect(order()).toEqual(["Фитнес"]));
  });

  it("удалённый набор пропадает, а переименованный обновляется", async () => {
    stored = [pin("set:7", "Старое"), pin("set:8", "Удалён"), pin("set:0"), pin("page:learning")];
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Обучение" }));
    await waitFor(() => expect(order()).toEqual(["Новое имя", "Проблемные слова", "Обучение"]));
  });
});
