#!/usr/bin/env python3
"""把 assets/viewer.src/*.part 拼成 assets/viewer.html（唯一可分发模板）。

为什么分段：单个查看器模板 ~160KB，一次写整文件既容易超长截断，也无法审查。
分段文件按文件名排序拼接，顺序即 00-head → 11-boot 的渲染管线顺序。

用法：
    python scripts/build_viewer.py            # 重建 assets/viewer.html
    python scripts/build_viewer.py --check    # 只校验「磁盘模板 == 拼接结果」
"""
from __future__ import annotations

import sys
from pathlib import Path

# Windows 控制台不一定是 UTF-8（CI 上是 cp1252），中文提示会 UnicodeEncodeError。
# 统一按 UTF-8 输出；不支持 reconfigure 的环境保持原样。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):
    pass

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "viewer.src"
OUT = ROOT / "assets" / "viewer.html"


def build() -> str:
    parts = sorted(SRC.glob("*.part"))
    if not parts:
        sys.exit(f"[ua] 找不到分段模板：{SRC}")
    chunks = []
    for part in parts:
        # utf-8-sig：兼容被 Windows 工具写成 BOM 的文件（BOM 混进 HTML 会让 <style> 失效）
        chunks.append(part.read_text(encoding="utf-8-sig"))
    return "".join(chunks)


def main(argv: list[str]) -> int:
    html = build()
    if "--check" in argv:
        current = OUT.read_text(encoding="utf-8-sig") if OUT.is_file() else ""
        if current == html:
            print(f"[ua] 模板一致：{OUT}（{len(html)} 字符）")
            return 0
        print(f"[ua] 模板已过期：{OUT} 需要重新生成", file=sys.stderr)
        return 1
    OUT.write_text(html, encoding="utf-8")
    print(f"[ua] 已生成 {OUT}（{len(html)} 字符，{len(list(SRC.glob('*.part')))} 段）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
