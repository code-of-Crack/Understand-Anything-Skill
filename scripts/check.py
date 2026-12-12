#!/usr/bin/env python3
"""仓库自检：模板一致性 + 流水线 + 查看器逻辑。零依赖，可由 `make check` 或 CI 调用。

用法：
    python scripts/check.py            # 全部检查
    python scripts/check.py --quick    # 跳过 Node 查看器测试
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "understand-anything"
PY = sys.executable


def run(name: str, cmd: list[str]) -> bool:
    print(f"\n== {name}\n   $ {' '.join(cmd)}")
    try:
        proc = subprocess.run(cmd, cwd=ROOT)
    except OSError as exc:  # tool missing is a skip, not a failure
        print(f"   skipped: {exc}")
        return True
    ok = proc.returncode == 0
    print(f"   {'ok' if ok else 'FAILED'} (exit {proc.returncode})")
    return ok


def main() -> int:
    quick = "--quick" in sys.argv[1:]
    if not SKILL.is_dir():
        print(f"skill directory not found: {SKILL}", file=sys.stderr)
        return 2

    results = [
        run("viewer template in sync", [PY, str(SKILL / "scripts" / "build_viewer.py"), "--check"]),
        run("pipeline tests", [PY, str(SKILL / "tests" / "test_pipeline.py")]),
    ]

    node = shutil.which("node")
    if quick:
        print("\n== viewer logic tests\n   skipped (--quick)")
    elif node:
        results.append(run("viewer logic tests", [node, str(SKILL / "tests" / "test_viewer.mjs")]))
    else:
        print("\n== viewer logic tests\n   skipped: node not found (install Node 18+ to run)")

    ok = all(results)
    print("\n" + ("all checks passed" if ok else "some checks FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
