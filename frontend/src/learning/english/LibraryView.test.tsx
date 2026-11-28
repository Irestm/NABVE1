import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { EnglishEpisode, EnglishLibrary, EnglishTitle } from "../../api/english";
import { LibraryView } from "./LibraryView";

vi.mock("./ImportPanel", () => ({ ImportPanel: () => <div data-testid="import-panel" /> }));
vi.mock("./CredentialsDialog", () => ({
  CredentialsDialog: ({ onClose }: { onClose: () => void }) => (
    <div role="dialog" aria-label="credentials">
      <button type="button" onClick={onClose}>
        закрыть-ключи
      </button>
    </div>
  ),
}));
vi.mock("./FilterOverrideDialog", () => ({
  FilterOverrideDialog: ({ scope, scopeId, label }: { scope: string; scopeId: number; label: string }) => (
    <div role="dialog" aria-label="override">{`${scope}:${scopeId}:${label}`}</div>
  ),
}));

function episode(id: number, overrides: Partial<EnglishEpisode> = {}): EnglishEpisode {
  return {
    id,
    title_id: 1,
    season: 1,
    episode: id,
    part: null,
    start_ms: null,
    end_ms: null,
    code: `S01E0${id}`,
    title: null,
    source: "opensubtitles",
    word_count: 100,
    card_count: 10,
    words: 8,
    phrases: 2,
    display_name: `Серия ${id}`,
    has_override: false,
    ...overrides,
  };
}

function title(overrides: Partial<EnglishTitle> = {}): EnglishTitle {
  return {
    id: 1,
    kind: "series",
    name: "Friends",
    year: 1994,
    imdb_id: null,
    display_name: "Friends (1994)",
    words: 21,
    phrases: 5,
    has_override: false,
    episodes: [episode(1), episode(2, { source: "ai_guess", card_count: 0, has_override: true, title: "The One" })],
    ...overrides,
  };
}

function library(titles: EnglishTitle[]): EnglishLibrary {
  return { titles, cefr_attribution: "CEFR-J", lexicon_attribution: "Wiktionary" };
}

interface Handlers {
  onOpen: ReturnType<typeof vi.fn>;
  onImported: ReturnType<typeof vi.fn>;
  onOpenSettings: ReturnType<typeof vi.fn>;
  onFiltersChanged: ReturnType<typeof vi.fn>;
}

function renderView(value: EnglishLibrary | null, error: string = ""): Handlers {
  const handlers: Handlers = {
    onOpen: vi.fn(),
    onImported: vi.fn(),
    onOpenSettings: vi.fn(),
    onFiltersChanged: vi.fn(),
  };
  render(<LibraryView library={value} error={error} {...handlers} />);
  return handlers;
}

afterEach(() => {
  cleanup();
});

describe("LibraryView", () => {
  it("показывает загрузку и ошибку", () => {
    renderView(null, "Не удалось загрузить библиотеку");
    expect(screen.getByText("Загрузка библиотеки…")).toBeTruthy();
    expect(screen.getByText("Не удалось загрузить библиотеку")).toBeTruthy();
    expect(screen.getByTestId("import-panel")).toBeTruthy();
  });

  it("пустая библиотека", () => {
    renderView(library([]));
    expect(screen.getByText("Пока пусто")).toBeTruthy();
    expect(screen.getByText("Уровни слов: CEFR-J. Выражения: Wiktionary.")).toBeTruthy();
  });

  it("сериал: метаданные, бейджи и открытие серии", () => {
    const show = title();
    const handlers = renderView(library([show]));
    expect(screen.getByText("2 эп. · 21 слово, 5 фраз")).toBeTruthy();
    expect(screen.getByText("неточно")).toBeTruthy();
    expect(screen.getByText("карточки не созданы")).toBeTruthy();
    expect(screen.getByText("свои уровни")).toBeTruthy();
    expect(screen.getByText("The One")).toBeTruthy();
    fireEvent.click(screen.getByText("Серия 2"));
    expect(handlers.onOpen).toHaveBeenCalledWith(show, show.episodes[1]);
  });

  it("сворачивает и разворачивает папку", () => {
    renderView(library([title()]));
    const head = screen.getByRole("button", { name: /Friends \(1994\)/ });
    expect(head.getAttribute("aria-expanded")).toBe("true");
    fireEvent.click(head);
    expect(head.getAttribute("aria-expanded")).toBe("false");
    expect(screen.queryByText("Серия 1")).toBeNull();
  });

  it("фильм: «целиком» или число частей", () => {
    renderView(
      library([
        title({ id: 1, kind: "movie", name: "Up", display_name: "Up", episodes: [episode(1)] }),
        title({ id: 2, kind: "movie", name: "Dune", display_name: "Dune", episodes: [episode(3), episode(4), episode(5)] }),
      ]),
    );
    expect(screen.getByText("целиком")).toBeTruthy();
    expect(screen.getByText("3 части")).toBeTruthy();
  });

  it("открывает диалоги ключей, настроек и уровней тайтла", () => {
    const handlers = renderView(library([title()]));
    fireEvent.click(screen.getByRole("button", { name: "Настройки английского" }));
    expect(handlers.onOpenSettings).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: /Источники субтитров/ }));
    expect(screen.getByRole("dialog", { name: "credentials" })).toBeTruthy();
    fireEvent.click(screen.getByText("закрыть-ключи"));
    expect(screen.queryByRole("dialog", { name: "credentials" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Свои настройки уровней для «Friends»" }));
    expect(screen.getByRole("dialog", { name: "override" }).textContent).toBe("title:1:Friends (1994)");
  });
});
