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

describe("границы очистки текста", () => {
  it("пустой, битый и очень длинный текст", () => {
    expect([sanitizeHtml(""), countWords(""), plainTextToHtml(""), markdownToHtml("")]).toEqual([
      "",
      0,
      "<div><br></div>",
      "<div><br></div>",
    ]);
    expect(sanitizeHtml("<div><b>раз")).toBe("<div><b>раз</b></div>");
    expect(countWords(plainTextToHtml("слово \n".repeat(20000)))).toBe(20000);
  });

  it("закодированная разметка остаётся текстом при повторной очистке", () => {
    const text = "&lt;img src=x onerror=alert(1)&gt;";
    expect(sanitizeHtml(sanitizeHtml(text))).toBe(text);
  });

  it.each([
    '<style><img src=x onerror="x()"></style>',
    '<svg><style><img src=x onerror="x()"></style></svg>',
    '<math><mtext><img src=x onerror="x()"></mtext></math>',
    '<noscript><p title="</noscript><img src=x onerror=x()>"></noscript>',
    '<iframe srcdoc="<script>x()</script>"></iframe>',
    '<template><script>x()</script></template>',
    '<form action="javascript:x()"><button formaction="javascript:x()"></button></form>',
  ])("не пропускает активное содержимое: %s", (dirty) => {
    expect(sanitizeHtml(dirty)).not.toMatch(/<(?!\/?(p|div)\b)|\son\w+=|javascript:/i);
  });

  it("название метки не может выйти за атрибут и ограничено по длине", () => {
    const cleaned = sanitizeHtml(`<span data-marker='"><img src=x onerror=x()>' data-key='"'></span>`);
    const holder = document.createElement("div");
    holder.innerHTML = cleaned;
    expect(holder.querySelector("img")).toBeNull();
    expect(holder.querySelector<HTMLElement>("[data-marker]")?.dataset.marker).toBe('"><img src=x onerror=x()>');
    holder.innerHTML = sanitizeHtml(`<span data-marker="${"я".repeat(500)}"></span>`);
    expect(holder.querySelector<HTMLElement>("[data-marker]")?.dataset.marker).toHaveLength(80);
  });

  it("приводит чужие теги к своим", () => {
    expect(sanitizeHtml("<h5>т</h5><blockquote>ц</blockquote><strike>з</strike><em>к</em>")).toBe(
      "<h3>т</h3><div>ц</div><s>з</s><i>к</i>",
    );
    expect(sanitizeHtml('<span style="text-decoration: underline line-through; font-style: italic">а</span>')).toBe(
      "<i><u><s>а</s></u></i>",
    );
  });

  it("Markdown не трогает умножение, экранирует теги и понимает цитаты", () => {
    expect(markdownToHtml("2 * 3 * 4")).toBe("<div>2 * 3 * 4</div>");
    expect(markdownToHtml("<b>x</b>\r\n> цитата\n###### мелко\n~~нет~~ `код`")).toBe(
      "<div>&lt;b&gt;x&lt;/b&gt;</div><div>цитата</div><h3>мелко</h3><div><s>нет</s> код</div>",
    );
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
