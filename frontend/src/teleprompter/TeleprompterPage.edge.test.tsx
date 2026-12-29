import { StrictMode } from "react";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setInterfaceLanguage } from "../i18n";
import { TeleprompterPage } from "./TeleprompterPage";
import { TEST_SETTINGS, installDesktop, json, sliderOf, stubTeleprompterServer, testScript } from "./testSupport";
import type { ServerCall } from "./testSupport";

const FIRST = testScript(1, "Речь", "<div>Добрый вечер</div>");
const SECOND = testScript(2, "Тост", "<div>За дружбу</div>");

beforeEach(() => {
  vi.spyOn(console, "error").mockImplementation(() => undefined);
});

afterEach(() => {
  cleanup();
  delete window.assistantAPI;
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  setInterfaceLanguage("ru");
});

function show(): () => void {
  return render(
    <StrictMode>
      <TeleprompterPage />
    </StrictMode>,
  ).unmount;
}

async function editorWith(text: string): Promise<HTMLElement> {
  const editor = await screen.findByRole("textbox", { name: "Текст для суфлёра" });
  await waitFor(() => expect(editor.textContent).toBe(text));
  return editor;
}

function type(editor: HTMLElement, text: string): void {
  editor.innerHTML = `<div>${text}</div>`;
  fireEvent.input(editor);
}

function puts(calls: ServerCall[], path: string): (Record<string, unknown> | null)[] {
  return calls.filter((call) => call.method === "PUT" && call.path === path).map((call) => call.body);
}

function openFile(name: string, content: string | number[]): void {
  const bytes = typeof content === "string" ? new TextEncoder().encode(content) : new Uint8Array(content);
  const file = new File([bytes], name);
  Object.defineProperty(file, "arrayBuffer", { value: async () => bytes.buffer });
  fireEvent.change(document.querySelector('input[type="file"]') as HTMLInputElement, { target: { files: [file] } });
}

describe("сохранение текстов", () => {
  it("уход со страницы сразу сохраняет правку и настройки", async () => {
    const calls = stubTeleprompterServer([FIRST]);
    const leave = show();
    type(await editorWith("Добрый вечер"), "Новая речь");
    fireEvent.change(sliderOf("Ширина текста"), { target: { value: "50" } });
    leave();
    expect(puts(calls, "/scripts/1")).toEqual([{ title: "Речь", content: "<div>Новая речь</div>" }]);
    expect(puts(calls, "/settings")).toEqual([{ ...TEST_SETTINGS, text_width: 50 }]);
  });

  it("переключение текста сначала сохраняет правку", async () => {
    const calls = stubTeleprompterServer([FIRST, SECOND]);
    show();
    type(await editorWith("Добрый вечер"), "Новая речь");
    fireEvent.change(screen.getByRole("combobox", { name: "Выбрать текст" }), { target: { value: "2" } });
    await editorWith("За дружбу");
    const order = calls.map((call) => `${call.method} ${call.path}`);
    expect(order.indexOf("PUT /scripts/1")).toBeLessThan(order.indexOf("GET /scripts/2"));
    expect(puts(calls, "/scripts/1")).toHaveLength(1);
  });

  it("если сохранить не вышло, остаётся на тексте и отдаёт правку со следующей попыткой", async () => {
    let broken = true;
    const calls = stubTeleprompterServer([FIRST, SECOND], (call) =>
      broken && call.method === "PUT" ? json({ detail: "диск занят" }, 409) : undefined,
    );
    show();
    type(await editorWith("Добрый вечер"), "Новая речь");
    const choose = screen.getByRole("combobox", { name: "Выбрать текст" });
    fireEvent.change(choose, { target: { value: "2" } });
    expect((await screen.findByRole("alert")).textContent).toBe("диск занят");
    await editorWith("Новая речь");
    expect(screen.getByText(/Сохраняю/)).toBeTruthy();
    broken = false;
    fireEvent.change(choose, { target: { value: "2" } });
    await editorWith("За дружбу");
    expect(puts(calls, "/scripts/1")).toHaveLength(2);
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("быстрые правки уходят одним запросом с последним текстом", async () => {
    const calls = stubTeleprompterServer([FIRST]);
    show();
    const editor = await editorWith("Добрый вечер");
    ["а", "аб", "абв"].forEach((text) => type(editor, text));
    await waitFor(() => expect(screen.getByText(/Сохранено/)).toBeTruthy(), { timeout: 2000 });
    expect(puts(calls, "/scripts/1")).toEqual([{ title: "Речь", content: "<div>абв</div>" }]);
  });

  it("удаление последнего текста возвращает к пустому экрану", async () => {
    const calls = stubTeleprompterServer([FIRST]);
    show();
    type(await editorWith("Добрый вечер"), "правка");
    fireEvent.click(screen.getByRole("button", { name: "Удалить текст" }));
    fireEvent.click(screen.getByRole("button", { name: "Удалить" }));
    expect(await screen.findByText(/^Добавьте текст/)).toBeTruthy();
    expect(puts(calls, "/scripts/1")).toEqual([]);
  });

  it("сбой загрузки показывает причину вместо вечной загрузки", async () => {
    stubTeleprompterServer([], (call) => (call.path === "/scripts" ? json({ detail: "нет связи" }, 503) : undefined));
    show();
    expect((await screen.findByRole("alert")).textContent).toBe("нет связи");
    expect(screen.queryByText("Загрузка…")).toBeNull();
  });
});

describe("файлы", () => {
  it.each([
    ["речь.txt", "раз <b>\nдва", "речь", "<div>раз &lt;b&gt;</div><div>два</div>"],
    ["план.v2.md", "# Тема", "план.v2", "<h1>Тема</h1>"],
    ["страница.html", '<p onclick="x()">раз</p><script>x()</script>', "страница", "<p>раз</p>"],
    [`${"д".repeat(300)}.txt`, "раз", "д".repeat(200), "<div>раз</div>"],
  ])("открывает %s", async (name, text, title, content) => {
    const calls = stubTeleprompterServer([]);
    show();
    await screen.findByRole("button", { name: "Открыть файл" });
    openFile(name, text);
    await screen.findByRole("textbox", { name: "Название" });
    expect(calls.find((call) => call.method === "POST")?.body).toEqual({ title, content });
  });

  it.each([
    ["Windows-1251", [0xcf, 0xf0, 0xe8, 0xe2, 0xe5, 0xf2]],
    ["UTF-16", [0xff, 0xfe, 0x1f, 0x04, 0x40, 0x04, 0x38, 0x04, 0x32, 0x04, 0x35, 0x04, 0x42, 0x04]],
  ])("читает русский текст в кодировке %s", async (_encoding, bytes) => {
    stubTeleprompterServer([]);
    show();
    await screen.findByRole("button", { name: "Открыть файл" });
    openFile("речь.txt", bytes);
    await editorWith("Привет");
  });

  it("документ разбирает сервер, а ответ чистится", async () => {
    const calls = stubTeleprompterServer([], (call) =>
      call.path === "/import" ? json({ content: '<p style="color:red">раз<img src=x onerror="x()"></p>' }) : undefined,
    );
    show();
    await screen.findByRole("button", { name: "Открыть файл" });
    openFile("речь.docx", "");
    await screen.findByRole("textbox", { name: "Название" });
    expect(calls.find((call) => call.path === "/scripts" && call.method === "POST")?.body).toEqual({
      title: "речь",
      content: "<p>раз</p>",
    });
  });

  it("испорченный документ не создаёт пустой текст", async () => {
    const calls = stubTeleprompterServer([], (call) =>
      call.path === "/import" ? json({ detail: "Файл повреждён" }, 422) : undefined,
    );
    show();
    await screen.findByRole("button", { name: "Открыть файл" });
    openFile("речь.docx", "");
    expect((await screen.findByRole("alert")).textContent).toBe("Файл повреждён");
    expect(calls.some((call) => call.path === "/scripts" && call.method === "POST")).toBe(false);
  });

  it("скачивание убирает запретные знаки из имени и экранирует название", async () => {
    stubTeleprompterServer([testScript(1, "а/б:<в>", "<div>раз</div>")]);
    let saved: Blob | undefined;
    vi.stubGlobal("URL", Object.assign(URL, {
      createObjectURL: (blob: Blob): string => {
        saved = blob;
        return "blob:x";
      },
      revokeObjectURL: vi.fn(),
    }));
    let name = "";
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function click(this: HTMLAnchorElement): void {
      name = this.download;
    });
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Скачать" }));
    expect(name).toBe("а_б__в_.html");
    const reader = new FileReader();
    const text = new Promise<string>((resolve) => {
      reader.onload = () => resolve(String(reader.result));
    });
    reader.readAsText(saved as Blob);
    expect(await text).toContain("<title>а/б:&lt;в&gt;</title></head><body><div>раз</div></body>");
  });
});

describe("показ со страницы", () => {
  it("двойной клик открывает одно окно и сначала сохраняет правку", async () => {
    const desktop = installDesktop();
    const calls = stubTeleprompterServer([FIRST]);
    show();
    type(await editorWith("Добрый вечер"), "Новая речь");
    const start = screen.getByRole("button", { name: "Начать показ" });
    fireEvent.click(start);
    fireEvent.click(start);
    await screen.findByText("Идёт показ");
    expect(desktop.api.open).toHaveBeenCalledTimes(1);
    expect(puts(calls, "/scripts/1")).toHaveLength(1);
  });

  it("если окно не открылось, показ не считается начатым", async () => {
    const desktop = installDesktop();
    vi.mocked(desktop.api.open).mockResolvedValue(false);
    stubTeleprompterServer([FIRST]);
    show();
    await editorWith("Добрый вечер");
    const start = screen.getByRole("button", { name: "Начать показ" }) as HTMLButtonElement;
    fireEvent.click(start);
    await waitFor(() => expect(desktop.api.open).toHaveBeenCalled());
    await waitFor(() => expect(start.disabled).toBe(false));
    expect(screen.queryByText("Идёт показ")).toBeNull();
  });

  it("пульт шлёт команды и показывает время окна", async () => {
    const desktop = installDesktop();
    stubTeleprompterServer([FIRST]);
    show();
    await editorWith("Добрый вечер");
    act(() =>
      desktop.emit({
        type: "frame",
        scriptId: 1,
        offset: 10,
        size: { width: 800, height: 600 },
        status: { playing: true, direction: 1, countdown: 0, elapsed: 65, remaining: 5, percent: 1 },
      }),
    );
    fireEvent.click(await screen.findByRole("button", { name: /^Пуск$|^Пауза$/ }));
    fireEvent.click(screen.getByRole("button", { name: "В начало" }));
    expect(vi.mocked(desktop.api.send).mock.calls.map(([message]) => message)).toEqual([
      { type: "command", command: "toggle" },
      { type: "command", command: "restart" },
    ]);
    act(() =>
      desktop.emit({
        type: "frame",
        scriptId: 1,
        offset: 10,
        size: { width: 800, height: 600 },
        status: { playing: true, direction: 1, countdown: 0, elapsed: 65, remaining: 5, percent: 1 },
      }),
    );
    expect(screen.getByText("1:05 · −0:05")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Пауза" })).toBeTruthy();
  });

  it("правка во время показа сразу уходит в окно", async () => {
    const desktop = installDesktop();
    stubTeleprompterServer([FIRST]);
    show();
    type(await editorWith("Добрый вечер"), "правка");
    expect(desktop.api.send).toHaveBeenCalledWith({ type: "script", script: { ...FIRST, content: "<div>правка</div>" } });
  });

  it("пробный запуск рядом с текстом не открывает суфлёр", async () => {
    stubTeleprompterServer([FIRST]);
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Проба скорости" }));
    expect(screen.queryByRole("toolbar", { name: "Управление суфлёром" })).toBeNull();
  });

  it("английский интерфейс не показывает русских подписей", async () => {
    setInterfaceLanguage("en");
    stubTeleprompterServer([testScript(1, "Speech", "<div>Good evening</div>")]);
    show();
    await waitFor(() => expect(document.querySelector(".tp-editor__text")?.textContent).toBe("Good evening"));
    const labels = [...document.querySelectorAll("*")].flatMap((item) =>
      ["aria-label", "title", "placeholder", "data-placeholder"].map((name) => item.getAttribute(name) ?? ""),
    );
    expect(`${document.body.textContent}${labels.join("")}`).not.toMatch(/[а-яё]/i);
  });
});
