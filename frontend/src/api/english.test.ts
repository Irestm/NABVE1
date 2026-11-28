import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  deleteCard,
  getEpisodeCards,
  getLevelFilter,
  importSrt,
  resetLevelFilter,
  saveLevelFilter,
  sendAnswer,
  startSession,
  type LearnSettings,
  type LevelFilter,
} from "./english";

interface RecordedCall {
  url: string;
  init: RequestInit;
}

let calls: RecordedCall[] = [];
let responseBody: unknown = {};
let responseStatus: number = 200;

const SETTINGS: LearnSettings = {
  shuffle: true,
  direction: "en_ru",
  mode: "mixed",
  contextForWords: false,
  contextForExpressions: true,
};

beforeEach(() => {
  calls = [];
  responseBody = {};
  responseStatus = 200;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      calls.push({ url: String(input), init: init ?? {} });
      return new Response(JSON.stringify(responseBody), { status: responseStatus });
    }),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function lastCall(): RecordedCall {
  const call = calls[calls.length - 1];
  if (!call) {
    throw new Error("fetch was not called");
  }
  return call;
}

describe("english api", () => {
  it("getEpisodeCards добавляет include_archived только по запросу", async () => {
    responseBody = [];
    await getEpisodeCards(5);
    expect(lastCall().url).toBe("/api/english/episodes/5/cards");
    await getEpisodeCards(5, true);
    expect(lastCall().url).toBe("/api/english/episodes/5/cards?include_archived=true");
  });

  it("importSrt кладёт в форму только заданные поля", async () => {
    responseBody = { title: {} };
    const file = new File(["1\n00:00:01,000 --> 00:00:02,000\nHi\n"], "ep1.srt");
    await importSrt({ title: "Friends", kind: "series", season: 1, episode: 0, splitMovie: false }, file);
    const call = lastCall();
    expect(call.url).toBe("/api/english/import/srt");
    expect(call.init.method).toBe("POST");
    const form = call.init.body as FormData;
    expect(form.get("series_title")).toBe("Friends");
    expect(form.get("kind")).toBe("series");
    expect(form.get("season")).toBe("1");
    expect(form.get("episode")).toBe("0");
    expect(form.get("split_movie")).toBe("false");
    expect(form.has("year")).toBe(false);
    expect(form.has("part_minutes")).toBe(false);
    expect((form.get("file") as File).name).toBe("ep1.srt");
  });

  it("importSrt отдаёт detail ошибки", async () => {
    responseStatus = 400;
    responseBody = { detail: "Пустой файл субтитров" };
    await expect(importSrt({ title: "X", kind: "movie" }, new File([""], "x.srt"))).rejects.toThrow(
      "Пустой файл субтитров",
    );
  });

  it("фильтры уровня: global без scope_id, title/episode — с ним", async () => {
    responseBody = { levels: [], include_unleveled: false, mwe_mode: "always", source: "global" };
    await getLevelFilter("global", 9);
    expect(lastCall().url).toBe("/api/english/filters/global");
    await getLevelFilter("title", 9);
    expect(lastCall().url).toBe("/api/english/filters/title?scope_id=9");
    await getLevelFilter("episode");
    expect(lastCall().url).toBe("/api/english/filters/episode");
  });

  it("saveLevelFilter и resetLevelFilter используют PUT и DELETE", async () => {
    const filter: LevelFilter = { levels: ["B1"], include_unleveled: true, mwe_mode: "follow_levels" };
    await saveLevelFilter("episode", filter, 3);
    expect(lastCall().url).toBe("/api/english/filters/episode?scope_id=3");
    expect(lastCall().init.method).toBe("PUT");
    expect(JSON.parse(String(lastCall().init.body))).toEqual(filter);
    await resetLevelFilter("episode", 3);
    expect(lastCall().init.method).toBe("DELETE");
  });

  it("startSession и sendAnswer шлют ожидаемые тела", async () => {
    await startSession(4, SETTINGS);
    expect(lastCall().url).toBe("/api/english/episodes/4/sessions");
    expect(JSON.parse(String(lastCall().init.body))).toEqual(SETTINGS);
    await sendAnswer(11, 22, "input", "кот");
    expect(lastCall().url).toBe("/api/english/sessions/11/answers");
    expect(JSON.parse(String(lastCall().init.body))).toEqual({ card_id: 22, mode: "input", answer: "кот" });
  });

  it("deleteCard использует DELETE и ничего не возвращает", async () => {
    responseBody = { deleted: true };
    await expect(deleteCard(8)).resolves.toBeUndefined();
    expect(lastCall().url).toBe("/api/english/cards/8");
    expect(lastCall().init.method).toBe("DELETE");
  });
});
