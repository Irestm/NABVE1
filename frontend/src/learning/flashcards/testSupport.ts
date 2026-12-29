import { vi } from "vitest";
import type { Game, Overview, Question, SetDetails, SetSummary } from "../../api/flashcards";

export interface ServerCall {
  method: string;
  path: string;
  body: Record<string, unknown> | null;
}

export interface FlashcardsServer {
  calls: ServerCall[];
  on: (route: string, ...answers: unknown[]) => void;
  hold: (route: string) => (answer: unknown) => void;
  bodies: (route: string) => (Record<string, unknown> | null)[];
}

const ROOT = "/api/flashcards";

export const FRUITS: SetSummary = { id: 7, title: "Фрукты", lang: null, total: 4, learned: 1, percent: 8, paused_percent: null };
export const CITIES: SetSummary = { id: 9, title: "Города", lang: "en", total: 3, learned: 3, percent: 100, paused_percent: null };

export const OVERVIEW: Overview = {
  sets: [FRUITS, CITIES],
  problem_count: 2,
  streak: { days: 3, status: "active", filled: 3, achievements: [], note: null },
  max_sets: 100,
  max_terms: 500,
  voice_languages: ["en", "sk"],
};

export function details(summary: SetSummary, terms: string[]): SetDetails {
  return {
    summary,
    parts: { learn: 25, test: 0, match: 0 },
    words: terms.map((term, index) => ({ id: index + 1, term, definition: `${term}-перевод`, learned: false })),
  };
}

export function question(overrides: Partial<Question> = {}): Question {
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

export function game(overrides: Partial<Game> = {}): Game {
  return {
    step: 5,
    mode: "cards",
    variant: "cards",
    set_id: 7,
    title: "Фрукты",
    finished: false,
    percent: 10,
    cards: null,
    learn: null,
    test: null,
    match: null,
    study: null,
    feedback: null,
    new_day: null,
    ...overrides,
  };
}

export function learnView(asked: Question | null): NonNullable<Game["learn"]> {
  return {
    kind: "deep",
    portion: 1,
    portions: 2,
    left: 4,
    streak: 0,
    right: 4,
    wrong: 3,
    words: 4,
    problem_run: false,
    problem_words: [],
    question: asked,
  };
}

export function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status });
}

export function stubFlashcardsServer(): FlashcardsServer {
  const calls: ServerCall[] = [];
  const queues = new Map<string, unknown[]>();
  const on = (route: string, ...answers: unknown[]): void => {
    queues.set(route, answers);
  };
  on("GET /sets", OVERVIEW);
  on("GET /game", null);
  on("GET /sets/7", details(FRUITS, ["apple", "pear"]));
  on("GET /sets/9", details(CITIES, ["London"]));

  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
      const path = String(input).replace(ROOT, "");
      const method = init?.method ?? "GET";
      calls.push({
        method,
        path,
        body: typeof init?.body === "string" ? (JSON.parse(init.body) as Record<string, unknown>) : null,
      });
      const queue = queues.get(`${method} ${path}`);
      if (!queue) {
        return json({ detail: `нет ответа для ${method} ${path}` }, 404);
      }
      const answer = await (queue.length > 1 ? queue.shift() : queue[0]);
      return answer instanceof Response ? answer.clone() : json(answer);
    }),
  );

  return {
    calls,
    on,
    hold: (route) => {
      let release: (answer: unknown) => void = () => undefined;
      on(
        route,
        new Promise<unknown>((resolve) => {
          release = resolve;
        }),
      );
      return release;
    },
    bodies: (route) => calls.filter((call) => `${call.method} ${call.path}` === route).map((call) => call.body),
  };
}
