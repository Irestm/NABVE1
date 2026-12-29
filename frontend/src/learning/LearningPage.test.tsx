import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Game, Overview, Question, SetDetails } from "../api/flashcards";
import { QuickPanel } from "../quickPanel/QuickPanel";
import { QuickPanelProvider } from "../quickPanel/QuickPanelProvider";
import { LearningPage } from "./LearningPage";

type Reply = unknown;
interface Call {
  method: string;
  path: string;
  body: Record<string, unknown> | null;
}

let calls: Call[] = [];
let replies: Record<string, Reply[]> = {};

const OVERVIEW: Overview = {
  sets: [{ id: 7, title: "Фрукты", lang: null, total: 4, learned: 1, percent: 8, paused_percent: 25 }],
  problem_count: 2,
  streak: { days: 3, status: "active", filled: 3, achievements: [], note: null },
  max_sets: 100,
  max_terms: 500,
  voice_languages: ["en", "sk"],
};

const DETAILS: SetDetails = {
  summary: OVERVIEW.sets[0] as Overview["sets"][number],
  parts: { learn: 25, test: 0, match: 0 },
  words: [{ id: 1, term: "apple", definition: "яблоко", learned: true }],
};

function question(overrides: Partial<Question> = {}): Question {
  return {
    kind: "input",
    direction: "term_to_definition",
    prompt: "apple",
    options: [],
    hint: null,
    hint_available: true,
    speech_card_id: 1,
    mistake: null,
    ...overrides,
  };
}

function learnGame(step: number, asked: Question | null, overrides: Partial<Game> = {}): Game {
  return {
    step,
    mode: "learn",
    variant: "deep",
    set_id: 7,
    title: "Фрукты",
    finished: asked === null,
    percent: 10,
    cards: null,
    learn: {
      kind: "deep",
      portion: 1,
      portions: 1,
      left: 4,
      streak: 0,
      right: 4,
      wrong: 3,
      words: 4,
      problem_run: false,
      problem_words: [],
      question: asked,
    },
    test: null,
    match: null,
    study: null,
    feedback: null,
    new_day: null,
    ...overrides,
  };
}

function reply(method: string, path: string, ...values: Reply[]): void {
  replies[`${method} /api/flashcards${path}`] = values;
}

beforeEach(() => {
  calls = [];
  replies = {};
  reply("GET", "/sets", OVERVIEW);
  reply("GET", "/sets/7", DETAILS);
  reply("GET", "/game", null);
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      const method = init?.method ?? "GET";
      calls.push({ method, path, body: init?.body ? JSON.parse(String(init.body)) : null });
      const queue = replies[`${method} ${path}`];
      if (!queue) {
        return new Response(JSON.stringify({ detail: `нет ответа для ${method} ${path}` }), { status: 404 });
      }
      const value = queue.length > 1 ? queue.shift() : queue[0];
      return value instanceof Response ? value.clone() : new Response(JSON.stringify(value), { status: 200 });
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

async function openGame(game: Game): Promise<void> {
  reply("GET", "/game", game);
  render(<LearningPage />);
  fireEvent.click(await screen.findByRole("button", { name: "Продолжить" }));
}

async function openPinnedTraining(): Promise<void> {
  replies["GET /api/quick-panel/pins"] = [[{ id: "training:general", title: "Проверить все слова", icon: null }]];
  render(
    <QuickPanelProvider onNavigate={vi.fn()}>
      <QuickPanel />
      <LearningPage />
    </QuickPanelProvider>,
  );
  const panel = screen.getByRole("region", { name: "Быстрый доступ" });
  fireEvent.click(await within(panel).findByRole("button", { name: "Проверить все слова" }));
}

function starts(): (Record<string, unknown> | null)[] {
  return calls.filter((call) => call.method === "POST" && call.path.endsWith("/game")).map((call) => call.body);
}

function actions(): (Record<string, unknown> | null)[] {
  return calls.filter((call) => call.path.endsWith("/game/actions")).map((call) => call.body);
}

describe("LearningPage", () => {
  it("открывает набор и запускает выбранный режим", async () => {
    reply("POST", "/game", learnGame(1, question()));
    render(<LearningPage />);
    fireEvent.click(await screen.findByRole("button", { name: /Фрукты/ }));
    fireEvent.click(await screen.findByRole("button", { name: /^Заучивание/ }));
    fireEvent.click(screen.getByRole("button", { name: /Повторить письменно/ }));
    expect(await screen.findByLabelText("Ваш ответ")).toBeTruthy();
    expect(calls.find((call) => call.method === "POST")?.body).toEqual({ mode: "reviewin", set_id: 7 });
  });

  it("отправляет письменный ответ, показывает ошибку и даёт её оспорить", async () => {
    const mistake = {
      given: "груша",
      expected: "яблоко",
      word: { id: 1, term: "apple", definition: "яблоко" },
      disputable: true,
    };
    reply("POST", "/game/actions", learnGame(6, question({ mistake })), learnGame(7, question({ prompt: "pear" })));
    await openGame(learnGame(5, question()));
    fireEvent.change(await screen.findByLabelText("Ваш ответ"), { target: { value: "груша" } });
    fireEvent.click(screen.getByRole("button", { name: "Проверить" }));
    expect(await screen.findByText("Правильно: яблоко")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Я ответил правильно" }));
    expect(await screen.findByText("pear")).toBeTruthy();
    expect(actions()).toEqual([
      { step: 5, action: "answer", text: "груша" },
      { step: 6, action: "override" },
    ]);
  });

  it("не стирает набранный текст после подсказки", async () => {
    reply("POST", "/game/actions", learnGame(6, question({ hint: "я", hint_available: false })));
    await openGame(learnGame(5, question()));
    fireEvent.change(await screen.findByLabelText("Ваш ответ"), { target: { value: "ябл" } });
    fireEvent.click(screen.getByRole("button", { name: "Подсказка" }));
    expect(await screen.findByText("Начинается на «я»")).toBeTruthy();
    expect((screen.getByLabelText("Ваш ответ") as HTMLInputElement).value).toBe("ябл");
  });

  it("выбирает вариант цифрой и не шлёт второй ответ, пока ждёт первый", async () => {
    reply("POST", "/game/actions", learnGame(6, question()));
    await openGame(learnGame(5, question({ kind: "choice", options: ["яблоко", "груша"], hint_available: false })));
    await screen.findByRole("button", { name: /груша/ });
    fireEvent.keyDown(window, { key: "2" });
    fireEvent.keyDown(window, { key: "1" });
    fireEvent.keyDown(window, { key: "4" });
    await screen.findByLabelText("Ваш ответ");
    expect(actions()).toEqual([{ step: 5, action: "choose", index: 1 }]);
  });

  it("берёт актуальный экран, если тренировка ушла дальше", async () => {
    reply("POST", "/game/actions", new Response(JSON.stringify({ detail: "устарело" }), { status: 409 }));
    await openGame(learnGame(5, question()));
    fireEvent.change(await screen.findByLabelText("Ваш ответ"), { target: { value: "яблоко" } });
    reply("GET", "/game", learnGame(9, question({ prompt: "plum" })));
    fireEvent.click(screen.getByRole("button", { name: "Проверить" }));
    expect(await screen.findByText("plum")).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("сохраняет заучивание при выходе стрелкой", async () => {
    reply("POST", "/game/pause", { percent: 10 });
    await openGame(learnGame(5, question()));
    reply("GET", "/game", null);
    fireEvent.click(await screen.findByRole("button", { name: "Сохранить и выйти" }));
    expect(await screen.findByText("Наборы карточек")).toBeTruthy();
    expect(calls.find((call) => call.path.endsWith("/pause"))?.body).toEqual({ step: 5 });
  });

  it("в итогах предлагает пройти проблемные слова", async () => {
    const finished = learnGame(6, null);
    const learn = { ...(finished.learn as NonNullable<Game["learn"]>) };
    learn.problem_words = [{ id: 1, term: "apple", definition: "яблоко" }];
    reply("POST", "/game/actions", { ...finished, learn });
    reply("POST", "/game/problem-words", learnGame(8, question({ hint_available: false })));
    await openGame(learnGame(5, question()));
    fireEvent.click(await screen.findByRole("button", { name: "Не знаю" }));
    fireEvent.click(await screen.findByRole("button", { name: "Пройти эти слова" }));
    expect(await screen.findByLabelText("Ваш ответ")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Подсказка" })).toBeNull();
  });

  it("показывает пропущенные строки после создания набора и открывает его", async () => {
    reply("POST", "/sets", { set_id: 7, added: 1, skipped: 0, bad_lines: [2] });
    render(<LearningPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Новый набор" }));
    fireEvent.change(screen.getByLabelText("Название"), { target: { value: "Фрукты" } });
    fireEvent.change(screen.getByLabelText(/^Слова/), { target: { value: "apple - яблоко\nмусор" } });
    fireEvent.click(screen.getByRole("button", { name: "Создать" }));
    expect(await screen.findByText("Строки без разделителя: 2")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Готово" }));
    expect(await screen.findByText("яблоко")).toBeTruthy();
  });

  it("удаляет набор только после подтверждения", async () => {
    reply("DELETE", "/sets/7", { done: true });
    render(<LearningPage />);
    fireEvent.click(await screen.findByRole("button", { name: /Фрукты/ }));
    fireEvent.click(await screen.findByRole("button", { name: "Удалить набор" }));
    expect(calls.some((call) => call.method === "DELETE")).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Удалить" }));
    await waitFor(() => expect(calls.some((call) => call.method === "DELETE")).toBe(true));
    expect(await screen.findByText("Наборы карточек")).toBeTruthy();
  });

  it("закреплённая проверка всех слов запускает общую тренировку", async () => {
    reply("GET", "/game", learnGame(5, question({ prompt: "pear" })));
    reply("POST", "/game", learnGame(1, question(), { variant: "general", set_id: 0 }));
    await openPinnedTraining();
    expect(await screen.findByLabelText("Ваш ответ")).toBeTruthy();
    expect(screen.getByText("apple")).toBeTruthy();
    expect(starts()).toEqual([{ mode: "general", set_id: 0 }]);
  });

  it("закреплённая проверка всех слов после итогов начинается заново", async () => {
    const general = { variant: "general", set_id: 0 } as const;
    reply("GET", "/game", learnGame(5, question({ prompt: "pear" }), general));
    reply("POST", "/game/actions", learnGame(6, null, general));
    reply("POST", "/game", learnGame(7, question({ prompt: "plum" }), general));
    await openPinnedTraining();
    fireEvent.click(await screen.findByRole("button", { name: "Не знаю" }));
    await waitFor(() => expect(screen.queryByText("pear")).toBeNull());
    fireEvent.click(screen.getByRole("button", { name: "Проверить все слова" }));
    expect(await screen.findByText("plum")).toBeTruthy();
    expect(starts()).toEqual([{ mode: "general", set_id: 0 }]);
  });

  it("закреплённая проверка всех слов продолжает незаконченную", async () => {
    reply("GET", "/game", learnGame(5, question({ prompt: "pear" }), { variant: "general", set_id: 0 }));
    await openPinnedTraining();
    expect(await screen.findByText("pear")).toBeTruthy();
    expect(starts()).toEqual([]);
  });
});
