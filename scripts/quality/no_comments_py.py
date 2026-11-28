from __future__ import annotations

import ast
import io
import re
import sys
import tokenize
from pathlib import Path

KEEP = re.compile(r"^#\s*(noqa|type:|pragma|pyright:|mypy:|fmt:|isort:|ruff:|pylint:)", re.IGNORECASE)
ENCODING = re.compile(r"^#.*coding[:=]")
NOQA_TAIL = re.compile(r"^(#\s*noqa(?::\s*[A-Z0-9]+(?:\s*,\s*[A-Z0-9]+)*)?)\s+[-—].*$")


def strip(source: str) -> str:
    lines = source.splitlines(keepends=True)
    removals: dict[int, int] = {}
    rewrites: dict[int, tuple[int, str]] = {}
    tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    for token in tokens:
        if token.type != tokenize.COMMENT:
            continue
        row, col = token.start
        text = token.string
        if row == 1 and text.startswith("#!"):
            continue
        if row <= 2 and ENCODING.match(text):
            continue
        if KEEP.match(text):
            tail = NOQA_TAIL.match(text)
            if tail:
                rewrites[row] = (col, tail.group(1))
            continue
        removals[row] = col
    out: list[str] = []
    for index, line in enumerate(lines, start=1):
        if index in rewrites:
            col, directive = rewrites[index]
            ending = "\n" if line.endswith("\n") else ""
            out.append(line[:col] + directive + ending)
            continue
        if index not in removals:
            out.append(line)
            continue
        col = removals[index]
        before = line[:col]
        ending = "\n" if line.endswith("\n") else ""
        if before.strip() == "":
            continue
        out.append(before.rstrip() + ending)
    result: list[str] = []
    blank_run = 0
    for line in out:
        if line.strip() == "":
            blank_run += 1
            if blank_run > 2:
                continue
        else:
            blank_run = 0
        result.append(line)
    text = "".join(result)
    if text == source:
        return source
    text = text.lstrip("\n")
    return text.rstrip("\n") + "\n" if text.strip() else ""


def main() -> int:
    write = "--write" in sys.argv
    check = "--check" in sys.argv
    changed_files: list[str] = []
    files = [Path(arg) for arg in sys.argv[1:] if not arg.startswith("--")]
    changed = 0
    failed: list[str] = []
    for path in files:
        source = path.read_text(encoding="utf-8")
        try:
            new = strip(source)
            if ast.dump(ast.parse(source)) != ast.dump(ast.parse(new)):
                failed.append(f"{path}: AST differs")
                continue
        except (SyntaxError, tokenize.TokenError) as exc:
            failed.append(f"{path}: {exc}")
            continue
        if new != source:
            changed += 1
            changed_files.append(str(path))
            if write:
                path.write_text(new, encoding="utf-8")
    print(f"changed={changed} failed={len(failed)}")
    for item in failed:
        print("FAIL", item)
    if check:
        for item in changed_files:
            print("COMMENTS", item)
    return 1 if failed or (check and changed_files) else 0


if __name__ == "__main__":
    raise SystemExit(main())
