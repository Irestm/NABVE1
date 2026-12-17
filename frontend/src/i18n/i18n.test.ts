import { afterEach, describe, expect, it } from "vitest";
import { PHRASES, pluralIndex, setInterfaceLanguage, t } from ".";

const placeholders = (text: string): string[] => (text.match(/\{\w+\}/g) ?? []).sort();

afterEach(() => setInterfaceLanguage("ru"));

describe("переводы интерфейса", () => {
  it("у каждой фразы есть оба перевода с теми же подстановками", () => {
    for (const [key, translations] of Object.entries(PHRASES)) {
      for (const text of translations) {
        expect(text.trim(), key).not.toBe("");
        expect(placeholders(text), key).toEqual(placeholders(key));
      }
    }
  });

  it("переключает язык и подставляет значения", () => {
    expect(t("Открыть: {prompt}", { prompt: "x" })).toBe("Открыть: x");
    setInterfaceLanguage("en");
    expect(t("Открыть: {prompt}", { prompt: "x" })).toBe("Open: x");
    setInterfaceLanguage("uk");
    expect(t("Сохранить")).toBe("Зберегти");
  });

  it("выбирает форму числа по правилам языка", () => {
    expect([1, 3, 5, 11, 21].map(pluralIndex)).toEqual([0, 1, 2, 2, 0]);
    setInterfaceLanguage("en");
    expect([1, 2, 21].map(pluralIndex)).toEqual([0, 2, 2]);
  });
});
