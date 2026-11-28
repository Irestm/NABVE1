import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { AnswerResult, EnglishCard, LearnSettings, LevelFilter, SessionSummary } from "../../api/english";
import { LearnView, type LearnProgress } from "./LearnView";

const mocks = vi.hoisted(() => ({
  startSession: vi.fn(),
  sendAnswer: vi.fn(),
  finishSession: vi.fn(),
  speakEnglish: vi.fn(async (text: string): Promise<void> => {
    void text;
  }),
}));

vi.mock("../../api/english", () => ({
  startSession: mocks.startSession,
  sendAnswer: mocks.sendAnswer,
  finishSession: mocks.finishSession,
}));
vi.mock("./audio", () => ({ speakEnglish: mocks.speakEnglish }));

function card(id: number, word: string, translation: string, overrides: Partial<EnglishCard> = {}): EnglishCard {
  return {
    id,
    episode_id: 3,
    word,
    lemma: word,
    pos: "NOUN",
    cefr: "A2",
    translations_ru: [translation],
    definition_en: "",
    example: `I see a ${word}.`,
    timestamp_ms: 0,
    category: "core",
    kind: "word",
    surface_form: null,
    sense_label: null,
    literal_translation: null,
    cefr_source: null,
    confidence: null,
    archived: false,
    ...overrides,
  };
}

const CARDS: EnglishCard[] = [
  card(1, "cat", "кот"),
  card(2, "dog", "собака"),
  card(3, "break a leg", "ни пуха ни пера", { kind: "idiom", literal_translation: "сломай ногу" }),
];

const FILTER: LevelFilter = { levels: ["A2"], include_unleveled: false, mwe_mode: "always" };

function settings(overrides: Partial<LearnSettings> = {}): LearnSettings {
  return {
    shuffle: false,
    direction: "en_ru",
    mode: "input",
    contextForWords: false,
    contextForExpressions: false,
    ...overrides,
  };
}

function check(cardId: number, answer: string): AnswerResult {
  const target = CARDS.find((item) => item.id === cardId);
  const expected = target?.translations_ru ?? [];
  const correct = expected.includes(answer);
  return { correct, exact: correct, matched: correct ? answer : null, expected };
}

beforeEach(() => {
  mocks.startSession.mockReset().mockResolvedValue({ id: 7, episode_id: 3, settings: settings() });
  mocks.sendAnswer
    .mockReset()
    .mockImplementation(async (_session: number, cardId: number, _mode: string, answer: string) => check(cardId, answer));
  mocks.finishSession.mockReset().mockResolvedValue({
    session_id: 7,
    mistakes: 1,
    hard_words: [{ card: CARDS[1], mistakes: 1 }],
  } satisfies SessionSummary);
  mocks.speakEnglish.mockClear();
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

function answerInput(): HTMLInputElement {
  return screen.getByPlaceholderText("Перевод на русском") as HTMLInputElement;
}

async function answer(text: string): Promise<void> {
  await waitFor(() => expect(answerInput().disabled).toBe(false));
  fireEvent.change(answerInput(), { target: { value: text } });
  fireEvent.click(screen.getByRole("button", { name: "Ответить" }));
  await screen.findByRole("button", { name: "Продолжить" });
}

describe("LearnView", () => {
  it("режим ввода: ошибка возвращает карточку в очередь, в конце — итоги", async () => {
    const onExit = vi.fn();
    const progress: LearnProgress[] = [];
    render(
      <LearnView
        episodeId={3}
        title="Friends S01E01"
        cards={CARDS}
        settings={settings()}
        filter={FILTER}
        onExit={onExit}
        onProgress={(value) => progress.push(value)}
      />,
    );
    expect(mocks.startSession).toHaveBeenCalledWith(3, settings());
    expect(screen.getByText("Уровни: A2 · выражения — все")).toBeTruthy();
    expect(screen.getByText("cat")).toBeTruthy();

    await answer("кот");
    expect(screen.getByText("Отлично!")).toBeTruthy();
    expect(mocks.sendAnswer).toHaveBeenLastCalledWith(7, 1, "input", "кот");
    fireEvent.click(screen.getByRole("button", { name: "Продолжить" }));

    expect(screen.getByText("dog")).toBeTruthy();
    await answer("кошка");
    expect(screen.getByText("Не совсем — повторим позже")).toBeTruthy();
    expect(screen.getByText("Ваш ответ: кошка")).toBeTruthy();
    expect(screen.getByText("Правильный ответ: собака")).toBeTruthy();
    expect(screen.getByText("«I see a dog.»")).toBeTruthy();
    fireEvent.keyDown(window, { key: "Enter" });

    expect(screen.getByText("break a leg")).toBeTruthy();
    expect(screen.getByText("идиома")).toBeTruthy();
    await answer("ни пуха ни пера");
    expect(screen.getByText("дословно: сломай ногу")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Продолжить" }));

    expect(screen.getByText("dog")).toBeTruthy();
    expect(screen.getByText("2 / 3")).toBeTruthy();
    await answer("собака");
    fireEvent.click(screen.getByRole("button", { name: "Продолжить" }));

    expect(await screen.findByText("Готово! Выучено карточек: 3")).toBeTruthy();
    expect(mocks.finishSession).toHaveBeenCalledWith(7);
    expect(screen.getByText("×1")).toBeTruthy();
    expect(progress[progress.length - 1]?.mistakes).toEqual([{ card: CARDS[1], given: "кошка" }]);
    fireEvent.click(screen.getByRole("button", { name: /К эпизоду/ }));
    expect(onExit).toHaveBeenCalledTimes(1);
  });

  it("«Не знаю» отправляет пустой ответ", async () => {
    render(<LearnView episodeId={3} title="T" cards={CARDS} settings={settings()} filter={FILTER} onExit={vi.fn()} />);
    await waitFor(() => expect(answerInput().disabled).toBe(false));
    fireEvent.click(screen.getByRole("button", { name: "Не знаю" }));
    expect(await screen.findByText("Правильный ответ: кот")).toBeTruthy();
    expect(mocks.sendAnswer).toHaveBeenCalledWith(7, 1, "input", "");
    expect(screen.queryByText(/Ваш ответ/)).toBeNull();
  });

  it("режим выбора: ответ цифрой с клавиатуры", async () => {
    vi.spyOn(Math, "random").mockReturnValue(0.999);
    render(
      <LearnView
        episodeId={3}
        title="T"
        cards={CARDS.slice(0, 2)}
        settings={settings({ mode: "choice" })}
        filter={FILTER}
        onExit={vi.fn()}
      />,
    );
    await waitFor(() =>
      expect((screen.getAllByRole("button", { name: /кот|собака/ })[0] as HTMLButtonElement).disabled).toBe(false),
    );
    const labels = screen.getAllByRole("button", { name: /^\d/ }).map((item) => item.textContent);
    expect(labels).toEqual(["1кот", "2собака"]);
    fireEvent.keyDown(window, { key: "1" });
    expect(await screen.findByText("Отлично!")).toBeTruthy();
    expect(mocks.sendAnswer).toHaveBeenCalledWith(7, 1, "choice", "кот");
  });

  it("ошибка старта сессии показывается, ответы заблокированы", async () => {
    mocks.startSession.mockRejectedValueOnce(new Error("Эпизод не найден"));
    render(<LearnView episodeId={3} title="T" cards={CARDS} settings={settings()} filter={FILTER} onExit={vi.fn()} />);
    expect(await screen.findByText("Эпизод не найден")).toBeTruthy();
    expect(answerInput().disabled).toBe(true);
  });

  it("ошибка проверки ответа не продвигает очередь", async () => {
    mocks.sendAnswer.mockRejectedValueOnce(new Error("Сессия устарела"));
    render(<LearnView episodeId={3} title="T" cards={CARDS} settings={settings()} filter={FILTER} onExit={vi.fn()} />);
    await waitFor(() => expect(answerInput().disabled).toBe(false));
    fireEvent.change(answerInput(), { target: { value: "кот" } });
    fireEvent.click(screen.getByRole("button", { name: "Ответить" }));
    expect(await screen.findByText("Сессия устарела")).toBeTruthy();
    expect(screen.getByText("cat")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Продолжить" })).toBeNull();
  });

  it("кнопка озвучки произносит слово, ошибка синтеза показывается", async () => {
    mocks.speakEnglish.mockRejectedValueOnce(new Error("Синтез речи недоступен"));
    render(<LearnView episodeId={3} title="T" cards={CARDS} settings={settings()} filter={FILTER} onExit={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Произнести «cat»" }));
    expect(mocks.speakEnglish).toHaveBeenCalledWith("cat");
    expect(await screen.findByText("Синтез речи недоступен")).toBeTruthy();
  });

  it("ru_en маскирует слово в контексте до ответа", async () => {
    render(
      <LearnView
        episodeId={3}
        title="T"
        cards={CARDS}
        settings={settings({ direction: "ru_en", contextForWords: true })}
        filter={FILTER}
        onExit={vi.fn()}
      />,
    );
    expect(screen.getByText("кот")).toBeTruthy();
    expect(screen.getByText("«I see a _____.»")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Произнести «cat»" })).toBeNull();
  });
});
