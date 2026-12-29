import { cleanup, createEvent, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ScriptEditor } from "./ScriptEditor";

const onChange = vi.fn<(content: string) => void>();
const execCommand = vi.fn<(command: string, ui: boolean, value?: string) => boolean>(() => true);

function show(content: string): HTMLElement {
  render(<ScriptEditor scriptId={1} content={content} onChange={onChange} />);
  return screen.getByRole("textbox", { name: "Текст для суфлёра" });
}

function paste(editor: HTMLElement, data: Record<string, string>): boolean {
  const event = createEvent.paste(editor, { clipboardData: { getData: (type: string) => data[type] ?? "" } });
  fireEvent(editor, event);
  return event.defaultPrevented;
}

function select(node: Node, start: number, end: number): void {
  const range = document.createRange();
  range.setStart(node, start);
  range.setEnd(node, end);
  const selection = window.getSelection();
  selection?.removeAllRanges();
  selection?.addRange(range);
}

beforeEach(() => {
  onChange.mockReset();
  execCommand.mockClear();
  Object.defineProperty(document, "execCommand", { value: execCommand, configurable: true });
});

afterEach(() => {
  cleanup();
  window.getSelection()?.removeAllRanges();
  Reflect.deleteProperty(document, "execCommand");
});

describe("редактор текста суфлёра", () => {
  it("очищает текст при показе и не трогает поле, когда вернулась своя же правка", () => {
    const { rerender } = render(
      <ScriptEditor scriptId={1} content={'<div onclick="x()">раз<script>x()</script></div>'} onChange={onChange} />,
    );
    const editor = screen.getByRole("textbox", { name: "Текст для суфлёра" });
    expect(editor.innerHTML).toBe("<div>раз</div>");
    editor.innerHTML = "<div>два</div>";
    const line = editor.firstChild;
    fireEvent.input(editor);
    rerender(<ScriptEditor scriptId={1} content="<div>два</div>" onChange={onChange} />);
    expect(editor.firstChild).toBe(line);
    rerender(<ScriptEditor scriptId={2} content="<div>другой</div>" onChange={onChange} />);
    expect(editor.textContent).toBe("другой");
  });

  it("вставка из документа чистится и теряет цвета", () => {
    const editor = show("");
    expect(paste(editor, { "text/html": '<p style="color:red" onclick="x()"><i>текст</i><script>x()</script></p>' })).toBe(true);
    expect(execCommand).toHaveBeenLastCalledWith("insertHTML", false, "<p><i>текст</i></p>");
    expect(onChange).toHaveBeenCalledTimes(1);
  });

  it("обычный текст вставляется строками, а разметка в нём остаётся текстом", () => {
    const editor = show("");
    paste(editor, { "text/plain": "<b>раз</b>\nдва" });
    expect(execCommand).toHaveBeenLastCalledWith("insertHTML", false, "<div>&lt;b&gt;раз&lt;/b&gt;</div><div>два</div>");
    paste(editor, { "text/plain": "<b>слово</b>" });
    expect(execCommand).toHaveBeenLastCalledWith("insertText", false, "<b>слово</b>");
  });

  it("кнопки оформления вызывают нужные команды", () => {
    show("");
    fireEvent.click(screen.getByRole("button", { name: "Жирный" }));
    fireEvent.click(screen.getByRole("button", { name: "Цвет #ffd54a" }));
    fireEvent.click(screen.getByRole("button", { name: "Фон #7a5c00" }));
    fireEvent.click(screen.getByRole("button", { name: "Убрать оформление" }));
    expect(execCommand.mock.calls.map(([command, , value]) => [command, value])).toEqual([
      ["styleWithCSS", "false"],
      ["bold", undefined],
      ["styleWithCSS", "true"],
      ["foreColor", "#ffd54a"],
      ["styleWithCSS", "true"],
      ["hiliteColor", "#7a5c00"],
      ["styleWithCSS", "false"],
      ["removeFormat", undefined],
    ]);
  });

  it("метка ставится перед выделением и берёт его как имя", () => {
    const editor = show("<div>раз два</div>");
    select(editor.firstChild?.firstChild as Node, 4, 7);
    fireEvent.keyDown(editor, { code: "KeyM", ctrlKey: true });
    const name = screen.getByRole("textbox", { name: "Название метки" }) as HTMLInputElement;
    expect(name.value).toBe("два");
    const key = screen.getByRole("textbox", { name: "Клавиша перехода" }) as HTMLInputElement;
    fireEvent.keyDown(key, { code: "ShiftLeft", shiftKey: true });
    fireEvent.keyDown(key, { code: "Tab" });
    expect(key.value).toBe("");
    fireEvent.keyDown(key, { code: "KeyQ", altKey: true });
    expect(key.value).toBe("Alt + Q");
    fireEvent.click(screen.getByRole("button", { name: "Готово" }));
    expect(onChange.mock.lastCall?.[0]).toMatch(/^<div>раз <span data-marker="два" data-key="Alt\+KeyQ"[^>]*><\/span>два<\/div>$/);
    expect(screen.queryByRole("textbox", { name: "Название метки" })).toBeNull();
  });

  it("без курсора в тексте метка встаёт в начало", () => {
    show("<div>раз</div>");
    fireEvent.click(screen.getByRole("button", { name: "Метка" }));
    fireEvent.change(screen.getByRole("textbox", { name: "Название метки" }), { target: { value: " Старт " } });
    fireEvent.click(screen.getByRole("button", { name: "Готово" }));
    expect(onChange.mock.lastCall?.[0]).toMatch(/^<span data-marker="Старт"[^>]*><\/span><div>раз<\/div>$/);
  });

  it("метку можно переименовать, снять с неё клавишу, удалить и отменить правку", () => {
    const editor = show('<div>раз<span data-marker="Итог" data-key="KeyQ"></span></div>');
    const marker = (): Element => editor.querySelector("[data-marker]") as Element;
    fireEvent.click(marker());
    fireEvent.click(screen.getByRole("button", { name: "Отмена" }));
    expect(onChange).not.toHaveBeenCalled();
    fireEvent.click(marker());
    fireEvent.change(screen.getByRole("textbox", { name: "Название метки" }), { target: { value: "Финал" } });
    fireEvent.keyDown(screen.getByRole("textbox", { name: "Клавиша перехода" }), { code: "Backspace" });
    fireEvent.click(screen.getByRole("button", { name: "Готово" }));
    expect(onChange.mock.lastCall?.[0]).toContain('data-marker="Финал" data-key=""');
    fireEvent.click(marker());
    fireEvent.click(screen.getByRole("button", { name: "Удалить" }));
    expect(onChange).toHaveBeenLastCalledWith("<div>раз</div>");
  });
});
