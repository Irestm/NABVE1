import { describe, expect, it } from "vitest";
import { countWords, markdownToHtml, plainTextToHtml, sanitizeHtml } from "./richText";

const ALLOWED_TAGS = new Set("B I U S SUB SUP P DIV BR H1 H2 H3 UL OL LI SPAN".split(" "));
const ALLOWED_ATTRIBUTES = new Set(["style", "data-marker", "data-key", "contenteditable"]);

const HOSTILE: string[] = [
  '<img src=x onerror="x()"><script>x()</script><iframe srcdoc="<script>x()</script>"></iframe>',
  '<a href="javascript:x()">a</a><form action="//evil.test"><input name="q"><button formaction="//evil.test">b</button></form>',
  '<math><mtext><table><mglyph><style><!--</style><img title="--&gt;&lt;img src=1 onerror=x()&gt;">',
  '<svg><style><img src=x onerror="x()"></style><a xlink:href="javascript:x()">s</a></svg>',
  '<noscript><p title="</noscript><img src=x onerror=x()>"></noscript>',
  '<xmp><img src=x onerror="x()"></xmp><textarea><img src=x onerror="x()"></textarea>',
  '<video src="//evil.test" onloadstart="x()"></video><base href="//evil.test"><meta http-equiv="refresh" content="0;//evil.test">',
  '<p id="root" class="x" style="background-image:url(//evil.test);position:fixed;color:expression(x)">p</p>',
  `<span data-marker='"><img src=x onerror=x()>' data-key='" onload="x()'></span>`,
];

function unexpectedParts(html: string): string[] {
  const body = new DOMParser().parseFromString(html, "text/html").body;
  return [...body.querySelectorAll("*")].flatMap((element) => [
    ...(ALLOWED_TAGS.has(element.tagName) ? [] : [element.tagName]),
    ...element.getAttributeNames().filter((name) => !ALLOWED_ATTRIBUTES.has(name)),
    ...(/url\(|expression|position/i.test(element.getAttribute("style") ?? "") ? ["style"] : []),
  ]);
}

describe("безопасность текста суфлёра", () => {
  it.each(HOSTILE)("оставляет только разрешённую разметку: %s", (html) => {
    const clean = sanitizeHtml(html);
    expect(unexpectedParts(clean)).toEqual([]);
    expect(sanitizeHtml(clean)).toBe(clean);
  });

  it.each(HOSTILE)("текстовые файлы не превращаются в разметку: %s", (text) => {
    expect(unexpectedParts(plainTextToHtml(text))).toEqual([]);
    expect(unexpectedParts(markdownToHtml(`# ${text}\n**${text}** [${text}](javascript:x())`))).toEqual([]);
  });

  it("подсчёт слов не выполняет разметку", () => {
    expect(countWords('<img src=x onerror="window.hacked=1">раз два')).toBe(2);
    expect("hacked" in window).toBe(false);
  });
});
