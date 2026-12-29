import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { StoredPin } from "../api/quickPanel";
import { QuickPanel } from "../quickPanel/QuickPanel";
import { QuickPanelProvider } from "../quickPanel/QuickPanelProvider";
import type { BoardGameState } from "../types";
import { BoardGamesPanel } from "./BoardGamesPanel";

vi.mock("./MinesweeperGame", () => ({ MinesweeperGame: () => <p>поле сапёра</p> }));
vi.mock("./SolitaireGame", () => ({ SolitaireGame: () => <p>стол пасьянса</p> }));

const STORAGE_KEY = "boardGameDifficulty";

let current: BoardGameState | null = null;
let starts: Record<string, unknown>[] = [];
let startFails = false;

function state(kind: BoardGameState["kind"], overrides: Partial<BoardGameState> = {}): BoardGameState {
  return {
    kind,
    board_svg: `<svg aria-label="доска ${kind}"></svg>`,
    difficulty: "medium",
    is_check: false,
    is_over: false,
    last_engine_move: null,
    last_engine_move_from: null,
    last_engine_move_to: null,
    last_player_move: null,
    legal_move_squares: [],
    legal_moves: [],
    mistake_message: null,
    result: null,
    ...overrides,
  };
}

function pin(id: string): StoredPin {
  return { id, title: id, icon: null };
}

beforeEach(() => {
  current = null;
  starts = [];
  startFails = false;
  window.localStorage.clear();
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
      const url = String(input);
      if (url === "/api/quick-panel/pins") {
        return new Response(JSON.stringify([pin("game:chess"), pin("game:minesweeper"), pin("game:solitaire")]));
      }
      if (url === "/api/boardgames/start") {
        const body = JSON.parse(String(init?.body)) as { kind: BoardGameState["kind"] };
        starts.push(body);
        current = state(body.kind);
        return new Response(JSON.stringify(startFails ? {} : current), { status: startFails ? 500 : 200 });
      }
      return new Response(JSON.stringify(current));
    }),
  );
});

afterEach(() => {
  cleanup();
  window.localStorage.clear();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function show(): void {
  render(
    <QuickPanelProvider onNavigate={vi.fn()}>
      <QuickPanel />
      <BoardGamesPanel />
    </QuickPanelProvider>,
  );
}

async function openPinned(title: string): Promise<void> {
  const open = await waitFor(() => {
    const found = [...document.querySelectorAll<HTMLButtonElement>(".quick-panel__open")].find((item) => item.title === title);
    expect(found).toBeTruthy();
    return found as HTMLButtonElement;
  });
  fireEvent.click(open);
}

describe("настольные игры из быстрого доступа", () => {
  it("закреплённые шахматы начинаются один раз с выбранной сложностью", async () => {
    window.localStorage.setItem(STORAGE_KEY, "hard");
    show();
    await openPinned("Шахматы");
    await openPinned("Шахматы");
    expect(await screen.findByLabelText("доска chess")).toBeTruthy();
    expect(starts).toEqual([expect.objectContaining({ kind: "chess", difficulty: "hard" })]);
  });

  it("незаконченная партия того же вида не сбрасывается", async () => {
    current = state("chess");
    show();
    await screen.findByLabelText("доска chess");
    await openPinned("Шахматы");
    expect(starts).toEqual([]);
    expect(screen.queryByText("Сначала закончите текущую партию.")).toBeNull();
  });

  it("другая незаконченная партия просит закончить её", async () => {
    current = state("checkers");
    show();
    await screen.findByLabelText("доска checkers");
    await openPinned("Шахматы");
    expect(await screen.findByText("Сначала закончите текущую партию.")).toBeTruthy();
    expect(starts).toEqual([]);
  });

  it("после конца партии начинается новая", async () => {
    current = state("checkers", { is_over: true, result: "Ничья" });
    show();
    await screen.findByLabelText("доска checkers");
    await openPinned("Шахматы");
    expect(await screen.findByLabelText("доска chess")).toBeTruthy();
  });

  it("сапёр и пасьянс сменяют друг друга и отпускают к выбору", async () => {
    show();
    await openPinned("Сапёр");
    expect(await screen.findByText("поле сапёра")).toBeTruthy();
    await openPinned("Пасьянс");
    expect(await screen.findByText("стол пасьянса")).toBeTruthy();
    expect(screen.queryByText("поле сапёра")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "← Выбрать другую игру" }));
    expect(screen.getByRole("slider")).toBeTruthy();
  });

  it("сбой запуска виден и не блокирует повтор", async () => {
    startFails = true;
    show();
    await openPinned("Шахматы");
    expect(await screen.findByText("Не удалось начать игру.")).toBeTruthy();
    startFails = false;
    await openPinned("Шахматы");
    expect(await screen.findByLabelText("доска chess")).toBeTruthy();
  });
});

describe("сложность", () => {
  it("запоминается, а неверное сохранённое значение заменяется средней", async () => {
    window.localStorage.setItem(STORAGE_KEY, "мусор");
    render(<BoardGamesPanel />);
    const slider = (await screen.findByRole("slider")) as HTMLInputElement;
    expect(slider.value).toBe("3");
    fireEvent.change(slider, { target: { value: "0" } });
    expect(window.localStorage.getItem(STORAGE_KEY)).toBe("very_easy");
  });
});
