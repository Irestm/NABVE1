import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Feedback, Game } from "../../api/flashcards";
import { setInterfaceLanguage } from "../../i18n";
import { GameScreen } from "./GameScreen";
import { FeedbackStrip } from "./FeedbackStrip";
import { GameSummary } from "./GameSummary";
import { game, json, learnView, question, stubFlashcardsServer } from "./testSupport";
import type { FlashcardsServer } from "./testSupport";

const WORD = { id: 1, term: "apple", definition: "яблоко" };
const CARDS: NonNullable<Game["cards"]> = { word: WORD, flipped: false, position: 1, total: 2 };
const TEST: NonNullable<Game["test"]> = {
  position: 0,
  total: 4,
  score: 3,
  verdict: null,
  missed: [],
  question: null,
  can_override: false,
};
const STUDY: NonNullable<Game["study"]> = {
  phase: "match",
  matched: 1,
  total: 4,
  missed: 1,
  right: 2,
  wrong: 1,
  write_total: 3,
  tasks_left: 2,
  question: null,
  round: null,
};
const FEEDBACK: Feedback = { verdict: "correct", word: WORD, also: [], pairs: [], streak: null, stage_passed: false };

const onChange = vi.fn<(next: Game) => void>();
const onExit = vi.fn();
let server: FlashcardsServer;

beforeEach(() => {
  server = stubFlashcardsServer();
  onChange.mockReset();
  onExit.mockReset();
  vi.spyOn(console, "error").mockImplementation(() => undefined);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  setInterfaceLanguage("ru");
});

function show(current: Game): void {
  render(<GameScreen game={current} onChange={onChange} onExit={onExit} />);
}

function actions(): (Record<string, unknown> | null)[] {
  return server.bodies("POST /game/actions");
}

describe("карточки", () => {
  it("стрелки листают и переворачивают, удержание и лишние клавиши не считаются", async () => {
    server.on("POST /game/actions", game({ cards: CARDS }));
    show(game({ cards: CARDS }));
    for (const [key, action] of [
      ["ArrowRight", "next"],
      ["ArrowLeft", "prev"],
      ["ArrowUp", "flip"],
    ] as const) {
      onChange.mockReset();
      fireEvent.keyDown(window, { key, repeat: true });
      fireEvent.keyDown(window, { key: "a" });
      fireEvent.keyDown(window, { key });
      await waitFor(() => expect(onChange).toHaveBeenCalledTimes(1));
      await waitFor(() => expect((screen.getByRole("button", { name: "Следующая карточка" }) as HTMLButtonElement).disabled).toBe(false));
      expect(actions().at(-1)).toEqual({ step: 5, action });
    }
    expect(actions()).toHaveLength(3);
  });

  it("двойной клик по карточке переворачивает один раз", async () => {
    server.on("POST /game/actions", game({ cards: { ...CARDS, flipped: true } }));
    show(game({ cards: CARDS }));
    const card = screen.getByRole("button", { name: "Перевернуть карточку" });
    fireEvent.click(card);
    fireEvent.click(card);
    await waitFor(() => expect(onChange).toHaveBeenCalled());
    expect(actions()).toEqual([{ step: 5, action: "flip" }]);
  });

  it("на обратной стороне виден перевод", () => {
    show(game({ cards: { ...CARDS, flipped: true, position: 2 } }));
    expect(screen.getByText("яблоко")).toBeTruthy();
    expect(screen.queryByText("apple")).toBeNull();
    expect(screen.getByText("2 / 2")).toBeTruthy();
  });

  it("новая озвучка останавливает прошлую, а сбой виден", async () => {
    const played: string[] = [];
    vi.stubGlobal(
      "Audio",
      class {
        constructor(readonly src: string) {}
        async play(): Promise<void> {
          played.push(`пуск ${this.src}`);
        }
        pause(): void {
          played.push(`стоп ${this.src}`);
        }
      },
    );
    server.on(
      "POST /cards/1/speech",
      { mime: "audio/mp3", audio_base64: "AA" },
      { mime: "audio/mp3", audio_base64: "BB" },
      json({ detail: "нет голоса" }, 503),
    );
    show(game({ cards: CARDS }));
    const speak = screen.getByRole("button", { name: "Озвучить" });
    const first = "data:audio/mp3;base64,AA";
    const second = "data:audio/mp3;base64,BB";
    fireEvent.click(speak);
    await waitFor(() => expect(played).toEqual([`пуск ${first}`]));
    fireEvent.click(speak);
    await waitFor(() => expect(played).toEqual([`пуск ${first}`, `стоп ${first}`, `пуск ${second}`]));
    fireEvent.click(speak);
    expect((await screen.findByRole("alert")).textContent).toBe("нет голоса");
  });
});

describe("подбор пар", () => {
  it("отправляет номер плитки, найденные закрыты", async () => {
    const tiles = [
      { text: "apple", selected: true, done: false },
      { text: "яблоко", selected: false, done: false },
      { text: "pear", selected: false, done: true },
    ];
    const match = { tiles, pairs_done: 1, pairs_total: 2, mistakes: 3, seconds: null };
    server.on("POST /game/actions", game({ match }));
    show(game({ mode: "match", variant: "match", match }));
    expect(screen.getByText("Найдите пары: 1 из 2. Ошибок: 3, каждая добавляет секунду.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "apple" }).getAttribute("aria-pressed")).toBe("true");
    expect((screen.getByRole("button", { name: "pear" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "яблоко" }));
    await waitFor(() => expect(actions()).toEqual([{ step: 5, action: "pick", index: 1 }]));
  });

  it("в углублённом изучении шлёт сторону, нумерует пары и ждёт готовности", async () => {
    const word = (text: string, pair: number | null): { text: string; pair: number | null; selected: boolean } => ({
      text,
      pair,
      selected: false,
    });
    const round = { ready: false, words: [word("apple", 1), word("pear", null)], translations: [word("груша", null), word("яблоко", 0)] };
    const current = game({ mode: "study", variant: "study", study: { ...STUDY, round } });
    server.on("POST /game/actions", current);
    const { rerender } = render(<GameScreen game={current} onChange={onChange} onExit={onExit} />);
    expect(screen.getByText("Подбор: найдено 1 из 4")).toBeTruthy();
    expect(screen.getByRole("button", { name: /apple/ }).textContent).toBe("1apple");
    expect(screen.getByRole("button", { name: /яблоко/ }).textContent).toBe("1яблоко");
    const check = screen.getByRole("button", { name: "Проверить" }) as HTMLButtonElement;
    expect(check.disabled).toBe(true);
    fireEvent.click(within(screen.getByRole("group", { name: "Переводы" })).getByRole("button", { name: "груша" }));
    await waitFor(() => expect(actions()).toEqual([{ step: 5, action: "pick", index: 0, side: "translation" }]));
    await waitFor(() => expect(onChange).toHaveBeenCalled());
    rerender(<GameScreen game={{ ...current, study: { ...STUDY, round: { ...round, ready: true } } }} onChange={onChange} onExit={onExit} />);
    await waitFor(() => expect(check.disabled).toBe(false));
    fireEvent.click(check);
    await waitFor(() => expect(actions().at(-1)).toEqual({ step: 5, action: "check" }));
  });
});

describe("сбой хода", () => {
  it("если тренировки уже нет, выходит", async () => {
    server.on("POST /game/actions", json({ detail: "нет" }, 404));
    show(game({ cards: CARDS }));
    fireEvent.click(screen.getByRole("button", { name: "Следующая карточка" }));
    await waitFor(() => expect(onExit).toHaveBeenCalledTimes(1));
    expect(onChange).not.toHaveBeenCalled();
  });

  it("если шаг тот же, показывает причину и позволяет повторить", async () => {
    server.on("GET /game", game({ cards: CARDS }));
    server.on("POST /game/actions", json({ detail: "сбой записи" }, 500), game({ step: 6, cards: CARDS }));
    show(game({ cards: CARDS }));
    const next = screen.getByRole("button", { name: "Следующая карточка" }) as HTMLButtonElement;
    fireEvent.click(next);
    expect((await screen.findByRole("alert")).textContent).toBe("сбой записи");
    fireEvent.click(next);
    await waitFor(() => expect(onChange).toHaveBeenCalledWith(game({ step: 6, cards: CARDS })));
    expect(onExit).not.toHaveBeenCalled();
  });

  it("неудачная пауза не выбрасывает из тренировки", async () => {
    server.on("POST /game/pause", json({ detail: "не сохранилось" }, 500));
    show(game({ learn: learnView(question()) }));
    fireEvent.click(screen.getByRole("button", { name: "Пауза" }));
    expect((await screen.findByRole("alert")).textContent).toBe("не сохранилось");
    expect(onExit).not.toHaveBeenCalled();
  });

  it("выход без сохранения удаляет тренировку, а не ставит на паузу", async () => {
    server.on("DELETE /game", { done: true });
    show(game({ learn: learnView(question()) }));
    fireEvent.click(screen.getByRole("button", { name: "Выйти без сохранения" }));
    await waitFor(() => expect(onExit).toHaveBeenCalledTimes(1));
    expect(server.bodies("POST /game/pause")).toEqual([]);
  });

  it("проблемные слова на паузу не ставятся", () => {
    show(game({ set_id: 0, learn: learnView(question()) }));
    expect(screen.queryByRole("button", { name: "Пауза" })).toBeNull();
    expect(screen.getByRole("button", { name: "Выйти из тренировки" })).toBeTruthy();
  });
});

describe("вопросы", () => {
  it("пустой ответ не отправляется, длинный ограничен полем", () => {
    show(game({ learn: learnView(question({ direction: "definition_to_term" })) }));
    const input = screen.getByLabelText("Ваш ответ") as HTMLInputElement;
    expect(screen.getByText("Напишите слово на языке оригинала")).toBeTruthy();
    expect(input.maxLength).toBe(1000);
    fireEvent.change(input, { target: { value: "   " } });
    fireEvent.submit(input);
    expect(actions()).toEqual([]);
  });

  it("на экране ошибки цифры и ответ недоступны, «Далее» продолжает", async () => {
    const mistake = { given: null, expected: "яблоко", word: WORD, disputable: false };
    server.on("POST /game/actions", game({ step: 6 }));
    show(game({ learn: learnView(question({ kind: "choice", options: ["а", "б"], mistake })), feedback: FEEDBACK }));
    fireEvent.keyDown(window, { key: "1" });
    expect(actions()).toEqual([]);
    expect(screen.queryByText("Ваш ответ")).toBeNull();
    expect(screen.queryByRole("button", { name: "Я ответил правильно" })).toBeNull();
    expect(screen.queryByText("Верно!")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Далее" }));
    await waitFor(() => expect(actions()).toEqual([{ step: 5, action: "continue" }]));
  });

  it("номер вопроса теста не выходит за общее число", () => {
    show(game({ mode: "test", variant: "test", test: { ...TEST, position: 4 } }));
    expect(screen.getByText("Вопрос 4 из 4")).toBeTruthy();
  });
});

describe("отзыв о ответе", () => {
  function strip(feedback: Partial<Feedback>, mode: Game["mode"] = "learn", canOverride = false): string {
    cleanup();
    render(<FeedbackStrip feedback={{ ...FEEDBACK, ...feedback }} mode={mode} canOverride={canOverride} busy={false} onOverride={onExit} />);
    return screen.getByRole("status").textContent ?? "";
  }

  it("подбирает заголовок и подробности", () => {
    expect(strip({})).toBe("Верно!");
    expect(strip({ verdict: "accepted", streak: 3, stage_passed: true })).toBe(
      "Засчитано🔥 Подряд верно: 3Заучивание пройдено, теперь подбор.",
    );
    expect(strip({ verdict: "wrong" })).toBe("Неправильноapple — яблоко");
    expect(strip({ verdict: "wrong", word: null }, "match")).toBe("Это не пара");
    expect(strip({ also: ["а", "б"] })).toBe("Верно!Ещё варианты: а, б");
    const pairs = [
      { correct: true, word: WORD },
      { correct: false, word: { id: 2, term: "pear", definition: "груша" } },
    ];
    expect(strip({ verdict: "wrong", word: null, pairs })).toBe("Верных пар: 1 из 2pear — груша");
  });

  it("даёт оспорить только когда можно", () => {
    strip({ verdict: "wrong" }, "test", true);
    fireEvent.click(screen.getByRole("button", { name: "Я ответил правильно" }));
    expect(onExit).toHaveBeenCalledTimes(1);
  });
});

describe("итоги", () => {
  function summary(overrides: Partial<Game>): string {
    cleanup();
    const { container } = render(
      <GameSummary game={game({ finished: true, ...overrides })} busy={false} onRestart={vi.fn()} onProblemWords={vi.fn()} onExit={vi.fn()} />,
    );
    return container.textContent ?? "";
  }

  it("тест, подбор и изучение показывают своё", () => {
    expect(summary({ test: { ...TEST, verdict: "perfect", score: 4 } })).toContain("Верно: 4 из 4Молодец! Ни одной ошибки.");
    const failed = summary({ test: { ...TEST, verdict: "failed", missed: [WORD] } });
    expect(failed).toContain("Тест не сдан");
    expect(failed).toContain("appleяблоко");
    expect(failed).not.toContain("🏆");
    expect(summary({ match: { tiles: [], pairs_done: 6, pairs_total: 6, mistakes: 2, seconds: null } })).toContain("Время: 0 с. Ошибок: 2");
    const general = summary({ variant: "general", study: STUDY });
    expect(general).toContain("Слов: 4, с первого раза: 3Письменно: верно 2, ошибок 1Слова с ошибками уже");
    expect(summary({ study: { ...STUDY, write_total: 0 } })).not.toContain("Письменно");
    expect(summary({ cards: CARDS })).toContain("Готово");
  });

  it("повтор запускает тот же режим того же набора", async () => {
    server.on("POST /game", game({ step: 1 }));
    show(game({ finished: true, variant: "reviewin", learn: learnView(null) }));
    fireEvent.click(screen.getByRole("button", { name: "Повторить" }));
    await waitFor(() => expect(onChange).toHaveBeenCalledWith(game({ step: 1 })));
    expect(server.bodies("POST /game")).toEqual([{ mode: "reviewin", set_id: 7 }]);
  });

  it("новый день и достижение видны над игрой", () => {
    show(
      game({
        cards: CARDS,
        new_day: { days: 10, filled: 10, text: "Так держать", after_reset: "Серия началась заново", achievement_name: "Декада", achievement_emoji: "🥉" },
      }),
    );
    const card = screen.getByRole("status");
    expect(card.textContent).toContain("Дней подряд: 10Серия началась зановоТак держать🥉 Новое достижение: Декада");
    expect(card.querySelectorAll(".ql-streak__cell--on")).toHaveLength(10);
  });

  it("английский интерфейс не показывает русских подписей", () => {
    setInterfaceLanguage("en");
    const plain = { id: 1, term: "apple", definition: "apple" };
    show(game({ title: "Fruits", feedback: { ...FEEDBACK, word: plain, streak: 2 }, learn: learnView(question({ hint: "a" })) }));
    const labels = [...document.querySelectorAll("[aria-label], [placeholder]")].map(
      (item) => `${item.getAttribute("aria-label") ?? ""}${item.getAttribute("placeholder") ?? ""}`,
    );
    expect(`${document.body.textContent}${labels.join("")}`).not.toMatch(/[а-яё]/i);
  });
});
