import { StrictMode } from "react";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LearningPage } from "../LearningPage";
import { CITIES, FRUITS, OVERVIEW, details, json, stubFlashcardsServer } from "./testSupport";
import type { FlashcardsServer } from "./testSupport";
import { voiceLanguageLabel } from "./voiceLanguages";

let server: FlashcardsServer;

beforeEach(() => {
  server = stubFlashcardsServer();
  vi.spyOn(console, "error").mockImplementation(() => undefined);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function show(): void {
  render(
    <StrictMode>
      <LearningPage />
    </StrictMode>,
  );
}

async function click(name: string | RegExp): Promise<void> {
  fireEvent.click(await screen.findByRole("button", { name }));
}

function button(name: string): HTMLButtonElement {
  return screen.getByRole("button", { name }) as HTMLButtonElement;
}

describe("список наборов", () => {
  it("сбой загрузки можно повторить", async () => {
    server.on("GET /sets", json({ detail: "нет связи" }, 503), OVERVIEW);
    show();
    expect((await screen.findByRole("alert")).textContent).toBe("нет связи");
    await click("Повторить");
    expect(await screen.findByRole("button", { name: /Фрукты/ })).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("пустая библиотека подсказывает, что делать", async () => {
    server.on("GET /sets", { ...OVERVIEW, sets: [], problem_count: 0 });
    show();
    expect(await screen.findByText("Наборов пока нет")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Объединить" })).toBeNull();
  });

  it("с одним словом общая проверка недоступна", async () => {
    server.on("GET /sets", { ...OVERVIEW, sets: [{ ...FRUITS, total: 1 }] });
    show();
    expect(((await screen.findByRole("button", { name: /^.*Проверить все слова/ })) as HTMLButtonElement).disabled).toBe(true);
  });
});

describe("создание и импорт", () => {
  it("набор без замечаний открывается сразу", async () => {
    server.on("POST /sets", { set_id: 9, added: 1, skipped: 0, bad_lines: [] });
    show();
    await click("Новый набор");
    expect(button("Создать").disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Название"), { target: { value: "Города" } });
    fireEvent.change(screen.getByLabelText(/^Слова/), { target: { value: "London - Лондон" } });
    fireEvent.change(screen.getByLabelText("Язык озвучки"), { target: { value: "sk" } });
    fireEvent.click(button("Создать"));
    fireEvent.click(button("Создать"));
    expect(await screen.findByText("London")).toBeTruthy();
    expect(server.bodies("POST /sets")).toEqual([{ title: "Города", text: "London - Лондон", lang: "sk" }]);
  });

  it("отказ сервера оставляет введённое", async () => {
    server.on("POST /sets", json({ detail: "Набор уже есть" }, 409));
    show();
    await click("Новый набор");
    fireEvent.change(screen.getByLabelText("Название"), { target: { value: "Города" } });
    fireEvent.change(screen.getByLabelText(/^Слова/), { target: { value: "a - б" } });
    fireEvent.click(button("Создать"));
    expect((await screen.findByRole("alert")).textContent).toBe("Набор уже есть");
    expect((screen.getByLabelText("Название") as HTMLInputElement).value).toBe("Города");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("длинный список плохих строк обрезан", async () => {
    const lines = Array.from({ length: 40 }, (_, index) => index + 1);
    server.on("POST /sets", { set_id: 9, added: 1, skipped: 2, bad_lines: lines });
    show();
    await click("Новый набор");
    fireEvent.change(screen.getByLabelText("Название"), { target: { value: "Города" } });
    fireEvent.change(screen.getByLabelText(/^Слова/), { target: { value: "a - б" } });
    fireEvent.click(button("Создать"));
    expect((await screen.findByText(/^Строки без разделителя/)).textContent).toMatch(/: 1, .*, 15$/);
    expect(screen.getByText("Пропущено повторов или сверх лимита: 2")).toBeTruthy();
  });

  it("импорт объясняет каждый набор и обновляет список", async () => {
    const base = { set_id: 11, added: 2, skipped: 0, bad_lines: 0 };
    server.on("POST /import", [
      { ...base, title: "Звери", status: "created" },
      { ...base, title: "Фрукты", status: "merged", skipped: 1, bad_lines: 3 },
      { ...base, title: "Лишний", status: "limit", set_id: null, added: 0 },
    ]);
    show();
    await click("Импорт из Claude");
    fireEvent.change(screen.getByLabelText("Ответ Claude"), { target: { value: "# Звери" } });
    fireEvent.click(button("Импортировать"));
    const status = await screen.findByRole("status");
    expect(within(status).getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "«Звери» — создан, слов: 2",
      "«Фрукты» — дополнен, новых слов: 2Пропущено повторов или сверх лимита: 1Строк без пары: 3",
      "«Лишний» — достигнут лимит наборов",
    ]);
    server.on("GET /sets", { ...OVERVIEW, sets: [{ ...FRUITS, title: "Звери" }] });
    fireEvent.click(button("Готово"));
    expect(await screen.findByRole("button", { name: /Звери/ })).toBeTruthy();
  });

  it("промт копируется, а запрет буфера обмена виден", async () => {
    const writeText = vi.fn<(text: string) => Promise<void>>().mockResolvedValueOnce().mockRejectedValue(new Error("буфер закрыт"));
    vi.stubGlobal("navigator", { clipboard: { writeText } });
    server.on("GET /prompt", { text: "промт" });
    show();
    await click("Импорт из Claude");
    await click("Скопировать промт");
    await click("Скопировано");
    expect(writeText).toHaveBeenCalledWith("промт");
    expect((await screen.findByRole("alert")).textContent).toBe("буфер закрыт");
  });
});

describe("объединение", () => {
  it("требует два набора, даёт переименовать и открывает новый", async () => {
    server.on("POST /merge/preview", { title: "Фрукты + Города", total: 7 });
    server.on("POST /merge", { set_id: 12 });
    server.on("GET /sets/12", details({ ...CITIES, id: 12, title: "Всё" }, ["plum"]));
    show();
    await click("Объединить");
    const [fruits, cities] = screen.getAllByRole("checkbox") as [HTMLElement, HTMLElement];
    fireEvent.click(cities);
    fireEvent.click(fruits);
    fireEvent.click(fruits);
    expect(button("Далее").disabled).toBe(true);
    fireEvent.click(fruits);
    fireEvent.click(button("Далее"));
    const title = (await screen.findByLabelText("Название")) as HTMLInputElement;
    expect(title.value).toBe("Фрукты + Города");
    expect(screen.getByText("Слов в новом наборе: 7")).toBeTruthy();
    fireEvent.change(title, { target: { value: "Всё" } });
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Объединить" }));
    expect(await screen.findByText("plum")).toBeTruthy();
    expect(server.bodies("POST /merge")).toEqual([{ set_ids: [9, 7], title: "Всё" }]);
  });
});

describe("экран набора", () => {
  it("смена языка озвучки сохраняется и перечитывается", async () => {
    server.on("PUT /sets/7/language", { done: true });
    show();
    await click(/Фрукты/);
    const select = (await screen.findByLabelText("Язык озвучки")) as HTMLSelectElement;
    server.on("GET /sets/7", details({ ...FRUITS, lang: "en" }, ["apple"]));
    fireEvent.change(select, { target: { value: "en" } });
    await waitFor(() => expect(select.value).toBe("en"));
    expect(server.bodies("PUT /sets/7/language")).toEqual([{ lang: "en" }]);
  });

  it("неизвестный язык набора остаётся в списке", async () => {
    server.on("GET /sets/7", details({ ...FRUITS, lang: "xx" }, ["apple"]));
    show();
    await click(/Фрукты/);
    expect(((await screen.findByLabelText("Язык озвучки")) as HTMLSelectElement).value).toBe("xx");
    expect([voiceLanguageLabel(null), voiceLanguageLabel("uk"), voiceLanguageLabel("xx")]).toEqual([
      "Определять по слову",
      "Украинский",
      "xx",
    ]);
  });

  it("проблемные слова нельзя удалить или дополнить, пустые не запускаются", async () => {
    server.on("GET /sets/0", details({ ...FRUITS, id: 0, title: "Проблемные слова" }, []));
    show();
    await click(/Проблемные слова/);
    expect(await screen.findByText("Проблемных слов нет")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Удалить набор" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Добавить слова" })).toBeNull();
    expect(screen.queryByRole("button", { name: /Листать и переворачивать/ })).toBeNull();
  });

  it("заучивание с паузы продолжается, а не начинается заново", async () => {
    server.on("GET /sets/7", details({ ...FRUITS, paused_percent: 40 }, ["apple"]));
    server.on("POST /game/resume/7", json({ detail: "пауза удалена" }, 404));
    show();
    await click(/Фрукты/);
    await click("Продолжить заучивание: 40%");
    expect((await screen.findByRole("alert")).textContent).toBe("пауза удалена");
    expect(server.bodies("POST /game")).toEqual([]);
  });

  it("неудачное удаление оставляет набор открытым", async () => {
    server.on("DELETE /sets/7", json({ detail: "сбой удаления" }, 500));
    show();
    await click(/Фрукты/);
    await click("Удалить набор");
    fireEvent.click(button("Удалить"));
    expect((await screen.findByRole("alert")).textContent).toBe("сбой удаления");
    expect(screen.getByText("apple")).toBeTruthy();
  });

  it("после добавления слов список обновляется", async () => {
    server.on("POST /sets/7/terms", { set_id: 7, added: 1, skipped: 0, bad_lines: [] });
    show();
    await click(/Фрукты/);
    await click("Добавить слова");
    fireEvent.change(screen.getByLabelText(/^Слова/), { target: { value: "plum - слива" } });
    server.on("GET /sets/7", details(FRUITS, ["apple", "plum"]));
    fireEvent.click(button("Добавить"));
    await click("Готово");
    expect(await screen.findByText("plum")).toBeTruthy();
  });
});
