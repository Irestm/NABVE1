import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { PrompterSettings } from "../api/teleprompter";
import { Prompter } from "./Prompter";
import { PrompterWindow } from "./PrompterWindow";
import { ScriptEditor } from "./ScriptEditor";
import { SettingsPane } from "./SettingsPane";
import { TeleprompterPage } from "./TeleprompterPage";
import { IDLE_MOTION, advance, togglePlay } from "./engine";
import { sanitizeHtml } from "./richText";
import { TEST_SETTINGS, fakeFrames, installDesktop, json, stubTeleprompterServer, stubTextLayout, testScript } from "./testSupport";
import type { ServerCall } from "./testSupport";

const FIRST = testScript(1, "Речь", "<div>Добрый вечер</div>");
const SECOND = testScript(2, "Тост", "<div>За дружбу</div>");
const HTML = "<div>текст</div>";

beforeEach(() => {
  vi.spyOn(console, "error").mockImplementation(() => undefined);
});

afterEach(() => {
  cleanup();
  delete window.assistantAPI;
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function saves(calls: ServerCall[], id: number): ServerCall[] {
  return calls.filter((call) => call.method === "PUT" && call.path === `/scripts/${id}`);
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

function renderPrompter(patch: Partial<PrompterSettings> = {}, html = HTML): HTMLElement {
  return render(
    <Prompter
      html={html}
      settings={{ ...TEST_SETTINGS, ...patch }}
      onSettings={vi.fn()}
      onClose={vi.fn()}
      onToggleFullscreen={vi.fn()}
    />,
  ).container;
}

function press(code: string): void {
  fireEvent.keyDown(window, { code });
}

async function pass(milliseconds: number): Promise<void> {
  for (let left = milliseconds; left > 0; left -= 100) {
    await act(async () => {
      await vi.advanceTimersByTimeAsync(100);
    });
  }
}

describe("баги показа", () => {
  it("кнопки прячутся во время показа", async () => {
    fakeFrames();
    stubTextLayout(100000);
    const container = renderPrompter();
    press("Space");
    await pass(10000);
    expect(screen.getByRole("button", { name: "Пауза" })).toBeTruthy();
    expect(container.querySelector(".tp-prompter--quiet")).not.toBeNull();
  });

  it("потеря фокуса окном не отменяет отсчёт", async () => {
    fakeFrames();
    stubTextLayout(100000);
    renderPrompter({ countdown_enabled: true });
    press("Space");
    await pass(1000);
    fireEvent.blur(window);
    await pass(4000);
    expect(screen.getByRole("button", { name: "Пауза" })).toBeTruthy();
  });

  it("сбой сохранения настроек не убирает текст с экрана", async () => {
    installDesktop();
    stubTeleprompterServer([FIRST], (call) =>
      call.path === "/settings" && call.method === "PUT" ? json({ detail: "сбой" }, 500) : undefined,
    );
    render(<PrompterWindow scriptId={1} copy={false} mirror={false} />);
    fireEvent.click(await screen.findByRole("button", { name: "Быстрее" }));
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 700));
    });
    expect(screen.queryByText("Добрый вечер")).not.toBeNull();
  });

  it("дописанный в конец текст не сдвигает место чтения", async () => {
    stubTextLayout(1000);
    const onFrame = vi.fn();
    const props = { settings: TEST_SETTINGS, onSettings: vi.fn(), onClose: vi.fn(), onToggleFullscreen: vi.fn(), onFrame };
    const { container, rerender } = render(<Prompter {...props} html={HTML} />);
    fireEvent.wheel(container.firstElementChild as Element, { deltaY: 300 });
    expect(onFrame.mock.lastCall?.[0]).toBe(300);
    stubTextLayout(2000);
    rerender(<Prompter {...props} html={`${HTML}<div>дополнение</div>`} />);
    expect(onFrame.mock.lastCall?.[0]).toBe(300);
  });

  it("обратный ход из начала не запускает пустой отсчёт", () => {
    const track = { max: 100, pace: 20, font: 50 };
    let motion = togglePlay({ ...IDLE_MOTION, direction: -1 }, track.max, 1);
    for (let step = 0; step < 40; step += 1) {
      motion = advance(motion, 0.05, track, TEST_SETTINGS);
    }
    expect(motion.playing).toBe(true);
  });
});

describe("баги редактора", () => {
  it("вставка из Google Docs не делает весь текст жирным", () => {
    const pasted = '<b style="font-weight:normal;" id="docs-internal-guid-1"><p><span style="font-weight:400">обычный</span></p></b>';
    expect(sanitizeHtml(pasted, { keepColors: false })).not.toContain("<b>");
  });

  it("жирный абзац из стиля остаётся жирным", () => {
    expect(sanitizeHtml('<p style="font-weight:bold">важно</p>')).toContain("<b>");
  });

  it("форма метки закрывается при смене текста", () => {
    const onChange = vi.fn();
    const { rerender } = render(<ScriptEditor scriptId={1} content="<div>первый</div>" onChange={onChange} />);
    fireEvent.click(screen.getByRole("button", { name: "Метка" }));
    rerender(<ScriptEditor scriptId={2} content="<div>второй</div>" onChange={onChange} />);
    expect(screen.queryByRole("textbox", { name: "Название метки" })).toBeNull();
  });
});

describe("баги настроек", () => {
  it("у ползунка есть имя для программы чтения экрана", () => {
    render(
      <SettingsPane
        settings={TEST_SETTINGS}
        onChange={vi.fn()}
        displays={[]}
        screens={{ displayId: null, copies: [] }}
        onScreens={vi.fn()}
        desktop={false}
      />,
    );
    expect(screen.queryByRole("slider", { name: /Размер шрифта/ })).not.toBeNull();
  });
});

describe("баги сохранения", () => {
  it("правка текста с пустым названием не пропадает при смене текста", async () => {
    const calls = stubTeleprompterServer([FIRST, SECOND]);
    render(<TeleprompterPage />);
    const editor = await editorWith("Добрый вечер");
    fireEvent.change(screen.getByRole("textbox", { name: "Название" }), { target: { value: "" } });
    type(editor, "Новая речь");
    fireEvent.change(screen.getByRole("combobox", { name: "Выбрать текст" }), { target: { value: "2" } });
    type(await editorWith("За дружбу"), "За мир");
    await waitFor(() => expect(saves(calls, 2)).toHaveLength(1), { timeout: 2000 });
    expect(saves(calls, 1).map((call) => call.body?.content)).toContain("<div>Новая речь</div>");
  });

  it("правка текста с пустым названием не пропадает при уходе со страницы", async () => {
    const calls = stubTeleprompterServer([FIRST]);
    const { unmount } = render(<TeleprompterPage />);
    const editor = await editorWith("Добрый вечер");
    fireEvent.change(screen.getByRole("textbox", { name: "Название" }), { target: { value: " " } });
    type(editor, "Новая речь");
    unmount();
    await Promise.resolve();
    expect(saves(calls, 1)).toHaveLength(1);
  });

  it("правка, сделанная пока открывается другой текст, не теряется", async () => {
    let release: (response: Response) => void = () => undefined;
    const calls = stubTeleprompterServer([FIRST, SECOND], (call) =>
      call.path === "/scripts/2" && call.method === "GET"
        ? new Promise<Response>((resolve) => {
            release = resolve;
          })
        : undefined,
    );
    render(<TeleprompterPage />);
    const editor = await editorWith("Добрый вечер");
    fireEvent.change(screen.getByRole("combobox", { name: "Выбрать текст" }), { target: { value: "2" } });
    await waitFor(() => expect(calls.some((call) => call.path === "/scripts/2")).toBe(true));
    type(editor, "Дописал напоследок");
    release(json(SECOND));
    type(await editorWith("За дружбу"), "За мир");
    await waitFor(() => expect(saves(calls, 2)).toHaveLength(1), { timeout: 2000 });
    expect(saves(calls, 1)).toHaveLength(1);
  });

  it("неудачное удаление не помечает правку сохранённой", async () => {
    stubTeleprompterServer([FIRST], (call) => (call.method === "DELETE" ? json({ detail: "сбой" }, 500) : undefined));
    render(<TeleprompterPage />);
    type(await editorWith("Добрый вечер"), "Новая речь");
    fireEvent.click(screen.getByRole("button", { name: "Удалить текст" }));
    fireEvent.click(screen.getByRole("button", { name: "Удалить" }));
    expect(await screen.findByText("сбой")).toBeTruthy();
    expect(screen.queryByText(/Сохранено/)).toBeNull();
  });

  it("ошибка проверки данных 422 показывается понятным текстом", async () => {
    const detail = [{ type: "string_too_long", loc: ["body", "content"], msg: "String should have at most 2000000 characters" }];
    stubTeleprompterServer([FIRST], (call) => (call.method === "PUT" ? json({ detail }, 422) : undefined));
    render(<TeleprompterPage />);
    type(await editorWith("Добрый вечер"), "Длинный текст");
    expect((await screen.findByRole("alert", undefined, { timeout: 2000 })).textContent).not.toContain("[object Object]");
  });

  it("вернувшись во время показа, видим текст, который показывается", async () => {
    const desktop = installDesktop();
    stubTeleprompterServer([FIRST, SECOND]);
    const { unmount } = render(<TeleprompterPage />);
    await editorWith("Добрый вечер");
    fireEvent.change(screen.getByRole("combobox", { name: "Выбрать текст" }), { target: { value: "2" } });
    await editorWith("За дружбу");
    fireEvent.click(screen.getByRole("button", { name: "Начать показ" }));
    await screen.findByText("Идёт показ");
    unmount();
    render(<TeleprompterPage />);
    await screen.findByRole("textbox", { name: "Текст для суфлёра" });
    act(() =>
      desktop.emit({
        type: "frame",
        scriptId: 2,
        offset: 0,
        size: { width: 800, height: 600 },
        status: { playing: true, direction: 1, countdown: 0, elapsed: 1, remaining: 5, percent: 1 },
      }),
    );
    await screen.findByText("Идёт показ");
    expect(document.querySelector(".tp-stage__track")?.textContent).toBe("За дружбу");
  });
});
