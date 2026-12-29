import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { QuickPanel } from "../quickPanel/QuickPanel";
import { QuickPanelProvider } from "../quickPanel/QuickPanelProvider";
import { LearningPage } from "./LearningPage";
import { CITIES, FRUITS, OVERVIEW, details, game, learnView, question, stubFlashcardsServer } from "./flashcards/testSupport";
import type { FlashcardsServer } from "./flashcards/testSupport";

const PINS_ROUTE = "GET /api/quick-panel/pins";
const CARDS = { word: { id: 1, term: "apple", definition: "яблоко" }, flipped: false, position: 1, total: 2 };

let server: FlashcardsServer;

beforeEach(() => {
  server = stubFlashcardsServer();
  vi.spyOn(console, "error").mockImplementation(() => undefined);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function renderWithPanel(): void {
  server.on(PINS_ROUTE, [{ id: "set:9", title: "Города", icon: null }]);
  render(
    <QuickPanelProvider onNavigate={vi.fn()}>
      <QuickPanel />
      <LearningPage />
    </QuickPanelProvider>,
  );
}

async function settle(): Promise<void> {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 30));
  });
}

async function openPicker(): Promise<HTMLElement> {
  const plus = screen.getByRole("button", { name: "Добавить в быстрый доступ" }) as HTMLButtonElement;
  await waitFor(() => expect(plus.disabled).toBe(false));
  fireEvent.click(plus);
  return screen.getByRole("searchbox");
}

async function resume(): Promise<void> {
  fireEvent.click(await screen.findByRole("button", { name: "Продолжить" }));
}

describe("баги обучения", () => {
  it("цифра в поиске быстрого доступа не отвечает на вопрос", async () => {
    server.on("GET /game", game({ learn: learnView(question({ kind: "choice", options: ["яблоко", "груша"] })) }));
    renderWithPanel();
    await resume();
    fireEvent.keyDown(await openPicker(), { key: "2" });
    await settle();
    expect(server.bodies("POST /game/actions")).toEqual([]);
  });

  it("перестановка закрепления клавишами не листает карточки", async () => {
    server.on("GET /game", game({ cards: CARDS }));
    renderWithPanel();
    await resume();
    const pin = within(screen.getByRole("region", { name: "Быстрый доступ" })).getByRole("button", { name: "Города" });
    fireEvent.keyDown(pin, { key: "ArrowDown", altKey: true });
    await settle();
    expect(server.bodies("POST /game/actions")).toEqual([]);
  });

  it("окно лежит поверх страницы, а не внутри неё", async () => {
    const { container } = render(<LearningPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Новый набор" }));
    expect(container.contains(screen.getByRole("dialog"))).toBe(false);
  });

  it("отмена создания набора не открывает его потом сама", async () => {
    const release = server.hold("POST /sets");
    render(<LearningPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Новый набор" }));
    fireEvent.change(screen.getByLabelText("Название"), { target: { value: "Города" } });
    fireEvent.change(screen.getByLabelText(/^Слова/), { target: { value: "London - Лондон" } });
    fireEvent.click(screen.getByRole("button", { name: "Создать" }));
    fireEvent.click(screen.getByRole("button", { name: "Отмена" }));
    release({ set_id: 9, added: 1, skipped: 0, bad_lines: [] });
    await settle();
    expect(screen.queryByText("Наборы карточек")).not.toBeNull();
  });

  it("закрытое окно импорта всё равно обновляет список наборов", async () => {
    const release = server.hold("POST /import");
    render(<LearningPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Импорт из Claude" }));
    fireEvent.change(screen.getByLabelText("Ответ Claude"), { target: { value: "# Звери" } });
    fireEvent.click(screen.getByRole("button", { name: "Импортировать" }));
    await waitFor(() => expect(server.bodies("POST /import")).toHaveLength(1));
    fireEvent.click(screen.getByRole("button", { name: "Отмена" }));
    server.on("GET /sets", { ...OVERVIEW, sets: [FRUITS, CITIES, { ...FRUITS, id: 11, title: "Звери" }] });
    release([{ title: "Звери", status: "created", set_id: 11, added: 1, skipped: 0, bad_lines: 0 }]);
    await settle();
    expect(screen.queryByText("Звери")).not.toBeNull();
  });

  it("запоздалый ответ после выхода не закрывает новую тренировку", async () => {
    server.on("GET /game", game({ cards: CARDS }));
    server.on("DELETE /game", { done: true });
    renderWithPanel();
    await resume();
    const release = server.hold("GET /sets");
    server.on("GET /game", null);
    fireEvent.click(screen.getByRole("button", { name: "Выйти из тренировки" }));
    await waitFor(() => expect(server.bodies("GET /sets")).toHaveLength(2));
    const panel = screen.getByRole("region", { name: "Быстрый доступ" });
    fireEvent.click(within(panel).getByRole("button", { name: "Города" }));
    server.on("POST /game", game({ step: 1, set_id: 9, title: "Города", cards: { ...CARDS, word: { id: 1, term: "London", definition: "Лондон" } } }));
    fireEvent.click(await screen.findByRole("button", { name: /^🃏Карточки|Листать и переворачивать/ }));
    await screen.findByRole("button", { name: "Перевернуть карточку" });
    release(OVERVIEW);
    await settle();
    expect(screen.queryByRole("button", { name: "Перевернуть карточку" })).not.toBeNull();
  });

  it("набор, открытый во время запуска, не перекрывается чужой тренировкой", async () => {
    renderWithPanel();
    fireEvent.click(await screen.findByRole("button", { name: /Фрукты.*Слов/ }));
    const release = server.hold("POST /game");
    fireEvent.click(await screen.findByRole("button", { name: /Листать и переворачивать/ }));
    const panel = screen.getByRole("region", { name: "Быстрый доступ" });
    fireEvent.click(within(panel).getByRole("button", { name: "Города" }));
    await screen.findByText("London");
    release(game({ cards: CARDS }));
    await settle();
    expect(screen.queryByText("London")).not.toBeNull();
  });

  it("добавленные слова видны, даже если в это время грузится озвучка", async () => {
    render(<LearningPage />);
    fireEvent.click(await screen.findByRole("button", { name: /Фрукты.*Слов/ }));
    server.hold("POST /cards/1/speech");
    fireEvent.click(await screen.findByRole("button", { name: "Озвучить: apple" }));
    server.on("POST /sets/7/terms", { set_id: 7, added: 1, skipped: 0, bad_lines: [] });
    server.on("GET /sets/7", details(FRUITS, ["apple", "pear", "plum"]));
    fireEvent.click(screen.getByRole("button", { name: "Добавить слова" }));
    fireEvent.change(screen.getByLabelText(/^Слова/), { target: { value: "plum - слива" } });
    fireEvent.click(screen.getByRole("button", { name: "Добавить" }));
    fireEvent.click(await screen.findByRole("button", { name: "Готово" }));
    await settle();
    expect(screen.queryByText("plum")).not.toBeNull();
  });
});
