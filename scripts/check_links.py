#!/usr/bin/env python3
"""检查所有 Markdown 里的相对链接与图片路径是否存在（忽略代码块、外链与锚点）。

用法：python scripts/check_links.py
CI 里作为独立 job 跑；本地改文档后也可以直接跑。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".idea", ".vscode"}
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
FENCE_RE = re.compile(r"^\s*(```|~~~)")


def markdown_files() -> list[Path]:
    return [
        p for p in ROOT.rglob("*.md")
        if not any(part in SKIP_DIRS for part in p.relative_to(ROOT).parts)
    ]


def strip_code(text: str) -> str:
    """把围栏代码块替换成空行，避免把示例命令里的括号当成链接。"""
    out, inside = [], False
    for line in text.splitlines():
        if FENCE_RE.match(line):
            inside = not inside
            out.append("")
            continue
        out.append("" if inside else line)
    return "\n".join(out)


def check_file(path: Path) -> list[str]:
    problems: list[str] = []
    text = strip_code(path.read_text(encoding="utf-8", errors="replace"))
    rel_dir = path.parent.relative_to(ROOT)
    for match in LINK_RE.finditer(text):
        target = match.group(1)
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        target = target.split("#", 1)[0].split("?", 1)[0]
        if not target:
            continue
        target = target.replace("%20", " ")
        resolved = (path.parent / target).resolve()
        try:
            resolved.relative_to(ROOT)
        except ValueError:
            problems.append(f"{rel_dir}/{path.name}: link escapes repo: {target}")
            continue
        if not resolved.exists():
            problems.append(f"{rel_dir}/{path.name}: missing target: {target}")
    return problems


def main() -> int:
    files = markdown_files()
    problems: list[str] = []
    for path in files:
        problems.extend(check_file(path))
    if problems:
        print(f"{len(problems)} broken link(s) in {len(files)} Markdown files:")
        for p in problems:
            print("  " + p)
        return 1
    print(f"ok: {len(files)} Markdown files, all relative links resolve")
    return 0


if __name__ == "__main__":
    sys.exit(main())
