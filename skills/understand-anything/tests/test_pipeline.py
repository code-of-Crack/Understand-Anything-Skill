#!/usr/bin/env python3
"""Understand Anything 流水线自测（仅标准库）。

运行：python tests/test_pipeline.py
"""

from __future__ import annotations

import ast
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = TESTS_DIR.parent
SCRIPT = SKILL_DIR / "scripts" / "ua.py"
FIXTURE = TESTS_DIR / "fixtures" / "demo"

sys.path.insert(0, str(SKILL_DIR / "scripts"))


def stdlib_module_names() -> set[str]:
    """返回标准库顶层模块名，Python 3.9 没有 sys.stdlib_module_names，需要回退。

    回退方式：扫 sysconfig 的标准库目录（pkgutil 只列顶层的 .py / 包），
    site-packages 没有 __init__.py，不会被列进来，因此第三方依赖仍会被抓到。
    """
    names = set(getattr(sys, "stdlib_module_names", ()))
    if names:
        return names | set(sys.builtin_module_names)
    import pkgutil
    import sysconfig

    names = set(sys.builtin_module_names)
    names.update(mod.name for mod in pkgutil.iter_modules([sysconfig.get_paths()["stdlib"]]))
    return names


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


class PipelineTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="ua-test-"))
        self.project = self.tmp / "demo"
        shutil.copytree(FIXTURE, self.project, ignore=shutil.ignore_patterns(".ua", ".understand-anything"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def load(self, *parts: str):
        path = self.project / ".ua" / Path(*parts)
        return json.loads(path.read_text(encoding="utf-8"))

    def test_diff_overlay(self) -> None:
        """git 改动 → diff.json → 渲染注入；.ua/ 自身产物不算改动。"""
        if not shutil.which("git"):
            self.skipTest("环境没有 git")

        for command in (
            ["git", "init", "-q"],
            ["git", "add", "-A"],
            ["git", "-c", "user.email=ua@test", "-c", "user.name=ua", "commit", "-qm", "init"],
        ):
            result = subprocess.run(command, cwd=self.project, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, f"{command} 失败：{result.stderr}")

        for stage in ("scan", "extract", "assemble"):
            result = run(stage, str(self.project))
            self.assertEqual(result.returncode, 0, f"{stage} 失败：{result.stderr}")

        target = self.project / "src" / "utils.ts"
        target.write_text(target.read_text(encoding="utf-8") + "\n// touched\n", encoding="utf-8")

        result = run("diff", str(self.project))
        self.assertEqual(result.returncode, 0, f"diff 失败：{result.stderr}")
        overlay = self.load("diff.json")
        self.assertEqual(overlay["files"], ["src/utils.ts"])
        # 查看器只认 changed / affected 两个字段（文件路径口径）
        self.assertEqual(overlay["changed"], ["src/utils.ts"])
        self.assertIsInstance(overlay["affected"], list)
        self.assertNotIn("src/utils.ts", overlay["affected"])
        self.assertIn("file:src/utils.ts", overlay["nodeIds"])
        self.assertTrue(
            all(not path.startswith(".ua/") for path in overlay["files"]),
            "数据目录被误算成改动",
        )

        result = run("render", str(self.project))
        self.assertEqual(result.returncode, 0, f"render 失败：{result.stderr}")
        html = (self.project / ".ua" / "dashboard.html").read_text(encoding="utf-8")
        self.assertNotIn("/*__UA_DIFF__*/null", html, "diff 叠加层未注入")
        self.assertIn("已内嵌", result.stdout)

    # ------------------------------------------------------------------
    def test_full_pipeline(self) -> None:
        for stage in ("scan", "extract", "assemble", "validate", "render"):
            result = run(stage, str(self.project))
            self.assertEqual(
                result.returncode, 0,
                f"{stage} 失败：\nstdout={result.stdout}\nstderr={result.stderr}",
            )

        scan = self.load("intermediate", "scan-result.json")
        self.assertEqual(scan["stats"]["totalFiles"], 9)
        self.assertIn("typescript", scan["project"]["languages"])
        self.assertIn("python", scan["project"]["languages"])
        self.assertIn("go", scan["project"]["languages"])
        self.assertGreaterEqual(len(scan["batches"]), 1)
        self.assertIn("src/app.ts", scan["importMap"]["src/index.ts"])
        self.assertIn("src/utils.ts", scan["importMap"]["src/index.ts"])

        skeleton = self.load("intermediate", "skeleton.json")
        ids = {node["id"] for node in skeleton["nodes"]}
        for expected in ("file:src/app.ts", "function:src/app.ts:createApp", "class:src/app.ts:App"):
            self.assertIn(expected, ids)

        graph = self.load("knowledge-graph.json")
        self.assertEqual(graph["version"], "1.0.0")
        self.assertTrue(graph["nodes"] and graph["edges"])
        self.assertTrue(graph["layers"])

        file_level = {
            "file", "config", "document", "service", "table",
            "endpoint", "pipeline", "schema", "resource",
        }
        layered = {node_id for layer in graph["layers"] for node_id in layer["nodeIds"]}
        for node in graph["nodes"]:
            self.assertTrue(node["summary"], f"{node['id']} 缺少摘要")
            self.assertTrue(node["tags"], f"{node['id']} 缺少标签")
            if node["type"] in file_level:
                self.assertIn(node["id"], layered, f"{node['id']} 未归属任何层")

        node_ids = {node["id"] for node in graph["nodes"]}
        for edge in graph["edges"]:
            self.assertIn(edge["source"], node_ids)
            self.assertIn(edge["target"], node_ids)
            self.assertGreater(edge["weight"], 0)

        self.assertGreaterEqual(len(graph["tour"]), 3)
        for index, step in enumerate(graph["tour"], 1):
            self.assertEqual(step["order"], index)
            self.assertTrue(step["nodeIds"])
            for node_id in step["nodeIds"]:
                self.assertIn(node_id, node_ids)

        html = (self.project / ".ua" / "dashboard.html").read_text(encoding="utf-8")
        self.assertNotIn("/*__UA_GRAPH__*/null", html)
        self.assertIn("file:src/app.ts", html)

        review = self.load("intermediate", "review.json")
        self.assertEqual(review["issues"], [])

    # ------------------------------------------------------------------
    def test_semantic_override(self) -> None:
        run("scan", str(self.project))
        run("extract", str(self.project))
        semantic_path = self.project / ".ua" / "intermediate" / "semantic.json"
        semantic_path.write_text(json.dumps({
            "project": {"name": "demo-renamed", "description": "语义覆盖测试"},
            "nodes": {
                "file:src/app.ts": {"summary": "自定义摘要", "tags": ["自定义"], "layer": "ui"},
            },
            "layers": [{"id": "ui", "name": "自定义 UI 层", "description": "覆盖后的层"}],
        }, ensure_ascii=False), encoding="utf-8")
        result = run("assemble", str(self.project))
        self.assertEqual(result.returncode, 0, result.stderr)

        graph = self.load("knowledge-graph.json")
        self.assertEqual(graph["project"]["name"], "demo-renamed")
        app_node = next(node for node in graph["nodes"] if node["id"] == "file:src/app.ts")
        self.assertEqual(app_node["summary"], "自定义摘要")
        self.assertEqual(app_node["tags"], ["自定义"])
        ui_layer = next(layer for layer in graph["layers"] if layer["id"] == "ui")
        self.assertEqual(ui_layer["name"], "自定义 UI 层")
        self.assertIn("file:src/app.ts", ui_layer["nodeIds"])

    # ------------------------------------------------------------------
    def test_query_progressive(self) -> None:
        """query 系列必须只打印切片：AI 靠它省 token，不能整图输出。"""
        run("scan", str(self.project))
        run("extract", str(self.project))
        run("assemble", str(self.project))
        graph_path = self.project / ".ua" / "knowledge-graph.json"
        graph_size = graph_path.stat().st_size

        stats = run("query", "stats", "--root", str(self.project))
        self.assertEqual(stats.returncode, 0, stats.stderr)
        self.assertIn("nodes", stats.stdout)
        self.assertLess(len(stats.stdout), 2000, "stats 输出过长，失去省 token 的意义")

        listing = run("query", "ls", "--root", str(self.project), "--limit", "4")
        self.assertEqual(listing.returncode, 0, listing.stderr)
        self.assertIn("--", listing.stdout)
        self.assertLess(len(listing.stdout), 3000)

        outline = run("query", "outline", "src/app.ts", "--root", str(self.project))
        self.assertEqual(outline.returncode, 0, outline.stderr)
        self.assertIn("symbols", outline.stdout)

        show = run("query", "show", "src/app.ts", "--root", str(self.project))
        self.assertEqual(show.returncode, 0, show.stderr)
        self.assertIn("file:src/app.ts", show.stdout)
        self.assertLess(len(show.stdout), graph_size / 4, "show 打印了过大的片段")

        deps = run("query", "deps", "src/app.ts", "--root", str(self.project))
        self.assertEqual(deps.returncode, 0, deps.stderr)

        missing = run("query", "show", "不存在的名字", "--root", str(self.project))
        self.assertEqual(missing.returncode, 1, "查不到时应返回 1 而不是崩")

    # ------------------------------------------------------------------
    def test_reference_edges(self) -> None:
        """extract 必须产出调用关系：否则选中函数只知道定义位置，不知道谁在调用它。"""
        run("scan", str(self.project))
        run("extract", str(self.project))
        skeleton = self.load("intermediate", "skeleton.json")
        triples = {(e["source"], e["target"], e["type"]) for e in skeleton["edges"]}

        # 跨文件函数调用（index.ts → app.ts）、同文件实例化（createApp → class App）、跨语言（Go / Python）
        self.assertIn(("function:src/index.ts:main", "function:src/app.ts:createApp", "calls"), triples)
        self.assertIn(("function:src/app.ts:createApp", "class:src/app.ts:App", "calls"), triples)
        self.assertIn(("class:src/app.ts:App", "function:src/utils.ts:formatName", "calls"), triples)
        self.assertIn(("function:main.go:main", "function:internal/greet/greet.go:Hello", "calls"), triples)
        self.assertIn(("function:pkg/core.py:run", "class:pkg/core.py:Greeter", "calls"), triples)

        # 反查：被调用者能列出全部调用方
        callers = {
            e["source"] for e in skeleton["edges"]
            if e["target"] == "function:src/app.ts:createApp" and e["type"] == "calls"
        }
        self.assertEqual(callers, {"function:src/index.ts:main"})

        # 不能在 import / package / 注释行上误连
        for source, target, _ in triples:
            if source == "file:src/index.ts":
                self.assertNotEqual(target, "function:src/app.ts:createApp")

        result = run("assemble", str(self.project))
        self.assertEqual(result.returncode, 0, result.stderr)

        result = run("query", "deps", "createApp", "--root", str(self.project))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("index.ts", result.stdout)
        self.assertIn("[calls]", result.stdout)
        impact = run("query", "impact", "createApp", "--root", str(self.project))
        self.assertEqual(impact.returncode, 0, impact.stderr)
        self.assertIn("src/index.ts", impact.stdout)

        # 渐进读图入口：stats 必须给出图龄/新鲜度，AI 才知道该读图还是重建
        stats = run("query", "stats", "--root", str(self.project))
        self.assertEqual(stats.returncode, 0, stats.stderr)
        self.assertIn("graph", stats.stdout)
        self.assertIn("commit", stats.stdout)
        self.assertIn("文件", stats.stdout)

    # ------------------------------------------------------------------
    def test_stdlib_only(self) -> None:
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                imported.add(node.module.split(".")[0])
        allowed = stdlib_module_names() | {"ua"}
        self.assertEqual(imported - allowed, set(), "ua.py 引入了非标准库依赖")

    # ------------------------------------------------------------------
    def test_ignore_rules(self) -> None:
        (self.project / "node_modules").mkdir()
        (self.project / "node_modules" / "junk.js").write_text("export const x = 1;\n", encoding="utf-8")
        (self.project / "secret.py").write_text("def hidden():\n    pass\n", encoding="utf-8")
        result = run("scan", str(self.project), "--exclude", "secret.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        scan = self.load("intermediate", "scan-result.json")
        paths = {entry["path"] for entry in scan["files"]}
        self.assertNotIn("secret.py", paths)
        self.assertFalse(any(path.startswith("node_modules/") for path in paths))
        self.assertGreaterEqual(scan["stats"]["filteredByIgnore"], 1)


    def test_python_package_imports(self) -> None:
        """包导入 / 相对导入 / __init__.py re-export 必须落到真实文件。"""
        # fixture 里的 from .util import slugify 也应被解析
        result = run("scan", str(self.project))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("pkg/util.py", self.load("intermediate", "scan-result.json")["importMap"]["pkg/core.py"])

        svc = self.project / "svc"
        svc.mkdir()
        (svc / "__init__.py").write_text("from svc.classes import Classes\n", encoding="utf-8")
        (svc / "classes.py").write_text("class Classes:\n    pass\n", encoding="utf-8")
        (svc / "students.py").write_text("from .classes import Classes\n", encoding="utf-8")
        (svc / "dao.py").write_text(
            "from svc import Classes\nfrom svc import students\nfrom . import students as s2\n",
            encoding="utf-8",
        )
        (self.project / "entry.py").write_text("import svc.dao\n", encoding="utf-8")
        result = run("scan", str(self.project))
        self.assertEqual(result.returncode, 0, result.stderr)
        imports = self.load("intermediate", "scan-result.json")["importMap"]
        self.assertIn("svc/__init__.py", imports["svc/dao.py"])
        self.assertIn("svc/classes.py", imports["svc/dao.py"], "re-export 未追踪")
        self.assertIn("svc/students.py", imports["svc/dao.py"])
        self.assertIn("svc/classes.py", imports["svc/students.py"], "相对导入未解析")
        self.assertIn("svc/dao.py", imports["entry.py"], "裸包 import 未解析")

    def test_c_include_and_go_package(self) -> None:
        """C include 带扩展名、Go import 指向包目录，都要能解析。"""
        native = self.project / "native"
        native.mkdir()
        (native / "util.h").write_text("#pragma once\n", encoding="utf-8")
        (native / "main.c").write_text('#include "util.h"\n', encoding="utf-8")
        (native / "app").mkdir()
        (native / "app" / "entry.c").write_text('#include "../util.h"\n', encoding="utf-8")
        (self.project / "internal" / "greet" / "api.go").write_text("package greet\n", encoding="utf-8")
        (self.project / "main.go").write_text(
            'package main\n\nimport "ua-demo/internal/greet"\n', encoding="utf-8"
        )
        result = run("scan", str(self.project))
        self.assertEqual(result.returncode, 0, result.stderr)
        imports = self.load("intermediate", "scan-result.json")["importMap"]
        self.assertIn("native/util.h", imports["native/main.c"])
        self.assertIn("native/util.h", imports["native/app/entry.c"])
        self.assertIn("internal/greet/api.go", imports["main.go"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
