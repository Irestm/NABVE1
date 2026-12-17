import { describe, expect, it } from "vitest";
import type { EnglishCard, LevelFilter } from "../../api/english";
import {
  DEFAULT_FILTER,
  ITEM_KINDS,
  KIND_LABELS,
  admits,
  applyFilter,
  filterSummary,
  isFilterEmpty,
  sensesByLemma,
} from "./levelFilter";

type FilterCard = Pick<EnglishCard, "kind" | "cefr">;

function filter(overrides: Partial<LevelFilter> = {}): LevelFilter {
  return { ...DEFAULT_FILTER, ...overrides };
}

describe("isFilterEmpty", () => {
  it("пуст, только если нет уровней и не включены слова без уровня", () => {
    expect(isFilterEmpty(filter({ levels: [], include_unleveled: false }))).toBe(true);
    expect(isFilterEmpty(filter({ levels: [], include_unleveled: true }))).toBe(false);
    expect(isFilterEmpty(filter({ levels: ["A1"] }))).toBe(false);
  });
});

describe("admits", () => {
  it("слова — по уровню", () => {
    const current = filter({ levels: ["B1", "B2"], mwe_mode: "follow_levels" });
    expect(admits({ kind: "word", cefr: "B1" }, current)).toBe(true);
    expect(admits({ kind: "word", cefr: "A1" }, current)).toBe(false);
    expect(admits({ kind: "word", cefr: "C1" }, current)).toBe(false);
  });

  it("слова без уровня — по флагу include_unleveled", () => {
    expect(admits({ kind: "word", cefr: null }, filter({ include_unleveled: false }))).toBe(false);
    expect(admits({ kind: "word", cefr: null }, filter({ include_unleveled: true }))).toBe(true);
  });

  it("выражения при mwe_mode=always проходят всегда", () => {
    const current = filter({ levels: ["A1"], mwe_mode: "always" });
    expect(admits({ kind: "idiom", cefr: "C2" }, current)).toBe(true);
    expect(admits({ kind: "phrasal_verb", cefr: null }, current)).toBe(true);
    expect(admits({ kind: "word", cefr: "C2" }, current)).toBe(false);
  });

  it("выражения при follow_levels фильтруются как слова", () => {
    const current = filter({ levels: ["A1"], mwe_mode: "follow_levels" });
    expect(admits({ kind: "idiom", cefr: "C2" }, current)).toBe(false);
    expect(admits({ kind: "idiom", cefr: "A1" }, current)).toBe(true);
  });

  it("пустой фильтр не пропускает даже выражения", () => {
    expect(admits({ kind: "idiom", cefr: "A1" }, filter({ levels: [], include_unleveled: false, mwe_mode: "always" }))).toBe(
      false,
    );
  });
});

describe("applyFilter", () => {
  it("сохраняет порядок и тип элементов", () => {
    const cards: Array<FilterCard & { id: number }> = [
      { id: 1, kind: "word", cefr: "A1" },
      { id: 2, kind: "word", cefr: "B1" },
      { id: 3, kind: "slang", cefr: null },
    ];
    expect(applyFilter(cards, DEFAULT_FILTER).map((item) => item.id)).toEqual([2, 3]);
  });
});

describe("filterSummary", () => {
  it("перечисляет уровни в каноническом порядке", () => {
    expect(filterSummary(filter({ levels: ["B2", "A1"], include_unleveled: true, mwe_mode: "follow_levels" }))).toBe(
      "A1 · B2 · без уровня · выражения — по уровням",
    );
    expect(filterSummary(DEFAULT_FILTER)).toBe("A2 · B1 · B2 · выражения — все");
  });

  it("пустой фильтр", () => {
    expect(filterSummary(filter({ levels: [], include_unleveled: false }))).toBe("уровни не выбраны");
  });
});

describe("справочники", () => {
  it("у каждого вида есть подпись", () => {
    expect(ITEM_KINDS.every((kind) => KIND_LABELS[kind].key.length > 0)).toBe(true);
    expect(new Set(ITEM_KINDS).size).toBe(ITEM_KINDS.length);
  });

  it("sensesByLemma считает значения по лемме", () => {
    const cards = [{ lemma: "run" }, { lemma: "run" }, { lemma: "set" }] as EnglishCard[];
    expect(Object.fromEntries(sensesByLemma(cards))).toEqual({ run: 2, set: 1 });
  });
});
