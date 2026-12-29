import { StrictMode } from "react";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { StoredPin } from "../api/quickPanel";
import { setInterfaceLanguage } from "../i18n";
import { PinButton } from "./PinButton";
import { QuickPanel } from "./QuickPanel";
import { QuickPanelProvider } from "./QuickPanelProvider";
import { customPin, keyOf, kindOf, pageOf, resolveFeature } from "./catalog";
import { usePinTarget, useQuickPanel, useSyncPins } from "./context";
import type { SyncedItem } from "./context";

const DRAG_TYPE = "application/x-nabve-pin";
const navigate = vi.fn();
const opened = vi.fn();

let answers: (() => Promise<Response>)[] = [];
let saves: StoredPin[][] = [];
let stored: StoredPin[] = [];

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status });
}

function pin(id: string, title = id): StoredPin {
  return { id, title, icon: null };
}

function commands(count: number): StoredPin[] {
  return Array.from({ length: count }, (_, index) => pin(`command:c${index}`));
}

function held(): { wait: () => Promise<Response>; release: (response: Response) => void } {
  let release: (response: Response) => void = () => undefined;
  const promise = new Promise<Response>((resolve) => {
    release = resolve;
  });
  return { wait: () => promise, release: (response) => release(response) };
}

function ids(): string[] {
  return stored.map((item) => item.id);
}

function Probe({ items, ready = true }: { items?: SyncedItem[]; ready?: boolean }): JSX.Element {
  const panel = useQuickPanel();
  useSyncPins("set", items);
  usePinTarget("set:", opened, ready);
  return (
    <>
      <output aria-label="цель">{panel?.target ?? "нет"}</output>
      <PinButton pin={pin("page:fitness", "Фитнес")} title="Фитнес" />
      <PinButton pin={pin("page:learning", "Обучение")} title="Обучение" />
    </>
  );
}

function tree(props: { items?: SyncedItem[]; ready?: boolean } = {}): JSX.Element {
  return (
    <StrictMode>
      <QuickPanelProvider onNavigate={navigate}>
        <QuickPanel />
        <Probe {...props} />
      </QuickPanelProvider>
    </StrictMode>
  );
}

function pinButton(title: string): Promise<HTMLElement> {
  return screen.findByRole("button", { name: `Закрепить в быстром доступе: ${title}` });
}

function titles(): (string | null)[] {
  return screen.queryAllByRole("listitem").map((item) => item.textContent);
}

async function settle(): Promise<void> {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 20));
  });
}

beforeEach(() => {
  answers = [];
  saves = [];
  stored = [];
  navigate.mockReset();
  opened.mockReset();
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
      if (String(input) !== "/api/quick-panel/pins") {
        return json({}, 404);
      }
      if (init?.method === "PUT") {
        saves.push(JSON.parse(String(init.body)) as StoredPin[]);
      }
      const answer = answers.shift();
      if (answer) {
        return answer();
      }
      stored = init?.method === "PUT" ? (saves.at(-1) ?? []) : stored;
      return json(stored);
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  setInterfaceLanguage("ru");
});

describe("хранение закреплений", () => {
  it("сорок первое закрепление не добавляется, а после удаления место появляется", async () => {
    stored = commands(40);
    render(tree());
    fireEvent.click(await pinButton("Фитнес"));
    expect(screen.getByRole("alert").textContent).toBe("Можно закрепить не больше 40.");
    expect(saves).toEqual([]);
    fireEvent.click(screen.getByRole("button", { name: "Убрать из быстрого доступа: command:c0" }));
    fireEvent.click(await pinButton("Фитнес"));
    await waitFor(() => expect(saves).toHaveLength(2));
    expect(saves[1]).toHaveLength(40);
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("пока список не загружен, закрепить нельзя, и он загружается повторно", async () => {
    vi.useFakeTimers();
    stored = [pin("page:providers")];
    answers = [async () => json({}, 503), async () => json({}, 503)];
    render(tree());
    await act(async () => vi.advanceTimersByTimeAsync(0));
    expect(screen.queryByRole("button", { name: /^Закрепить/ })).toBeNull();
    expect((screen.getByRole("button", { name: "Добавить в быстрый доступ" }) as HTMLButtonElement).disabled).toBe(true);
    await act(async () => vi.advanceTimersByTimeAsync(3000));
    expect(titles()).toEqual(["Провайдеры ИИ"]);
  });

  it("закрепление во время обновления списка не затирается старым ответом", async () => {
    render(tree());
    await pinButton("Фитнес");
    await settle();
    const slow = held();
    answers = [slow.wait];
    fireEvent.focus(window);
    await settle();
    fireEvent.click(await pinButton("Фитнес"));
    slow.release(json([]));
    await waitFor(() => expect(ids()).toEqual(["page:fitness"]));
    expect(titles()).toEqual(["Фитнес"]);
  });

  it("быстрые закрепления сохраняются по очереди, последнее побеждает", async () => {
    render(tree());
    await pinButton("Фитнес");
    await settle();
    const slow = held();
    answers = [slow.wait];
    fireEvent.click(await pinButton("Фитнес"));
    fireEvent.click(await pinButton("Обучение"));
    await settle();
    expect(saves).toHaveLength(1);
    slow.release(json([]));
    await waitFor(() => expect(ids()).toEqual(["page:fitness", "page:learning"]));
  });

  it("двойной клик закрепляет и сразу убирает", async () => {
    render(tree());
    const button = await pinButton("Фитнес");
    fireEvent.click(button);
    fireEvent.click(button);
    await waitFor(() => expect(saves).toEqual([[pin("page:fitness", "Фитнес")], []]));
  });

  it("другое окно изменило список — он обновляется при возврате", async () => {
    render(tree());
    await pinButton("Фитнес");
    await settle();
    stored = [pin("page:fitness")];
    fireEvent.focus(window);
    await waitFor(() => expect(titles()).toEqual(["Фитнес"]));
  });

  it("закрепления неизвестного вида скрыты, но не теряются", async () => {
    stored = [pin("future:thing"), pin("card:phone"), pin("page:providers")];
    render(tree());
    fireEvent.click(await pinButton("Фитнес"));
    await waitFor(() => expect(ids()).toEqual(["future:thing", "card:phone", "page:providers", "page:fitness"]));
    expect(titles()).toEqual(["Провайдеры ИИ", "Фитнес"]);
  });
});

describe("перетаскивание", () => {
  function drag(from: number, to: number, types: string[] = [DRAG_TYPE]): void {
    const rows = screen.getAllByRole("listitem");
    const data = new Map<string, string>();
    const dataTransfer = {
      setData: (type: string, value: string) => data.set(type, value),
      getData: (type: string) => data.get(type) ?? "",
      types,
      effectAllowed: "",
    };
    if (types.includes(DRAG_TYPE)) {
      fireEvent.dragStart(rows[from] as HTMLElement, { dataTransfer });
    }
    fireEvent.dragOver(rows[to] as HTMLElement, { dataTransfer });
    fireEvent.drop(rows[to] as HTMLElement, { dataTransfer });
  }

  it("двигает вниз и вверх, на себя и чужие файлы не реагирует", async () => {
    stored = [pin("page:fitness"), pin("page:learning"), pin("page:providers")];
    render(tree());
    await screen.findByRole("button", { name: "Провайдеры ИИ" });
    drag(0, 2);
    expect(titles()).toEqual(["Обучение", "Провайдеры ИИ", "Фитнес"]);
    drag(2, 0);
    expect(titles()).toEqual(["Фитнес", "Обучение", "Провайдеры ИИ"]);
    drag(1, 1);
    drag(0, 2, ["Files"]);
    await settle();
    expect(titles()).toEqual(["Фитнес", "Обучение", "Провайдеры ИИ"]);
    expect(saves).toHaveLength(2);
  });

  it("клавишами с края списка ничего не двигает", async () => {
    stored = [pin("page:fitness"), pin("page:learning")];
    render(tree());
    fireEvent.keyDown(await screen.findByRole("button", { name: "Фитнес" }), { key: "ArrowUp", altKey: true });
    fireEvent.keyDown(screen.getByRole("button", { name: "Фитнес" }), { key: "ArrowDown" });
    expect(saves).toEqual([]);
  });
});

describe("открытие закреплённого", () => {
  it("цель ждёт готовности страницы и срабатывает один раз", async () => {
    stored = [pin("set:7", "Фрукты")];
    const { rerender } = render(tree({ ready: false }));
    fireEvent.click(await screen.findByRole("button", { name: "Фрукты" }));
    expect(navigate).toHaveBeenCalledWith("learning");
    expect(opened).not.toHaveBeenCalled();
    expect(screen.getByLabelText("цель").textContent).toBe("set:7");
    rerender(tree({ ready: true }));
    rerender(tree({ ready: true }));
    expect(opened.mock.calls).toEqual([["7"]]);
    expect(screen.getByLabelText("цель").textContent).toBe("нет");
  });

  it("переход в раздел отменяет несработавшую цель", async () => {
    stored = [pin("set:7", "Фрукты"), pin("page:fitness")];
    const { rerender } = render(tree({ ready: false }));
    fireEvent.click(await screen.findByRole("button", { name: "Фрукты" }));
    fireEvent.click(screen.getByRole("button", { name: "Фитнес" }));
    rerender(tree({ ready: true }));
    expect(opened).not.toHaveBeenCalled();
  });
});

describe("согласование названий", () => {
  it("пока наборы не загружены, закрепления не трогает", async () => {
    stored = [pin("set:7", "Старое"), pin("set:0"), pin("script:7", "Речь")];
    const { rerender } = render(tree());
    await screen.findByRole("button", { name: "Старое" });
    await settle();
    expect(saves).toEqual([]);
    rerender(tree({ items: [{ id: 7, title: "Старое" }] }));
    await settle();
    expect(saves).toEqual([]);
    rerender(tree({ items: [] }));
    await waitFor(() => expect(ids()).toEqual(["set:0", "script:7"]));
  });
});

describe("окно выбора", () => {
  it("закрывается по Esc и фону, поиск без совпадений и сбой части списка объясняет", async () => {
    render(tree());
    await pinButton("Фитнес");
    const plus = screen.getByRole("button", { name: "Добавить в быстрый доступ" });
    fireEvent.click(plus);
    expect(await screen.findByText(/^Часть списка не загрузилась/)).toBeTruthy();
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "  ШАХ " } });
    expect(within(screen.getByRole("dialog")).getByRole("button", { name: "Шахматы" })).toBeTruthy();
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "я".repeat(5000) } });
    expect(screen.getByText("Ничего не нашлось.")).toBeTruthy();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    fireEvent.click(plus);
    fireEvent.click(document.querySelector(".pin-picker__backdrop") as Element);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it.each(["uk", "en"] as const)("на языке %s нет непереведённых подписей", async (language) => {
    setInterfaceLanguage(language);
    render(tree());
    const plus = await waitFor(() => {
      const button = document.querySelector<HTMLButtonElement>(".quick-panel__add:not(:disabled)");
      expect(button).not.toBeNull();
      return button as HTMLButtonElement;
    });
    fireEvent.click(plus);
    const names = [...screen.getByRole("dialog").querySelectorAll("h2, h3, .pin-picker__name")].map((item) => item.textContent ?? "");
    expect(names.length).toBeGreaterThan(40);
    expect(names.filter((name) => (language === "en" ? /[а-яё]/i : /[ыэъё]/i).test(name))).toEqual([]);
  });
});

describe("каталог", () => {
  it("разбирает идентификаторы и страницы", () => {
    expect([kindOf("custom:a:b"), keyOf("custom:a:b")]).toEqual(["custom", "a:b"]);
    expect([pageOf("game:current"), pageOf("set:7"), pageOf("custom:x"), pageOf("settings:voice"), pageOf("мусор")]).toEqual([
      "assistant",
      "learning",
      null,
      null,
      null,
    ]);
  });

  it("неизвестная иконка заменяется обычной, а длинная фраза обрезается", () => {
    const plain = resolveFeature({ id: "command:a", title: "А", icon: "НетТакой" });
    expect(plain?.Icon).toBe(resolveFeature(pin("command:b"))?.Icon);
    const long = customPin({ id: "a", trigger_phrase: "я".repeat(900), action_type: "open_link", action_payload: {}, created_at: "" });
    expect(long.title).toHaveLength(200);
  });
});
