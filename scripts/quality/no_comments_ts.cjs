const fs = require("fs");
const path = require("path");
const ts = require(path.resolve(process.argv[2], "typescript"));

const KEEP = /^(\/\/\/\s*<reference|\/\/\s*@ts-|\/\*\s*@ts-|\/\/\s*eslint-|\/\*\s*eslint-|\/\*\s*@vite-ignore|\/\*!|\/\/\s*prettier-ignore|\/\*\s*istanbul|\/\*\s*c8|\/\*\s*v8)/;

function scriptKind(file) {
  if (file.endsWith(".tsx")) return ts.ScriptKind.TSX;
  if (file.endsWith(".jsx")) return ts.ScriptKind.JSX;
  if (file.endsWith(".js") || file.endsWith(".mjs") || file.endsWith(".cjs")) return ts.ScriptKind.JS;
  return ts.ScriptKind.TS;
}

function collect(source, file) {
  const sf = ts.createSourceFile(file, source, ts.ScriptTarget.Latest, true, scriptKind(file));
  const ranges = new Map();
  const jsxTextSpans = [];
  const add = (r) => {
    if (r) for (const c of r) ranges.set(c.pos, c);
  };
  const visit = (node) => {
    if (node.kind === ts.SyntaxKind.JsxText) {
      jsxTextSpans.push([node.pos, node.end]);
      return;
    }
    if (node.kind === ts.SyntaxKind.JsxExpression && !node.expression) {
      ranges.set(node.getStart(sf), { pos: node.getStart(sf), end: node.end, kind: "jsx" });
      return;
    }
    const parentIsJsxContainer =
      node.parent &&
      (node.parent.kind === ts.SyntaxKind.JsxElement || node.parent.kind === ts.SyntaxKind.JsxFragment) &&
      node.kind !== ts.SyntaxKind.JsxOpeningElement &&
      node.kind !== ts.SyntaxKind.JsxOpeningFragment;
    if (!parentIsJsxContainer) {
      add(ts.getLeadingCommentRanges(source, node.pos));
    }
    add(ts.getTrailingCommentRanges(source, node.end));
    for (const child of node.getChildren(sf)) visit(child);
  };
  for (const child of sf.getChildren(sf)) visit(child);
  add(ts.getLeadingCommentRanges(source, sf.endOfFileToken.pos));
  const inJsxText = (pos) => jsxTextSpans.some(([a, b]) => pos >= a && pos < b);
  return [...ranges.values()]
    .filter((r) => r.kind === "jsx" || !inJsxText(r.pos))
    .filter((r) => r.kind === "jsx" || !KEEP.test(source.slice(r.pos, r.end)))
    .sort((a, b) => a.pos - b.pos);
}

function strip(source, file) {
  const ranges = collect(source, file);
  if (ranges.length === 0) return source;
  let out = "";
  let cursor = 0;
  for (const r of ranges) {
    if (r.pos < cursor) continue;
    let start = r.pos;
    let end = r.end;
    const lineStart = source.lastIndexOf("\n", start - 1) + 1;
    let lineEnd = source.indexOf("\n", end);
    if (lineEnd === -1) lineEnd = source.length;
    const before = source.slice(lineStart, start);
    const after = source.slice(end, lineEnd);
    if (before.trim() === "" && after.trim() === "" && lineStart >= cursor) {
      start = lineStart;
      end = lineEnd < source.length ? lineEnd + 1 : lineEnd;
    } else if (after.trim() === "") {
      while (start > cursor && (source[start - 1] === " " || source[start - 1] === "\t")) start -= 1;
    } else if (before.trim() === "" && lineStart >= cursor) {
      while (end < lineEnd && (source[end] === " " || source[end] === "\t")) end += 1;
    } else if (source[end] === " " && (start === 0 || source[start - 1] === " ")) {
      end += 1;
    }
    out += source.slice(cursor, start);
    cursor = end;
  }
  out += source.slice(cursor);
  out = out.replace(/\n{4,}/g, "\n\n\n").replace(/^\n+/, "");
  return out;
}

function emit(source, file) {
  const result = ts.transpileModule(source, {
    fileName: file,
    reportDiagnostics: false,
    compilerOptions: {
      removeComments: true,
      jsx: ts.JsxEmit.Preserve,
      target: ts.ScriptTarget.ESNext,
      module: ts.ModuleKind.ESNext,
      verbatimModuleSyntax: false,
      isolatedModules: true,
    },
  });
  return result.outputText.replace(/\s+/g, " ").replace(/\{ ?\}/g, "").replace(/\s+/g, " ").trim();
}

const write = process.argv.includes("--write");
const check = process.argv.includes("--check");
const changedFiles = [];
const files = process.argv.slice(3).filter((a) => !a.startsWith("--"));
let changed = 0;
const failed = [];
for (const file of files) {
  const source = fs.readFileSync(file, "utf8");
  let next;
  try {
    next = strip(source, file);
  } catch (error) {
    failed.push(`${file}: ${error.message}`);
    continue;
  }
  if (next === source) continue;
  if (emit(source, file) !== emit(next, file)) {
    failed.push(`${file}: emitted JS differs`);
    continue;
  }
  changed += 1;
  changedFiles.push(file);
  if (write) fs.writeFileSync(file, next);
}
console.log(`changed=${changed} failed=${failed.length}`);
for (const f of failed) console.log("FAIL", f);
if (check) for (const f of changedFiles) console.log("COMMENTS", f);
process.exit(failed.length || (check && changedFiles.length) ? 1 : 0);
