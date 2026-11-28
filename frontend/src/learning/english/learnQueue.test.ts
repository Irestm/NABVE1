import { describe, expect, it } from "vitest";
import type { EnglishCard, LearnSettings } from "../../api/english";
import {
  answerText,
  applyAnswer,
  buildOptions,
  contextLine,
  initialState,
  promptText,
  showsContext,
  shuffled,
  type LearnState,
} from "./learnQueue";

function card(id: number, overrides: Partial<EnglishCard> = {}): EnglishCard {
  return {
    id,
    episode_id: 1,
    word: `word${id}`,
    lemma: `word${id}`,
    pos: "NOUN",
    cefr: "B1",
    translations_ru: [`слово${id}`],
    definition_en: "",
    example: "",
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

function settings(overrides: Partial<LearnSettings> = {}): LearnSettings {
  return {
    shuffle: false,
    direction: "en_ru",
    mode: "mixed",
    contextForWords: false,
    contextForExpressions: true,
    ...overrides,
  };
}

function sequence(values: number[]): () => number {
  let index = 0;
  return () => {
    const value = values[index % values.length] ?? 0;
    index += 1;
    return value;
  };
}

describe("shuffled", () => {
  it("не меняет исходный массив и сохраняет элементы", () => {
    const items = [1, 2, 3, 4, 5];
    const result = shuffled(items, sequence([0.3, 0.9, 0.1, 0.5]));
    expect(items).toEqual([1, 2, 3, 4, 5]);
    expect([...result].sort()).toEqual([1, 2, 3, 4, 5]);
  });

  it("при random→0.999 оставляет порядок, при 0 — сдвигает", () => {
    expect(shuffled([1, 2, 3], () => 0.999)).toEqual([1, 2, 3]);
    expect(shuffled([1, 2, 3], () => 0)).toEqual([2, 3, 1]);
  });

  it("пустой и одиночный массив", () => {
    expect(shuffled([])).toEqual([]);
    expect(shuffled(["a"])).toEqual(["a"]);
  });
});

describe("initialState", () => {
  const cards = [card(1), card(2), card(3)];

  it("mixed: каждая карточка — два этапа, начинаем с выбора", () => {
    const state = initialState(cards, settings());
    expect(state.queue).toEqual([
      { cardId: 1, stage: "choice" },
      { cardId: 2, stage: "choice" },
      { cardId: 3, stage: "choice" },
    ]);
    expect(state.totalPoints).toBe(6);
    expect(state.points).toBe(0);
    expect(state.learned).toEqual([]);
  });

  it("input: один этап ввода", () => {
    const state = initialState(cards, settings({ mode: "input" }));
    expect(state.queue.every((item) => item.stage === "input")).toBe(true);
    expect(state.totalPoints).toBe(3);
  });

  it("shuffle использует переданный random", () => {
    const state = initialState(cards, settings({ shuffle: true, mode: "choice" }), () => 0);
    expect(state.queue.map((item) => item.cardId)).toEqual([2, 3, 1]);
  });
});

describe("applyAnswer", () => {
  it("ошибка переносит карточку в конец без очков", () => {
    const state = initialState([card(1), card(2)], settings());
    const next = applyAnswer(state, false, "mixed");
    expect(next.queue.map((item) => item.cardId)).toEqual([2, 1]);
    expect(next.points).toBe(0);
  });

  it("mixed: верный выбор вставляет этап ввода через две карточки", () => {
    const state = initialState([card(1), card(2), card(3), card(4)], settings());
    const next = applyAnswer(state, true, "mixed");
    expect(next.queue).toEqual([
      { cardId: 2, stage: "choice" },
      { cardId: 3, stage: "choice" },
      { cardId: 1, stage: "input" },
      { cardId: 4, stage: "choice" },
    ]);
    expect(next.points).toBe(1);
    expect(next.learned).toEqual([]);
  });

  it("mixed: последняя карточка получает этап ввода сразу", () => {
    const state = initialState([card(1)], settings());
    const next = applyAnswer(state, true, "mixed");
    expect(next.queue).toEqual([{ cardId: 1, stage: "input" }]);
  });

  it("верный ввод — карточка выучена", () => {
    const state: LearnState = { queue: [{ cardId: 1, stage: "input" }], learned: [], points: 1, totalPoints: 2 };
    const next = applyAnswer(state, true, "mixed");
    expect(next.queue).toEqual([]);
    expect(next.learned).toEqual([1]);
    expect(next.points).toBe(2);
  });

  it("полный проход mixed набирает все очки", () => {
    let state = initialState([card(1), card(2), card(3)], settings());
    let guard = 0;
    while (state.queue.length > 0 && guard < 20) {
      state = applyAnswer(state, true, "mixed");
      guard += 1;
    }
    expect(state.points).toBe(state.totalPoints);
    expect([...state.learned].sort()).toEqual([1, 2, 3]);
  });

  it("пустая очередь возвращает то же состояние", () => {
    const state: LearnState = { queue: [], learned: [1], points: 2, totalPoints: 2 };
    expect(applyAnswer(state, true, "choice")).toBe(state);
  });
});

describe("тексты карточки", () => {
  const item = card(1, { word: "cat", translations_ru: ["кот", "кошка"] });

  it("promptText и answerText зависят от направления", () => {
    expect(promptText(item, "en_ru")).toBe("cat");
    expect(promptText(item, "ru_en")).toBe("кот, кошка");
    expect(answerText(item, "en_ru")).toBe("кот");
    expect(answerText(item, "ru_en")).toBe("cat");
  });

  it("answerText без переводов возвращает слово", () => {
    expect(answerText(card(2, { word: "dog", translations_ru: [] }), "en_ru")).toBe("dog");
  });

  it("showsContext различает слова и выражения", () => {
    const options = settings({ contextForWords: false, contextForExpressions: true });
    expect(showsContext(item, options)).toBe(false);
    expect(showsContext(card(2, { kind: "idiom" }), options)).toBe(true);
  });
});

describe("buildOptions", () => {
  it("правильный ответ всегда среди 4 уникальных вариантов", () => {
    const cards = [1, 2, 3, 4, 5, 6].map((id) => card(id));
    const target = cards[0] as EnglishCard;
    const options = buildOptions(target, cards, "en_ru", sequence([0.2, 0.7, 0.4]));
    expect(options).toHaveLength(4);
    expect(options).toContain("слово1");
    expect(new Set(options.map((option) => option.toLowerCase())).size).toBe(4);
  });

  it("сначала берёт варианты той же части речи", () => {
    const target = card(1, { pos: "VERB" });
    const cards = [target, card(2, { pos: "VERB" }), card(3, { pos: "VERB" }), card(4, { pos: "VERB" }), card(5), card(6)];
    const options = buildOptions(target, cards, "en_ru", () => 0.5);
    expect([...options].sort()).toEqual(["слово1", "слово2", "слово3", "слово4"]);
  });

  it("отбрасывает дубли без учёта регистра и не падает при малом наборе", () => {
    const target = card(1, { translations_ru: ["Дом"] });
    const cards = [target, card(2, { translations_ru: ["дом"] }), card(3, { translations_ru: ["сад"] })];
    const options = buildOptions(target, cards, "en_ru", () => 0.5);
    expect([...options].sort()).toEqual(["Дом", "сад"]);
  });
});

describe("contextLine", () => {
  const item = card(1, {
    word: "give up",
    surface_form: "gave up",
    example: "She gave up. Never give up! (GIVE UP)",
  });

  it("en_ru показывает пример как есть", () => {
    expect(contextLine(item, "en_ru")).toBe(item.example);
  });

  it("ru_en маскирует форму из текста и словарную форму без учёта регистра", () => {
    expect(contextLine(item, "ru_en")).toBe("She _____. Never _____! (_____)");
  });

  it("экранирует спецсимволы регулярных выражений", () => {
    const tricky = card(2, { word: "a.k.a. (aka)", surface_form: null, example: "Bob a.k.a. (aka) Rob; abkxa" });
    expect(contextLine(tricky, "ru_en")).toBe("Bob _____ Rob; abkxa");
  });

  it("не маскирует слово внутри других слов", () => {
    const short = card(4, { word: "us", surface_form: null, example: "Let us take the bus" });
    expect(contextLine(short, "ru_en")).toBe("Let _____ take the bus");
  });

  it("границы слова работают для кириллицы", () => {
    const cyrillic = card(5, { word: "кот", surface_form: null, example: "Кот и котенок, скот, кот." });
    expect(contextLine(cyrillic, "ru_en")).toBe("_____ и котенок, скот, _____.");
  });

  it("фраза из нескольких слов маскируется целиком и только по границам", () => {
    const phrase = card(6, { word: "look up", surface_form: null, example: "Look  up the word, overlook upward" });
    expect(contextLine(phrase, "ru_en")).toBe("_____ the word, overlook upward");
  });

  it("пустая форма не маскирует всё подряд", () => {
    const blank = card(3, { word: "cat", surface_form: "  ", example: "The cat sat" });
    expect(contextLine(blank, "ru_en")).toBe("The _____ sat");
  });
});
