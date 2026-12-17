import { describe, expect, it } from "vitest";
import { formatTime, phrasesLabel, countLabel, wordsLabel } from "./format";

describe("countLabel", () => {
  it.each([
    [0, "0 слов"],
    [1, "1 слово"],
    [2, "2 слова"],
    [4, "4 слова"],
    [5, "5 слов"],
    [11, "11 слов"],
    [12, "12 слов"],
    [14, "14 слов"],
    [21, "21 слово"],
    [22, "22 слова"],
    [100, "100 слов"],
    [101, "101 слово"],
    [111, "111 слов"],
    [112, "112 слов"],
    [1001, "1001 слово"],
  ])("%i → %s", (count, expected) => {
    expect(wordsLabel(count)).toBe(expected);
  });

  it("фразы и произвольные формы", () => {
    expect(phrasesLabel(1)).toBe("1 фраза");
    expect(phrasesLabel(3)).toBe("3 фразы");
    expect(phrasesLabel(25)).toBe("25 фраз");
    expect(countLabel(2, "a", "b", "c")).toBe("2 b");
  });
});

describe("formatTime", () => {
  it.each([
    [0, "0:00"],
    [999, "0:00"],
    [1000, "0:01"],
    [61_500, "1:01"],
    [599_000, "9:59"],
    [3_599_999, "59:59"],
    [3_600_000, "1:00:00"],
    [3_723_000, "1:02:03"],
    [36_000_000, "10:00:00"],
  ])("%i мс → %s", (ms, expected) => {
    expect(formatTime(ms)).toBe(expected);
  });
});
