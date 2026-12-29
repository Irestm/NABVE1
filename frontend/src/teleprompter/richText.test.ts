import { describe, expect, it } from "vitest";
import { actionFor, comboLabel, comboOf, velocityFor } from "./keys";
import { countWords, markdownToHtml, plainTextToHtml, sanitizeHtml } from "./richText";
import type { PrompterKeys } from "../api/teleprompter";

describe("текст суфлёра", () => {
  it("выбрасывает скрипты, обработчики и опасные стили", () => {
    const dirty =
      '<p onclick="x()">a<script>x()</script><img src=x onerror=x()><a href="javascript:x()">b</a>' +
      '<svg onload="x()"></svg><span style="color:red;position:fixed;background-image:url(//x)">c</span></p>';
    expect(sanitizeHtml(dirty)).toBe('<p>ab<span style="color: red;">c</span></p>');
  });

  it("сохраняет оформление из стилей, цвета убирает по просьбе", () => {
    const html = '<p align="x" style="text-align:center"><span style="font-weight:700;color:#ff0000">a</span></p>';
    expect(sanitizeHtml(html, { keepColors: false })).toBe('<p style="text-align: center;"><b>a</b></p>');
    expect(sanitizeHtml(html)).toContain("color");
  });

  it("не теряет метки и повторная очистка ничего не меняет", () => {
    const once = sanitizeHtml('<div>a<span data-marker="Итог" data-key="KeyQ" class="z">мусор</span>b</div>');
    expect(once).toContain('data-marker="Итог"');
    expect(once).toContain('data-key="KeyQ"');
    expect(once).not.toContain("мусор");
    expect(sanitizeHtml(once)).toBe(once);
  });

  it("переводит обычный текст и Markdown", () => {
    expect(plainTextToHtml("a <b>\r\n\r\nc")).toBe("<div>a &lt;b&gt;</div><div><br></div><div>c</div>");
    expect(markdownToHtml("# Тема\n**важно** и *тихо*\n- пункт [сайт](http://x)")).toBe(
      "<h1>Тема</h1><div><b>важно</b> и <i>тихо</i></div><div>• пункт сайт</div>",
    );
  });

  it("считает слова через границы абзацев", () => {
    expect(countWords("<p>раз два</p><p>три<br>четыре</p><div>п'ять — кое-что</div>")).toBe(6);
  });
});

describe("клавиши суфлёра", () => {
  const press = (code: string, mods: Partial<KeyboardEvent> = {}): string | null =>
    comboOf({ code, ctrlKey: false, altKey: false, shiftKey: false, metaKey: false, ...mods });

  it("собирает сочетания и находит действие", () => {
    const keys = { toggle: "Space", next_marker: "Ctrl+PageDown" } as PrompterKeys;
    expect(actionFor(press("Space") ?? "", keys)).toBe("toggle");
    expect(actionFor(press("PageDown", { ctrlKey: true }) ?? "", keys)).toBe("next_marker");
    expect(actionFor(press("PageDown") ?? "", keys)).toBeNull();
    expect(press("ShiftLeft", { shiftKey: true })).toBeNull();
    expect(comboLabel("Ctrl+KeyM")).toBe("Ctrl + M");
  });

  it("цифры задают скорость, ноль — десятую ступень", () => {
    expect([velocityFor("Digit4"), velocityFor("Digit0"), velocityFor("Ctrl+Digit4")]).toEqual([4, 10, null]);
  });
});
