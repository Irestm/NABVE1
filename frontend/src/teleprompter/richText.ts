export interface MarkerData {
  name: string;
  key: string;
}

export interface TextOptions {
  keepColors: boolean;
}

const TAGS: Record<string, string> = {
  B: "b",
  STRONG: "b",
  I: "i",
  EM: "i",
  U: "u",
  S: "s",
  STRIKE: "s",
  DEL: "s",
  SUB: "sub",
  SUP: "sup",
  P: "p",
  DIV: "div",
  BR: "br",
  H1: "h1",
  H2: "h2",
  H3: "h3",
  H4: "h3",
  H5: "h3",
  H6: "h3",
  UL: "ul",
  OL: "ol",
  LI: "li",
};
const BLOCK_TAGS = /^(P|DIV|H[1-6]|LI|TR|SECTION|ARTICLE|BLOCKQUOTE|PRE)$/;
const DROPPED = /^(SCRIPT|STYLE|TITLE|HEAD|META|LINK|TEMPLATE|IFRAME|OBJECT|NOSCRIPT|SVG|MATH)$/i;
const SAFE_COLOR = /^(#[0-9a-f]{3,8}|rgba?\([\d\s.,%/]+\)|[a-z]{3,20})$/i;
const ALIGNMENTS = new Set(["left", "center", "right", "justify"]);
const MAX_MARKER_NAME = 80;

function copyStyle(source: HTMLElement, target: HTMLElement, options: TextOptions): void {
  const style = source.style;
  if (ALIGNMENTS.has(style.textAlign)) {
    target.style.textAlign = style.textAlign;
  }
  if (options.keepColors) {
    for (const property of ["color", "backgroundColor"] as const) {
      if (SAFE_COLOR.test(style[property])) {
        target.style[property] = style[property];
      }
    }
  }
}

const WEIGHT_TAGS = new Set(["b", "i"]);
const UNSTYLED_BLOCKS = new Set(["h1", "h2", "h3", "ul", "ol", "br"]);

function isUndone(tag: string, { fontWeight, fontStyle }: CSSStyleDeclaration): boolean {
  return tag === "b"
    ? fontWeight === "normal" || (fontWeight !== "" && Number(fontWeight) < 600)
    : fontStyle === "normal";
}

function styledTags(source: HTMLElement): string[] {
  const style = source.style;
  const weight = Number(style.fontWeight);
  const decoration = `${style.textDecoration} ${style.textDecorationLine}`;
  return [
    style.fontWeight === "bold" || weight >= 600 ? "b" : "",
    style.fontStyle === "italic" ? "i" : "",
    decoration.includes("underline") ? "u" : "",
    decoration.includes("line-through") ? "s" : "",
  ].filter(Boolean);
}

export function createMarker({ name, key }: MarkerData): HTMLElement {
  const marker = document.createElement("span");
  marker.dataset.marker = [...name.trim()].slice(0, MAX_MARKER_NAME).join("");
  marker.dataset.key = key;
  marker.contentEditable = "false";
  return marker;
}

function cleanElement(source: HTMLElement, options: TextOptions): Node {
  if (source.dataset.marker !== undefined) {
    return createMarker({ name: source.dataset.marker, key: source.dataset.key ?? "" });
  }
  const known = TAGS[source.tagName] ?? (BLOCK_TAGS.test(source.tagName) ? "div" : "span");
  const tag = WEIGHT_TAGS.has(known) && isUndone(known, source.style) ? "span" : known;
  const target = document.createElement(tag);
  copyStyle(source, target, options);
  let inner: HTMLElement = target;
  if (!UNSTYLED_BLOCKS.has(tag)) {
    for (const name of styledTags(source).filter((style) => style !== tag)) {
      inner = inner.appendChild(document.createElement(name));
    }
  }
  appendClean(source, inner, options);
  if (tag === "span" && !target.getAttribute("style")) {
    const fragment = document.createDocumentFragment();
    fragment.append(...target.childNodes);
    return fragment;
  }
  return target;
}

function appendClean(source: Node, target: Node, options: TextOptions): void {
  source.childNodes.forEach((child) => {
    if (child instanceof Text) {
      target.appendChild(document.createTextNode(child.data));
    } else if (child instanceof HTMLElement && !DROPPED.test(child.tagName)) {
      target.appendChild(cleanElement(child, options));
    }
  });
}

function parse(html: string): HTMLElement {
  const body = new DOMParser().parseFromString(html, "text/html").body;
  for (const element of body.querySelectorAll("[name], [id]")) {
    Element.prototype.removeAttribute.call(element, "name");
    Element.prototype.removeAttribute.call(element, "id");
  }
  return body;
}

export function sanitizeHtml(html: string, options: TextOptions = { keepColors: true }): string {
  const container = document.createElement("div");
  appendClean(parse(html), container, options);
  return container.innerHTML;
}

export function escapeHtml(text: string): string {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

export function plainTextToHtml(text: string): string {
  return text
    .replace(/\r\n?/g, "\n")
    .split("\n")
    .map((line) => `<div>${escapeHtml(line) || "<br>"}</div>`)
    .join("");
}

function inlineMarkdown(line: string): string {
  return escapeHtml(line)
    .replace(/!?\[([^\]]{0,500})\]\([^)]{0,2000}\)/g, "$1")
    .replace(/\*\*(.+?)\*\*|__(.+?)__/g, (_match, stars?: string, lines?: string) => `<b>${stars ?? lines}</b>`)
    .replace(/(^|[^*])\*([^*\s][^*]*)\*/g, "$1<i>$2</i>")
    .replace(/~~(.+?)~~/g, "<s>$1</s>")
    .replace(/`([^`]+)`/g, "$1");
}

export function markdownToHtml(text: string): string {
  return text
    .replace(/\r\n?/g, "\n")
    .split("\n")
    .map((line) => {
      const heading = /^(#{1,6})\s+(.*)$/.exec(line);
      if (heading) {
        const level = Math.min(heading[1]?.length ?? 1, 3);
        return `<h${level}>${inlineMarkdown(heading[2] ?? "")}</h${level}>`;
      }
      const content = line.replace(/^\s*[-*+]\s+/, "• ").replace(/^\s*>\s?/, "");
      return `<div>${inlineMarkdown(content) || "<br>"}</div>`;
    })
    .join("");
}

export function countWords(html: string): number {
  const spaced = html.replace(/<(\/(p|div|li|h[1-3])|br)[^>]*>/gi, " $&");
  return (parse(spaced).textContent ?? "").match(/[\p{L}\p{N}]+(?:['’-][\p{L}\p{N}]+)*/gu)?.length ?? 0;
}
