#!/usr/bin/env python3
"""Understand Anything — 把代码库变成可交互知识图的零依赖流水线。

子命令（对应 SKILL.md 的 Phase 1 / 2 / 3 / 6 / 7）：
    scan <root>       扫描文件、识别语言与框架、解析 importMap、切分批次
    extract <root>    提取顶层符号，产出确定性骨架图 skeleton.json
    assemble <root>   合并语义层，生成 knowledge-graph.json + meta.json
    validate <root>   校验图完整性并输出 review.json
    render <root>     生成单文件 HTML 查看器

设计约束：
    - 零第三方依赖（仅 Python 3.9+ 标准库），离线可跑
    - 结构层（imports / contains / 符号）完全确定性，同输入同输出
    - 语义层（summary / tags / layer / tour）由调用方 agent 写入 semantic.json
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

# Windows 控制台不一定是 UTF-8（CI 上是 cp1252），中文输出会 UnicodeEncodeError。
# 统一按 UTF-8 输出；不支持 reconfigure 的环境保持原样。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):
    pass

VERSION = "4.0.0"
GRAPH_VERSION = "1.0.0"
MAX_BATCH_FILES = 25

# 上游 schema 的 13 种节点类型
NODE_TYPES = (
    "file", "function", "class", "module", "concept",
    "config", "document", "service", "table", "endpoint",
    "pipeline", "schema", "resource",
)

# 文件级节点：必须归属到某个 layer
FILE_LEVEL_TYPES = {
    "file", "config", "document", "service", "table",
    "endpoint", "pipeline", "schema", "resource",
}

# 上游 schema 的边权重表；未列出的类型取 0.5
EDGE_WEIGHTS = {
    "contains": 1.0,
    "inherits": 0.9,
    "implements": 0.9,
    "calls": 0.8,
    "exports": 0.8,
    "defines_schema": 0.8,
    "imports": 0.7,
    "deploys": 0.7,
    "migrates": 0.7,
    "depends_on": 0.6,
    "configures": 0.6,
    "triggers": 0.6,
    "tested_by": 0.5,
    "documents": 0.5,
    "provisions": 0.5,
    "serves": 0.5,
    "routes": 0.5,
}

# 内置排除规则（gitignore 语法，可在 .ua/.understandignore 里覆盖）
DEFAULT_IGNORES = (
    "**/node_modules/**",
    "**/.git/**",
    "**/dist/**",
    "**/build/**",
    "**/out/**",
    "**/.next/**",
    "**/.nuxt/**",
    "**/.turbo/**",
    "**/coverage/**",
    "**/.venv/**",
    "**/venv/**",
    "**/__pycache__/**",
    "**/.mypy_cache/**",
    "**/.pytest_cache/**",
    "**/.ruff_cache/**",
    "**/target/**",
    "**/vendor/**",
    "**/Pods/**",
    "**/.idea/**",
    "**/.vscode/**",
    "**/.ua/**",
    "**/.understand-anything/**",
    "**/*.min.js",
    "**/*.min.css",
    "**/*.map",
    "**/*.lock",
    "**/pnpm-lock.yaml",
    "**/package-lock.json",
    "**/yarn.lock",
    "**/*.png",
    "**/*.jpg",
    "**/*.jpeg",
    "**/*.gif",
    "**/*.ico",
    "**/*.pdf",
    "**/*.zip",
    "**/*.gz",
    "**/*.woff",
    "**/*.woff2",
    "**/*.ttf",
    "**/*.otf",
    "**/*.mp4",
    "**/*.mp3",
    "**/*.wav",
    "**/*.db",
    "**/*.sqlite",
    "**/*.parquet",
)

# 扩展名 → 语言
EXT_LANGUAGE = {
    ".py": "python", ".pyi": "python",
    ".ts": "typescript", ".tsx": "typescript", ".mts": "typescript", ".cts": "typescript",
    ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript", ".cjs": "javascript",
    ".vue": "vue", ".svelte": "svelte",
    ".go": "go", ".java": "java", ".kt": "kotlin", ".kts": "kotlin",
    ".rs": "rust", ".rb": "ruby", ".php": "php", ".swift": "swift", ".dart": "dart",
    ".scala": "scala", ".c": "c", ".h": "c", ".cc": "cpp", ".cpp": "cpp",
    ".cxx": "cpp", ".hpp": "cpp", ".cs": "csharp", ".lua": "lua",
    ".sh": "shell", ".bash": "shell", ".zsh": "shell", ".ps1": "powershell",
    ".sql": "sql", ".ex": "elixir", ".exs": "elixir", ".hs": "haskell",
    ".clj": "clojure", ".r": "r", ".pl": "perl", ".m": "objectivec",
    ".md": "markdown", ".mdx": "markdown", ".rst": "restructuredtext",
    ".txt": "plaintext", ".adoc": "asciidoc",
    ".html": "html", ".htm": "html", ".css": "css", ".scss": "scss", ".less": "less",
    ".json": "json", ".jsonc": "json", ".yaml": "yaml", ".yml": "yaml",
    ".toml": "toml", ".ini": "ini", ".cfg": "ini", ".env": "dotenv",
    ".xml": "xml", ".graphql": "graphql", ".gql": "graphql",
    ".proto": "protobuf", ".tf": "terraform", ".tfvars": "terraform",
    ".csv": "csv", ".prisma": "prisma",
}

CODE_LANGUAGES = {
    "python", "typescript", "javascript", "vue", "svelte", "go", "java", "kotlin",
    "rust", "ruby", "php", "swift", "dart", "scala", "c", "cpp", "csharp",
    "lua", "shell", "powershell", "sql", "elixir", "haskell", "clojure",
    "r", "perl", "objectivec",
}
DOC_LANGUAGES = {"markdown", "restructuredtext", "plaintext", "asciidoc"}
CONFIG_LANGUAGES = {
    "json", "jsonc", "yaml", "toml", "ini", "dotenv", "xml",
    "graphql", "protobuf", "terraform", "prisma", "gomod", "cmake",
    "makefile", "config",
}
MARKUP_LANGUAGES = {"html", "css", "scss", "less"}
DATA_LANGUAGES = {"csv"}

MAX_FILE_BYTES = 1_500_000


# --------------------------------------------------------------------------
# 路径与数据目录
# --------------------------------------------------------------------------

def data_dir(root: Path) -> Path:
    """项目数据目录：优先保留旧版 .understand-anything/，否则用 .ua/。"""
    legacy = root / ".understand-anything"
    return legacy if legacy.is_dir() else root / ".ua"


def intermediate_dir(root: Path) -> Path:
    return data_dir(root) / "intermediate"


def rel_posix(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def read_text(path: Path) -> str:
    # utf-8-sig：Windows 上用 PowerShell 写出的 JSON 常带 BOM，直接 json.loads 会炸
    return path.read_text(encoding="utf-8-sig", errors="replace")


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def load_json(path: Path, default=None):
    try:
        return json.loads(read_text(path))
    except (OSError, ValueError):
        return default


def is_probably_binary(path: Path) -> bool:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return True
        with path.open("rb") as fh:
            return b"\x00" in fh.read(8192)
    except OSError:
        return True


# --------------------------------------------------------------------------
# .understandignore 规则引擎（gitignore 子集）
# --------------------------------------------------------------------------

def _translate_glob(pattern: str) -> str:
    """把 gitignore 通配符翻译成正则主体。"""
    out = []
    i = 0
    n = len(pattern)
    while i < n:
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("/**", i) and i + 3 == n:
            out.append("(?:/.*)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        else:
            ch = pattern[i]
            if ch == "*":
                out.append("[^/]*")
            elif ch == "?":
                out.append("[^/]")
            elif ch in ".^$+{}()|[]\\":
                out.append("\\" + ch)
            else:
                out.append(ch)
            i += 1
    return "".join(out)


def compile_ignore_rules(patterns) -> list:
    rules = []
    for raw in patterns:
        pattern = str(raw).strip()
        if not pattern or pattern.startswith("#"):
            continue
        negated = pattern.startswith("!")
        if negated:
            pattern = pattern[1:].strip()
        dir_only = pattern.endswith("/")
        if dir_only:
            pattern = pattern[:-1]
        anchored = pattern.startswith("/")
        if anchored:
            pattern = pattern[1:]
        pattern = pattern.replace("\\", "/")
        if not pattern:
            continue
        body = _translate_glob(pattern)
        if anchored or "/" in pattern:
            regex = "^" + body + ("(?:/.*)?$" if dir_only else "$")
        else:
            regex = "^(?:.*/)?" + body + ("(?:/.*)?$" if dir_only else "$")
        try:
            rules.append((re.compile(regex), negated))
        except re.error:
            continue
    return rules


def is_ignored(rel_path: str, rules) -> bool:
    """gitignore 语义：最后一条命中的规则生效。"""
    ignored = False
    for regex, negated in rules:
        if regex.match(rel_path):
            ignored = not negated
    return ignored


def load_ignore_rules(root: Path, extra_excludes=None) -> list:
    ua_dir = data_dir(root)
    patterns = list(DEFAULT_IGNORES)
    for candidate in (ua_dir / ".understandignore", root / ".understandignore"):
        if candidate.is_file():
            patterns.extend(read_text(candidate).splitlines())
            break
    for item in extra_excludes or []:
        patterns.extend(part for part in str(item).split(",") if part.strip())
    return compile_ignore_rules(patterns)


# --------------------------------------------------------------------------
# 文件遍历与分类
# --------------------------------------------------------------------------

SKIP_DIR_NAMES = {".git", "node_modules", ".ua", ".understand-anything"}


def walk_files(root: Path, rules):
    """返回 (kept_paths, filtered_count)，跳过二进制与大文件。"""
    kept, filtered = [], 0
    for dirpath, dirnames, filenames in os.walk(root):
        current = Path(dirpath)
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIR_NAMES)
        for name in sorted(filenames):
            path = current / name
            if path.is_symlink():
                continue
            rel = rel_posix(path, root)
            if is_ignored(rel, rules) or is_probably_binary(path):
                filtered += 1
                continue
            kept.append(path)
    return kept, filtered


def count_lines(path: Path) -> int:
    try:
        with path.open("rb") as fh:
            return fh.read().count(b"\n") + 1
    except OSError:
        return 0


def language_for(path: Path) -> str:
    name = path.name.lower()
    if name in {"dockerfile", "containerfile"}:
        return "dockerfile"
    if name in {"makefile", "gnumakefile"}:
        return "makefile"
    if name == "jenkinsfile":
        return "jenkinsfile"
    if name in {"go.mod", "go.sum"}:
        return "gomod"
    if name == "cmakelists.txt":
        return "cmake"
    if name in {".gitignore", ".dockerignore", ".understandignore", ".npmrc", ".editorconfig"}:
        return "config"
    return EXT_LANGUAGE.get(path.suffix.lower(), "unknown")


def category_for(path: Path, language: str) -> str:
    name = path.name.lower()
    parts = {part.lower() for part in path.parts[:-1]}
    if language in DOC_LANGUAGES:
        return "docs"
    if name in {"dockerfile", "containerfile", "docker-compose.yml", "docker-compose.yaml", "jenkinsfile"}:
        return "infra"
    if language == "terraform":
        return "infra"
    if language in CONFIG_LANGUAGES:
        if parts & {"k8s", "kubernetes", "helm", "deploy", "deployment", "manifests", "charts", "infra"}:
            return "infra"
        return "config"
    if language in DATA_LANGUAGES:
        return "data"
    if language in MARKUP_LANGUAGES:
        return "markup"
    if language in {"shell", "powershell"}:
        return "script"
    if language in CODE_LANGUAGES:
        return "code"
    return "code" if path.suffix else "data"


def node_type_for(path: Path, language: str, category: str) -> str:
    name = path.name.lower()
    lowered = path.as_posix().lower()
    if name in {"dockerfile", "containerfile"} or name.startswith("docker-compose"):
        return "service"
    if language == "terraform":
        return "resource"
    if language in {"graphql", "protobuf", "prisma"}:
        return "schema"
    if language == "jenkinsfile" or "/.github/workflows/" in lowered or name in {
        ".gitlab-ci.yml", "azure-pipelines.yml",
    }:
        return "pipeline"
    if category == "config":
        return "config"
    if category == "docs":
        return "document"
    if category == "infra":
        return "service"
    if "/migrations/" in lowered or "/migration/" in lowered:
        return "table"
    return "file"


# --------------------------------------------------------------------------
# 项目元信息与框架识别
# --------------------------------------------------------------------------

FRAMEWORK_HINTS = {
    "react": "React", "next": "Next.js", "vue": "Vue", "nuxt": "Nuxt",
    "svelte": "Svelte", "@angular/core": "Angular", "express": "Express",
    "fastify": "Fastify", "@nestjs/core": "NestJS", "vite": "Vite",
    "tailwindcss": "Tailwind CSS", "vitest": "Vitest", "jest": "Jest",
    "prisma": "Prisma", "@prisma/client": "Prisma", "electron": "Electron",
    "fastapi": "FastAPI", "django": "Django", "flask": "Flask",
    "sqlalchemy": "SQLAlchemy", "pytest": "pytest", "pydantic": "Pydantic",
    "gin-gonic": "Gin", "labstack/echo": "Echo", "gofiber/fiber": "Fiber",
    "actix-web": "Actix", "axum": "Axum", "tokio": "Tokio",
    "spring-boot": "Spring Boot", "spring-webmvc": "Spring MVC",
}


def detect_frameworks(root: Path, file_paths) -> list:
    found = []
    blob_parts = []
    for name in ("package.json", "requirements.txt", "pyproject.toml", "go.mod",
                 "Cargo.toml", "pom.xml", "build.gradle", "Gemfile", "composer.json"):
        candidate = root / name
        if candidate.is_file():
            blob_parts.append(read_text(candidate))
    for path in file_paths:
        if path.suffix.lower() in {".kt", ".java", ".cs"} and path.stat().st_size < 200_000:
            blob_parts.append(path.name)
    blob = "\n".join(blob_parts).lower()
    for needle, label in FRAMEWORK_HINTS.items():
        if needle.lower() in blob and label not in found:
            found.append(label)
    return sorted(found)


def detect_project_meta(root: Path, languages, frameworks) -> dict:
    name = root.name
    description = ""
    pkg = load_json(root / "package.json") or {}
    if isinstance(pkg, dict):
        name = pkg.get("name") or name
        description = pkg.get("description") or ""
    if not description:
        for readme in sorted(root.glob("README*")):
            if readme.is_file():
                for line in read_text(readme).splitlines():
                    stripped = line.strip().lstrip("#").strip()
                    if stripped:
                        description = stripped[:280]
                        break
                break
    return {
        "name": name,
        "description": description or f"{name} 的代码库知识图",
        "languages": languages,
        "frameworks": frameworks,
    }


# --------------------------------------------------------------------------
# 顶层符号提取（确定性，仅产出 function / class 节点）
# --------------------------------------------------------------------------
# 每条规则是 (正则, 节点类型, 允许的最大花括号深度)。
# 深度限制用来过滤嵌套闭包：深度 0 = 顶层，1 = 类成员。

SYMBOL_PATTERNS = {
    "python": [
        (re.compile(r"^(?:async\s+)?def\s+([A-Za-z_]\w*)\s*\("), "function", 0),
        (re.compile(r"^class\s+([A-Za-z_]\w*)\s*[\(:]"), "class", 0),
    ],
    "javascript": [
        (re.compile(r"^(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)"), "function", 0),
        (re.compile(r"^(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+([A-Za-z_$][\w$]*)"), "class", 0),
        (re.compile(r"^(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*(?::[^=]+)?=\s*(?:async\s*)?(?:function\b|\()"), "function", 0),
    ],
    "typescript": [
        (re.compile(r"^(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)"), "function", 0),
        (re.compile(r"^(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+([A-Za-z_$][\w$]*)"), "class", 0),
        (re.compile(r"^(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*(?::[^=]+)?=\s*(?:async\s*)?(?:function\b|\()"), "function", 0),
        (re.compile(r"^(?:export\s+)?(?:interface|type|enum)\s+([A-Za-z_$][\w$]*)"), "class", 0),
    ],
    "go": [
        (re.compile(r"^func\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)\s*[\(\[]"), "function", 0),
        (re.compile(r"^type\s+([A-Za-z_]\w*)\s+(?:struct|interface)\b"), "class", 0),
    ],
    "java": [
        (re.compile(r"^\s*(?:public|protected|private)?\s*(?:static\s+)?(?:final\s+)?(?:abstract\s+)?(?:sealed\s+)?(?:class|interface|enum|record)\s+([A-Za-z_]\w*)"), "class", 0),
        (re.compile(r"^\s{1,12}(?:public|protected|private)\s+(?:static\s+)?(?:final\s+|synchronized\s+|abstract\s+|native\s+)*(?:[\w<>\[\],\s.?]+)\s+([A-Za-z_]\w*)\s*\([^;{]*\)\s*(?:throws\s+[\w.,\s]+)?\{?$"), "function", 1),
    ],
    "kotlin": [
        (re.compile(r"^\s*(?:private|internal|public|protected)?\s*(?:open|abstract|sealed|data|enum|annotation|inner)?\s*class\s+([A-Za-z_]\w*)"), "class", 0),
        (re.compile(r"^\s*(?:(?:private|internal|public|protected|override|suspend|inline|operator|infix|tailrec|external)\s+)*fun\s+(?:<[^>]*>\s*)?(?:[\w.]+\.)?([A-Za-z_]\w*)\s*\("), "function", 1),
    ],
    "rust": [
        (re.compile(r"^(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:const\s+)?(?:unsafe\s+)?fn\s+([A-Za-z_]\w*)"), "function", 0),
        (re.compile(r"^(?:pub(?:\([^)]*\))?\s+)?(?:struct|enum|trait|union)\s+([A-Za-z_]\w*)"), "class", 0),
    ],
    "ruby": [
        (re.compile(r"^\s*def\s+(?:self\.)?([A-Za-z_]\w*[?!=]?)"), "function", 1),
        (re.compile(r"^\s*(?:class|module)\s+([A-Z]\w*)"), "class", 0),
    ],
    "php": [
        (re.compile(r"^\s*(?:(?:public|private|protected|static|abstract|final)\s+)*function\s+([A-Za-z_]\w*)"), "function", 1),
        (re.compile(r"^\s*(?:abstract\s+|final\s+)?(?:class|interface|trait|enum)\s+([A-Za-z_]\w*)"), "class", 0),
    ],
    "swift": [
        (re.compile(r"^\s*(?:(?:public|private|internal|fileprivate|open|static|class|override|final|mutating|@\w+)\s+)*func\s+([A-Za-z_]\w*)"), "function", 1),
        (re.compile(r"^\s*(?:(?:public|private|internal|fileprivate|open|final)\s+)*(?:class|struct|enum|protocol|actor|extension)\s+([A-Za-z_]\w*)"), "class", 0),
    ],
    "dart": [
        (re.compile(r"^\s*(?:abstract\s+|final\s+|base\s+|sealed\s+)?class\s+([A-Za-z_]\w*)"), "class", 0),
        (re.compile(r"^\s*(?:static\s+)?(?:Future<[^>]*>|void|bool|int|double|String|dynamic|[\w<>?,\s]+?)\s+([A-Za-z_]\w*)\s*\([^;]*\)\s*(?:async\s*)?\{"), "function", 1),
    ],
    "scala": [
        (re.compile(r"^\s*(?:(?:private|protected|final|implicit|override|inline)\s+)*def\s+([A-Za-z_]\w*)"), "function", 1),
        (re.compile(r"^\s*(?:(?:private|protected|final|sealed|abstract|case|implicit)\s+)*(?:class|object|trait)\s+([A-Za-z_]\w*)"), "class", 0),
    ],
    "c": [
        (re.compile(r"^\s*(?:class|struct)\s+([A-Za-z_]\w*)"), "class", 0),
        (re.compile(r"^(?:static\s+|inline\s+|extern\s+|const\s+)*[A-Za-z_]\w*[\s\*]+([A-Za-z_]\w*)\s*\([^;]*\)\s*\{?\s*$"), "function", 0),
    ],
    "cpp": [
        (re.compile(r"^\s*(?:class|struct)\s+([A-Za-z_]\w*)"), "class", 0),
        (re.compile(r"^(?:static\s+|inline\s+|extern\s+|const\s+)*[A-Za-z_]\w*[\s\*]+([A-Za-z_]\w*)\s*\([^;]*\)\s*\{?\s*$"), "function", 0),
    ],
    "csharp": [
        (re.compile(r"^\s*(?:(?:public|private|protected|internal|static|sealed|abstract|partial)\s+)*(?:class|interface|struct|record|enum)\s+([A-Za-z_]\w*)"), "class", 0),
        (re.compile(r"^\s*(?:(?:public|private|protected|internal|static|virtual|override|async|sealed|extern|unsafe)\s+)+[\w<>\[\],\s]+\s+([A-Za-z_]\w*)\s*\("), "function", 1),
    ],
    "lua": [
        (re.compile(r"^\s*(?:local\s+)?function\s+([\w.:]+)"), "function", 0),
    ],
    "shell": [
        (re.compile(r"^(?:function\s+)?([A-Za-z_]\w*)\s*\(\)\s*\{"), "function", 0),
    ],
    "powershell": [
        (re.compile(r"^\s*function\s+([A-Za-z_][\w-]*)"), "function", 0),
    ],
    "elixir": [
        (re.compile(r"^\s*def(?:p)?\s+([A-Za-z_]\w*[?!]?)"), "function", 1),
        (re.compile(r"^\s*defmodule\s+([\w.]+)"), "class", 0),
    ],
}


def _brace_delta(line: str) -> int:
    """粗略计算花括号深度变化，先剔除字符串与行注释。"""
    cleaned = re.sub(r'"(?:\\.|[^"\\])*"', '""', line)
    cleaned = re.sub(r"'(?:\\.|[^'\\])*'", "''", cleaned)
    cleaned = re.sub(r"//.*$", "", cleaned)
    cleaned = re.sub(r"/\*.*?\*/", "", cleaned)
    return cleaned.count("{") - cleaned.count("}")


def extract_symbols(text: str, language: str) -> list:
    """返回 [{"name", "kind", "line"}]，只保留顶层/类成员符号。"""
    patterns = SYMBOL_PATTERNS.get(language)
    if not patterns:
        return []
    symbols = []
    seen = set()
    depth = 0
    for lineno, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if stripped:
            for regex, kind, max_depth in patterns:
                match = regex.match(line)
                if not match:
                    continue
                if depth <= max_depth:
                    name = match.group(1)
                    key = (kind, name)
                    if key not in seen and len(name) < 120:
                        seen.add(key)
                        symbols.append({"name": name, "kind": kind, "line": lineno})
                break
        depth = max(0, depth + _brace_delta(line))
        if depth > 40:
            depth = 0
    return symbols


# --------------------------------------------------------------------------
# import 解析与项目内解析
# --------------------------------------------------------------------------

JS_IMPORT_RES = (
    re.compile(r"""(?:^|[\s;])(?:import|export)\s+(?:type\s+)?(?:[^;'"]*?\s+from\s+)?['"]([^'"]+)['"]""", re.M),
    re.compile(r"""require\s*\(\s*['"]([^'"]+)['"]\s*\)"""),
    re.compile(r"""import\s*\(\s*['"]([^'"]+)['"]\s*\)"""),
)
PY_IMPORT_RES = (
    re.compile(r"""^[ \t]*import[ \t]+([\w.]+(?:\s*,\s*[\w.]+)*)""", re.M),
    re.compile(r"""^[ \t]*from[ \t]+(\.*[\w.]*)[ \t]+import[ \t]+""", re.M),
)
GENERIC_IMPORT_RES = {
    "go": (re.compile(r"""^[ \t]*(?:[\w.]+\s+)?"([\w.\-/]+)"[ \t]*$""", re.M),),
    "java": (re.compile(r"""^[ \t]*import[ \t]+(?:static[ \t]+)?([\w.]+)""", re.M),),
    "kotlin": (re.compile(r"""^[ \t]*import[ \t]+([\w.]+)""", re.M),),
    "scala": (re.compile(r"""^[ \t]*import[ \t]+([\w.]+)""", re.M),),
    "rust": (re.compile(r"""^[ \t]*use[ \t]+([\w:]+)""", re.M),),
    "ruby": (re.compile(r"""^[ \t]*require(?:_relative)?[ \t]+['"]([^'"]+)['"]""", re.M),),
    "php": (re.compile(r"""^[ \t]*(?:use|require|include)(?:_once)?[ \t]+['"]?([\w\\/.:]+)['"]?[ \t]*;""", re.M),),
    "c": (re.compile(r"""^[ \t]*#include[ \t]+"([^"]+)\"""", re.M),),
    "cpp": (re.compile(r"""^[ \t]*#include[ \t]+"([^"]+)\"""", re.M),),
    "csharp": (re.compile(r"""^[ \t]*using[ \t]+([\w.]+)[ \t]*;""", re.M),),
    "swift": (re.compile(r"""^[ \t]*import[ \t]+(\w+)""", re.M),),
}


def extract_import_specs(text: str, language: str) -> list:
    """抽取原始 import 说明符（未解析）。"""
    specs = []
    if language in {"javascript", "typescript", "vue", "svelte"}:
        for regex in JS_IMPORT_RES:
            specs.extend(match.group(1) for match in regex.finditer(text))
    elif language == "python":
        for match in PY_IMPORT_RES[0].finditer(text):
            specs.extend(part.strip() for part in match.group(1).split(","))
        for match in PY_IMPORT_RES[1].finditer(text):
            module = match.group(1).strip()
            if module:
                specs.append(module)
    else:
        for regex in GENERIC_IMPORT_RES.get(language, ()):
            specs.extend(match.group(1) for match in regex.finditer(text))
    cleaned = []
    for spec in specs:
        spec = spec.strip()
        if spec and len(spec) < 300:
            cleaned.append(spec)
    return cleaned


def build_resolver(rel_paths) -> dict:
    """构建后缀 → 相对路径索引，用于把 import 说明符解析到项目内文件。"""
    suffix_map = {}
    for rel in rel_paths:
        no_ext = rel.rsplit(".", 1)[0] if "." in rel.rsplit("/", 1)[-1] else rel
        parts = no_ext.split("/")
        for idx in range(len(parts)):
            suffix_map.setdefault("/".join(parts[idx:]), rel)
    return suffix_map


def resolve_spec(spec: str, src_rel: str, rel_set: set, suffix_map: dict):
    """把 import 说明符解析成项目内相对路径；外部依赖返回 None。"""
    spec = spec.strip()
    if not spec:
        return None
    # Vite/webpack 的 ?raw / #hash 后缀不是文件路径的一部分
    spec = spec.split("?")[0].split("#")[0]
    if not spec:
        return None
    if spec.startswith("."):
        base_parts = src_rel.split("/")[:-1]
        for part in spec.split("/"):
            if part in ("", "."):
                continue
            if part == "..":
                if base_parts:
                    base_parts.pop()
            else:
                base_parts.append(part)
        joined = "/".join(base_parts)
        for candidate in (
            joined, joined + ".ts", joined + ".tsx", joined + ".js", joined + ".jsx",
            joined + ".mjs", joined + ".cjs", joined + ".vue", joined + ".svelte",
            joined + ".py", joined + ".go", joined + ".rs", joined + ".rb",
            joined + ".h", joined + ".hpp", joined + ".hh", joined + ".hxx",
            joined + ".c", joined + ".cc", joined + ".cpp",
            joined + "/index.ts", joined + "/index.tsx", joined + "/index.js",
            joined + "/index.jsx", joined + "/__init__.py", joined + "/mod.rs",
        ):
            if candidate in rel_set:
                return candidate
        return None
    needle = spec.replace("::", "/").replace("\\", "/").replace(".", "/").strip("/")
    hit = suffix_map.get(needle)
    if hit:
        return hit
    # 逐段去除包名前缀再试（com.example.Foo → Foo），并补包目录候选：
    # 裸包名 models 要能命中 models/__init__.py；前端别名目录命中 index / mod。
    parts = needle.split("/")
    for idx in range(len(parts)):
        stem = "/".join(parts[idx:])
        for candidate in (stem, stem + "/__init__", stem + "/index", stem + "/mod"):
            hit = suffix_map.get(candidate)
            if hit:
                return hit
    return None


# C/C++ 的 #include 带扩展名，而 suffix_map 的键是不带扩展名的路径
_SOURCE_EXTS = (".h", ".hpp", ".hh", ".hxx", ".c", ".cc", ".cpp", ".cxx", ".inl", ".m", ".mm")


def strip_source_ext(spec: str) -> str:
    low = spec.lower()
    for ext in _SOURCE_EXTS:
        if low.endswith(ext):
            return spec[: -len(ext)]
    return spec


def build_dir_index(rel_paths) -> dict:
    """目录后缀 → 目录内文件，用于 Go 这种「import 的是包目录」的语言。"""
    index = {}
    for rel in rel_paths:
        dirs = rel.split("/")[:-1]
        for idx in range(len(dirs)):
            index.setdefault("/".join(dirs[idx:]), []).append(rel)
    return {key: sorted(files) for key, files in index.items()}


def resolve_go_spec(spec: str, dir_index: dict, cap: int = 12) -> list:
    """Go import 是包级路径：映射到目录内所有 .go 文件（有上限，避免大包炸边数）。"""
    needle = spec.strip().strip('"').replace("\\", "/").strip("/")
    parts = [part for part in needle.split("/") if part]
    for idx in range(len(parts)):
        files = dir_index.get("/".join(parts[idx:]))
        if files:
            picked = [rel for rel in files if rel.endswith(".go")][:cap]
            if picked:
                return picked
    return []


class PythonImportResolver:
    """把 Python 的 import 语义映射到项目内文件。

    比 resolve_spec 多做的三件事（都是实际踩过的坑）：
    - 裸包名 ``models`` 命中 ``models/__init__.py``（build_resolver 只收录文件，不收目录）
    - ``from .x import y`` / ``from .. import z`` 按包层级解析（旧实现把 ``.x`` 当目录名）
    - ``from models import Classes`` 顺着 ``models/__init__.py`` 的 re-export 追到
      ``models/classes.py``，否则调用关系只能看到 ``__init__.py``
    """

    MAX_REEXPORT_DEPTH = 3

    def __init__(self, root: Path, rel_set: set, suffix_map: dict):
        self.root = root
        self.rel_set = rel_set
        self.suffix_map = suffix_map
        self._parsed: dict = {}
        self._module_cache: dict = {}

    # -- AST 缓存 --------------------------------------------------------
    def parsed_ok(self, rel: str) -> bool:
        """Python 2 等无法 parse 的文件返回 False，调用方回退到正则解析。"""
        return self._parse(rel)["ok"]

    def _parse(self, rel: str) -> dict:
        cached = self._parsed.get(rel)
        if cached is not None:
            return cached
        data = {"imports": [], "defs": set(), "ok": False}
        try:
            tree = ast.parse(read_text(self.root / rel))
        except (OSError, SyntaxError, ValueError, RecursionError):
            self._parsed[rel] = data
            return data
        data["ok"] = True
        # import 要连 if TYPE_CHECKING / try-except 里的可选依赖一起收（ast.walk）
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    data["imports"].append({
                        "kind": "import",
                        "module": alias.name,
                        "level": 0,
                        "names": [(alias.name, alias.asname)],
                    })
            elif isinstance(node, ast.ImportFrom):
                data["imports"].append({
                    "kind": "from",
                    "module": node.module or "",
                    "level": node.level or 0,
                    "names": [(alias.name, alias.asname) for alias in node.names],
                })
        # 顶层定义才是 re-export 判断依据，函数体里的赋值不算
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                data["defs"].add(node.name)
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        data["defs"].add(target.id)
        self._parsed[rel] = data
        return data

    # -- 模块 → 文件 -----------------------------------------------------
    def _file_for_path(self, segs: list):
        joined = "/".join(segs)
        for candidate in (joined + ".py", joined + "/__init__.py"):
            if candidate in self.rel_set:
                return candidate
        return None

    def _resolve_module(self, module: str, level: int, src_rel: str):
        key = (module, level, src_rel)
        if key in self._module_cache:
            return self._module_cache[key]
        segs = [part for part in (module or "").split(".") if part]
        if level:
            base = src_rel.split("/")[:-1]
            drop = level - 1
            if drop > 0:
                base = base[: max(0, len(base) - drop)]
            segs = base + segs
            hit = self._file_for_path(segs)
            if hit is None and not module:
                hit = self._file_for_path(base)
        else:
            hit = self._file_for_path(segs)
            for idx in range(1, len(segs)):
                if hit:
                    break
                hit = self._file_for_path(segs[idx:])
            if hit is None:
                needle = "/".join(segs)
                hit = self.suffix_map.get(needle) if needle else None
                if hit is None and needle:
                    hit = self.suffix_map.get(needle + "/__init__")
        self._module_cache[key] = hit
        return hit

    @staticmethod
    def _package_dir(module: str, level: int, src_rel: str, resolved) -> str:
        if resolved:
            if resolved.endswith("/__init__.py"):
                return resolved[: -len("/__init__.py")]
            return resolved.rsplit("/", 1)[0]
        segs = [part for part in (module or "").split(".") if part]
        if level:
            base = src_rel.split("/")[:-1]
            drop = level - 1
            if drop > 0:
                base = base[: max(0, len(base) - drop)]
            segs = base + segs
        return "/".join(segs)

    def _submodule(self, pkg_dir: str, name: str):
        joined = f"{pkg_dir}/{name}" if pkg_dir else name
        for candidate in (joined + ".py", joined + "/__init__.py"):
            if candidate in self.rel_set:
                return candidate
        return None

    # -- re-export 追踪 ---------------------------------------------------
    def _reexports(self, rel: str, name: str, depth: int = 0, seen=None) -> list:
        if depth > self.MAX_REEXPORT_DEPTH:
            return []
        seen = seen if seen is not None else set()
        token = (rel, name)
        if token in seen:
            return []
        seen.add(token)
        data = self._parse(rel)
        if name in data["defs"]:
            return []
        found = []
        for imp in data["imports"]:
            if imp["kind"] != "from":
                continue
            for original, asname in imp["names"]:
                if original == "*" or (asname or original) != name:
                    continue
                target = self._resolve_module(imp["module"], imp["level"], rel)
                if target:
                    found.append(target)
                    found.extend(self._reexports(target, original, depth + 1, seen))
        return found

    # -- 对外入口 ---------------------------------------------------------
    def resolve_file(self, src_rel: str) -> list:
        data = self._parse(src_rel)
        if not data["ok"]:
            return []
        targets = []

        def add(rel):
            if rel and rel != src_rel and rel not in targets:
                targets.append(rel)

        for imp in data["imports"]:
            if imp["kind"] == "import":
                for module, _asname in imp["names"]:
                    add(self._resolve_module(module, 0, src_rel))
                continue
            resolved = self._resolve_module(imp["module"], imp["level"], src_rel)
            add(resolved)
            pkg_dir = self._package_dir(imp["module"], imp["level"], src_rel, resolved)
            for name, _asname in imp["names"]:
                if name == "*":
                    continue
                submodule = self._submodule(pkg_dir, name)
                if submodule:
                    add(submodule)
                    continue
                if resolved:
                    for target in self._reexports(resolved, name):
                        add(target)
        return targets


# --------------------------------------------------------------------------
# Phase 1 — scan
# --------------------------------------------------------------------------

def iso_now() -> str:
    offset = time.strftime("%z") or "+0000"
    return time.strftime("%Y-%m-%dT%H:%M:%S") + offset[:3] + ":" + offset[3:]


def git_commit(root: Path) -> str:
    """直接读 .git，避免 subprocess 在受限沙箱里被拒绝。"""
    head = root / ".git" / "HEAD"
    try:
        content = head.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""
    if content.startswith("ref:"):
        ref = content.split(":", 1)[1].strip()
        try:
            return (root / ".git" / ref).read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            return ""
    return content


def build_batches(entries, max_files: int = MAX_BATCH_FILES) -> list:
    """按顶层目录聚类后切块，让同一批的语义更相关。"""
    groups = {}
    for entry in entries:
        parts = entry["path"].split("/")
        groups.setdefault(parts[0] if len(parts) > 1 else ".", []).append(entry)
    batches, current, lines = [], [], 0
    for key in sorted(groups, key=lambda name: (-len(groups[name]), name)):
        for entry in sorted(groups[key], key=lambda item: item["path"]):
            if current and (len(current) >= max_files or lines + entry["sizeLines"] > 4000):
                batches.append((current, lines))
                current, lines = [], 0
            current.append(entry)
            lines += entry["sizeLines"]
    if current:
        batches.append((current, lines))
    return [
        {
            "index": index,
            "files": [entry["path"] for entry in files],
            "totalLines": lines,
        }
        for index, (files, lines) in enumerate(batches, 1)
    ]


def cmd_scan(args) -> int:
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"[ua] 目标目录不存在: {root}", file=sys.stderr)
        return 2
    rules = load_ignore_rules(root, args.exclude)
    paths, filtered = walk_files(root, rules)
    entries = []
    for path in paths:
        language = language_for(path)
        category = category_for(path, language)
        entries.append({
            "path": rel_posix(path, root),
            "language": language,
            "fileCategory": category,
            "nodeType": node_type_for(path, language, category),
            "sizeLines": count_lines(path),
            "sizeBytes": path.stat().st_size if path.exists() else 0,
        })
    rel_paths = [entry["path"] for entry in entries]
    rel_set = set(rel_paths)
    suffix_map = build_resolver(rel_paths)
    dir_index = build_dir_index(rel_paths)
    py_resolver = PythonImportResolver(root, rel_set, suffix_map)
    import_map = {}
    for entry in entries:
        try:
            text = read_text(root / entry["path"])
        except OSError:
            text = ""
        language = entry["language"]
        resolved = []
        if language == "python" and py_resolver.parsed_ok(entry["path"]):
            resolved = py_resolver.resolve_file(entry["path"])
        else:
            for spec in extract_import_specs(text, language):
                if language in {"c", "cpp"}:
                    spec = strip_source_ext(spec)
                if language == "go":
                    for target in resolve_go_spec(spec, dir_index):
                        if target != entry["path"] and target not in resolved:
                            resolved.append(target)
                    continue
                target = resolve_spec(spec, entry["path"], rel_set, suffix_map)
                if target and target != entry["path"] and target not in resolved:
                    resolved.append(target)
        import_map[entry["path"]] = resolved
    languages = sorted({entry["language"] for entry in entries} - {"unknown"})
    frameworks = detect_frameworks(root, [root / entry["path"] for entry in entries])
    project = detect_project_meta(root, languages, frameworks)
    batches = build_batches(entries)
    total = len(entries)
    complexity = "small" if total < 50 else "medium" if total < 300 else "large"
    result = {
        "projectRoot": str(root),
        "project": project,
        "files": entries,
        "importMap": import_map,
        "batches": batches,
        "stats": {
            "totalFiles": total,
            "filteredByIgnore": filtered,
            "complexity": complexity,
        },
    }
    out = intermediate_dir(root) / "scan-result.json"
    write_json(out, result)
    print(f"[ua] scan 完成：{total} 个文件（过滤 {filtered}）"
          f"，{len(languages)} 种语言，{len(batches)} 个批次")
    print(f"[ua] 复杂度：{complexity}；输出：{out}")
    return 0


# --------------------------------------------------------------------------
# Phase 2 — extract（确定性骨架图）
# --------------------------------------------------------------------------


# --------------------------------------------------------------------------
# Phase 2b — 调用关系（确定性）：谁引用了哪个函数/类
# --------------------------------------------------------------------------

_IDENT = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*")
_STRINGS = re.compile(r"\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`")
_IMPORT_LINE = re.compile(
    r"^\s*(?:import\b|from\s+\S+\s+import\b|require\b|require_relative\b|use\b|using\b"
    r"|include\b|#include\b|export\s+.*\bfrom\b|package\b)"
)
_COMMENT_LINE = re.compile(r"^\s*(?://|#|\*|/\*)")
_EXTENDS = re.compile(r"\bextends\s+([A-Za-z_$][\w$]*)")
_IMPLEMENTS = re.compile(r"\bimplements\s+([A-Za-z_$][\w$]*)")
_REF_SOURCE_CAP = 80
_REF_EDGE_CAP = 40000


def _scan_chunk(chunk):
    """逐行取标识符：跳过 import/注释行，先剥掉字符串字面量，避免把文案里的名字当调用。"""
    for raw in chunk:
        if not raw or _COMMENT_LINE.match(raw) or _IMPORT_LINE.match(raw):
            continue
        for token in _IDENT.findall(_STRINGS.sub(" ", raw)):
            yield token


def build_reference_edges(scan, root, file_nodes, symbols, seen_edges, seen_ids, edges):
    """给每个函数/类/模块补 calls / inherits / implements 边。

    解析规则（保守优先，宁可少一条也不瞎连）：
    1. 同文件引用永远允许（局部调用）；跨文件时目标必须唯一，或调用方 import 了目标文件；
    2. 目标唯一但名字很短（<4 字符）不跨文件连，避免 init/main/run 这类误伤；
    3. import/package/注释行里的名字不算调用；
    4. 每个调用方最多 80 条，全项目最多 40000 条，大仓库不出边爆炸。
    """
    by_name = {}
    for symbol in symbols:
        by_name.setdefault(symbol["name"], []).append(symbol)
    import_adjacency = {}
    for rel, targets in (scan.get("importMap") or {}).items():
        import_adjacency.setdefault(rel, set()).update(targets)

    emitted = 0

    def emit(caller, target, kind):
        nonlocal emitted
        if emitted >= _REF_EDGE_CAP or caller == target["id"] or caller not in seen_ids:
            return
        key = (caller, target["id"], kind)
        if key in seen_edges:
            return
        seen_edges.add(key)
        edges.append({
            "source": caller,
            "target": target["id"],
            "type": kind,
            "weight": EDGE_WEIGHTS.get(kind, 0.5),
        })
        emitted += 1

    for entry in sorted(scan["files"], key=lambda item: item["path"]):
        rel = entry["path"]
        file_id = file_nodes[rel]
        try:
            text = read_text(root / rel)
        except OSError:
            continue
        lines = text.splitlines()
        if not lines:
            continue
        nlines = len(lines)
        own = sorted(
            (s for s in symbols if s.get("rel") == rel),
            key=lambda item: item.get("line") or 1,
        )
        chunks = []
        cursor = 1
        for index, symbol in enumerate(own):
            start = max(1, min(symbol.get("line") or 1, nlines))
            end = own[index + 1]["line"] - 1 if index + 1 < len(own) else nlines
            end = max(start, min(end, nlines))
            if start > cursor:
                chunks.append((file_id, lines[cursor - 1:start - 1]))
            chunks.append((symbol["id"], lines[start - 1:end]))
            cursor = end + 1
        if cursor <= nlines:
            chunks.append((file_id, lines[cursor - 1:]))

        imported = import_adjacency.get(rel, ())

        for caller, chunk in chunks:
            used = 0
            for token in _scan_chunk(chunk):
                hits = by_name.get(token)
                if not hits:
                    continue
                target = None
                for candidate in hits:
                    if candidate["id"] == caller:
                        continue
                    if candidate["rel"] == rel or candidate["rel"] in imported:
                        target = candidate
                        break
                if target is None and len(hits) == 1 and len(token) >= 4:
                    target = hits[0]
                if target is None or target["id"] == caller:
                    continue
                emit(caller, target, "calls")
                used += 1
                if used >= _REF_SOURCE_CAP or emitted >= _REF_EDGE_CAP:
                    break
            if emitted >= _REF_EDGE_CAP:
                break
        if emitted >= _REF_EDGE_CAP:
            break

        # 类继承 / 接口实现：只看类定义头 3 行，覆盖多行 class 声明
        for symbol in own:
            if symbol["kind"] != "class":
                continue
            header = "\n".join(lines[symbol["line"] - 1:symbol["line"] + 2])
            for pattern, kind in ((_EXTENDS, "inherits"), (_IMPLEMENTS, "implements")):
                for name in pattern.findall(header):
                    for candidate in by_name.get(name, []):
                        if candidate["kind"] == "class" and candidate["id"] != symbol["id"]:
                            emit(symbol["id"], candidate, kind)

    return emitted


def cmd_extract(args) -> int:
    root = Path(args.root).resolve()
    inter = intermediate_dir(root)
    scan = load_json(inter / "scan-result.json")
    if not scan:
        print("[ua] 缺少 intermediate/scan-result.json，请先运行 scan", file=sys.stderr)
        return 2

    nodes, edges = [], []
    file_nodes, seen_ids, seen_edges = {}, set(), set()

    for entry in scan["files"]:
        rel = entry["path"]
        node_id = f'{entry["nodeType"]}:{rel}'
        file_nodes[rel] = node_id
        seen_ids.add(node_id)
        lines = entry["sizeLines"]
        nodes.append({
            "id": node_id,
            "type": entry["nodeType"],
            "name": rel.rsplit("/", 1)[-1],
            "filePath": rel,
            "language": entry["language"],
            "fileCategory": entry["fileCategory"],
            "sizeLines": lines,
            "summary": "",
            "tags": [],
            "complexity": "low" if lines < 120 else "medium" if lines < 400 else "high",
        })

    for entry in scan["files"]:
        rel = entry["path"]
        source = file_nodes[rel]
        try:
            text = read_text(root / rel)
        except OSError:
            continue
        for symbol in extract_symbols(text, entry["language"]):
            symbol_id = f'{symbol["kind"]}:{rel}:{symbol["name"]}'
            if symbol_id in seen_ids:
                continue
            seen_ids.add(symbol_id)
            nodes.append({
                "id": symbol_id,
                "type": symbol["kind"],
                "name": symbol["name"],
                "filePath": rel,
                "line": symbol["line"],
                "summary": "",
                "tags": [],
            })
            edge = (source, symbol_id, "contains")
            if edge not in seen_edges:
                seen_edges.add(edge)
                edges.append({
                    "source": source,
                    "target": symbol_id,
                    "type": "contains",
                    "weight": EDGE_WEIGHTS["contains"],
                })

    for rel, targets in (scan.get("importMap") or {}).items():
        source = file_nodes.get(rel)
        if not source:
            continue
        for target in targets:
            target_id = file_nodes.get(target)
            if not target_id or target_id == source:
                continue
            edge = (source, target_id, "imports")
            if edge in seen_edges:
                continue
            seen_edges.add(edge)
            edges.append({
                "source": source,
                "target": target_id,
                "type": "imports",
                "weight": EDGE_WEIGHTS["imports"],
            })

    symbols = [
        {"id": node["id"], "name": node["name"], "kind": node["type"],
         "rel": node["filePath"], "line": node.get("line")}
        for node in nodes
        if node["type"] in ("function", "class")
    ]
    call_edges = build_reference_edges(scan, root, file_nodes, symbols, seen_edges, seen_ids, edges)

    skeleton = {
        "project": scan.get("project", {}),
        "files": scan["files"],
        "nodes": nodes,
        "edges": edges,
    }
    out = inter / "skeleton.json"
    write_json(out, skeleton)
    print(f"[ua] extract 完成：{len(nodes)} 个节点，{len(edges)} 条边"
          f"（其中调用/继承 {call_edges} 条）；输出：{out}")
    return 0


# --------------------------------------------------------------------------
# Phase 3 — assemble（合并语义层 + 分层 + 导览 + 归一化）
# --------------------------------------------------------------------------

DEFAULT_LAYER_NAMES = {
    "api": "API / 接口层",
    "service": "业务服务层",
    "data": "数据层",
    "ui": "UI 层",
    "infra": "基础设施",
    "test": "测试",
    "utility": "工具层",
    "docs": "文档",
    "other": "其他",
}

LAYER_NEEDLES = {
    "api": {"api", "apis", "route", "routes", "controller", "controllers", "handler",
            "handlers", "endpoint", "endpoints", "http", "resolver", "resolvers"},
    "data": {"data", "db", "database", "model", "models", "entity", "entities",
             "repository", "repositories", "migration", "migrations", "schema",
             "schemas", "sql", "store", "storage"},
    "ui": {"ui", "component", "components", "view", "views", "page", "pages",
           "screen", "screens", "frontend", "web", "styles", "css"},
    "infra": {"infra", "infrastructure", "deploy", "deployment", "docker", "k8s",
              "kubernetes", "terraform", "helm", "charts", "ci", "cd", ".github",
              "config", "configs", "conf"},
    "test": {"test", "tests", "spec", "specs", "__tests__", "e2e", "fixture", "fixtures"},
    "utility": {"util", "utils", "lib", "libs", "helper", "helpers", "common",
                "shared", "tools"},
    "service": {"service", "services", "domain", "usecase", "usecases", "core",
                "business", "logic", "app"},
}

ENTRY_PATHS = (
    "src/index.ts", "src/index.tsx", "src/main.ts", "src/main.tsx", "src/App.tsx",
    "index.js", "index.ts", "app.py", "main.py", "manage.py", "__main__.py",
    "main.go", "cmd/main.go", "src/main.rs", "src/lib.rs", "Program.cs",
    "index.php", "config.ru",
)


ROOT_SEGMENTS = {"src", "lib", "app", "pkg", "internal", "packages", "apps", "source"}


def layer_for(rel_path: str, category: str) -> str:
    lowered = rel_path.lower()
    parts = [part for part in lowered.split("/")[:-1]]
    while parts and parts[0] in ROOT_SEGMENTS:
        parts.pop(0)
    segments = set(parts)
    stem = lowered.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    if category == "docs" or lowered.rsplit("/", 1)[-1].startswith("readme"):
        return "docs"
    for layer_id in ("api", "data", "ui", "infra", "test", "utility", "service"):
        needles = LAYER_NEEDLES[layer_id]
        if segments & needles or stem in needles:
            return layer_id
    return "infra" if category == "infra" else "other"


def apply_semantics(skeleton, semantic, warnings) -> list:
    """把 agent 写入的 semantic.json 叠加到骨架上。"""
    overrides = (semantic or {}).get("nodes") or {}
    nodes = []
    for original in skeleton.get("nodes", []):
        node = dict(original)
        patch = overrides.get(node["id"]) or {}
        summary = str(patch.get("summary") or node.get("summary") or "").strip()
        if not summary:
            warnings.append(f"节点 {node['id']} 缺少 summary")
            summary = f"{node.get('name', node['id'])}（{node.get('filePath', '')}）"
        node["summary"] = summary
        tags = patch.get("tags") or node.get("tags") or []
        node["tags"] = [str(tag) for tag in tags][:8] or ["untagged"]
        if patch.get("layer"):
            node["layer"] = str(patch["layer"])
        nodes.append(node)
    return nodes


def build_layers(nodes, semantic_layers, warnings) -> list:
    declared = {
        layer["id"]: layer
        for layer in (semantic_layers or [])
        if isinstance(layer, dict) and layer.get("id")
    }
    grouped = {}
    for node in nodes:
        if node["type"] not in FILE_LEVEL_TYPES:
            continue
        layer_id = node.get("layer") or layer_for(node.get("filePath", ""), node.get("fileCategory", ""))
        grouped.setdefault(layer_id, []).append(node["id"])
    layers = []
    for layer_id in sorted(grouped):
        meta = declared.get(layer_id, {})
        display = meta.get("name") or DEFAULT_LAYER_NAMES.get(layer_id, layer_id)
        layers.append({
            "id": layer_id,
            "name": display,
            "description": meta.get("description") or f"{display}：{len(grouped[layer_id])} 个文件",
            "nodeIds": sorted(grouped[layer_id]),
        })
    return layers


def build_tour(nodes, edges, limit: int = 8) -> list:
    """默认导览：概览 → 入口 → 按被依赖度排序。"""
    file_nodes = [node for node in nodes if node["type"] in FILE_LEVEL_TYPES]
    if not file_nodes:
        return []
    inbound = {}
    for edge in edges:
        inbound[edge["target"]] = inbound.get(edge["target"], 0) + 1
    used, steps = set(), []

    def add(title, description, node_ids):
        fresh = [node_id for node_id in node_ids if node_id not in used]
        if not fresh:
            return
        used.update(fresh)
        steps.append({
            "order": len(steps) + 1,
            "title": title,
            "description": description,
            "nodeIds": fresh,
        })

    readmes = [node for node in file_nodes if node["name"].lower().startswith("readme")]
    if readmes:
        best = readmes[0]
        add("项目概览", best.get("summary") or f"先读 {best['filePath']} 了解项目目的与架构。", [best["id"]])

    entry = next((node for node in file_nodes if node.get("filePath") in ENTRY_PATHS), None)
    if entry:
        add("应用入口", entry.get("summary") or f"从 {entry['filePath']} 进入，理解启动与装配过程。", [entry["id"]])

    ranked = sorted(
        (node for node in file_nodes if node["id"] not in used),
        key=lambda node: (-inbound.get(node["id"], 0), node.get("filePath", "")),
    )
    for node in ranked:
        if len(steps) >= limit:
            break
        add(node["name"], node.get("summary") or f"查看 {node['filePath']} 的职责与依赖。", [node["id"]])
    return steps


def normalize_graph(graph, warnings) -> dict:
    """把任意输入修正成上游 schema 认可的形状。"""
    nodes, seen = [], set()
    for node in graph.get("nodes", []):
        if not isinstance(node, dict) or not node.get("id") or not node.get("type"):
            warnings.append("丢弃了缺少 id/type 的节点")
            continue
        if node["id"] in seen:
            warnings.append(f"重复节点 {node['id']}")
            continue
        seen.add(node["id"])
        node.setdefault("name", node["id"].split(":")[-1])
        if not str(node.get("summary") or "").strip():
            node["summary"] = f"{node['name']}（{node.get('filePath', '')}）"
            warnings.append(f"节点 {node['id']} 缺少 summary，已用兜底文案")
        tags = [str(tag) for tag in (node.get("tags") or [])]
        node["tags"] = tags or ["untagged"]
        nodes.append(node)

    edges, seen_edges = [], set()
    for edge in graph.get("edges", []):
        if not isinstance(edge, dict):
            continue
        source, target = edge.get("source"), edge.get("target")
        if source not in seen or target not in seen:
            warnings.append(f"丢弃悬空边 {source} -> {target}")
            continue
        edge_type = edge.get("type") or "related"
        key = (source, target, edge_type)
        if key in seen_edges:
            continue
        seen_edges.add(key)
        edge["type"] = edge_type
        edge["weight"] = edge.get("weight") or EDGE_WEIGHTS.get(edge_type, 0.5)
        edges.append(edge)

    layers, assigned, auto_description = [], set(), set()
    for layer in graph.get("layers") or []:
        if not isinstance(layer, dict) or not layer.get("id"):
            continue
        keep = []
        for node_id in layer.get("nodeIds") or []:
            if node_id not in seen or node_id in assigned:
                continue
            assigned.add(node_id)
            keep.append(node_id)
        if not keep:
            continue
        display = layer.get("name") or DEFAULT_LAYER_NAMES.get(layer["id"], layer["id"])
        if not str(layer.get("description") or "").strip():
            auto_description.add(layer["id"])
        layers.append({
            "id": layer["id"],
            "name": display,
            "description": str(layer.get("description") or "").strip(),
            "nodeIds": keep,
        })

    for node in nodes:
        if node["type"] not in FILE_LEVEL_TYPES or node["id"] in assigned:
            continue
        layer_id = layer_for(node.get("filePath", ""), node.get("fileCategory", ""))
        target = next((layer for layer in layers if layer["id"] == layer_id), None)
        if target is None:
            target = {
                "id": layer_id,
                "name": DEFAULT_LAYER_NAMES.get(layer_id, layer_id),
                "description": "",
                "nodeIds": [],
            }
            layers.append(target)
            auto_description.add(layer_id)
        target["nodeIds"].append(node["id"])
        assigned.add(node["id"])

    for layer in layers:
        if layer["id"] in auto_description:
            layer["description"] = f"{layer['name']}：{len(layer['nodeIds'])} 个文件"

    tour = []
    for step in graph.get("tour") or []:
        if not isinstance(step, dict):
            continue
        node_ids = [node_id for node_id in (step.get("nodeIds") or []) if node_id in seen]
        if not node_ids:
            continue
        tour.append({
            "order": len(tour) + 1,
            "title": step.get("title") or f"第 {len(tour) + 1} 步",
            "description": step.get("description") or "",
            "nodeIds": node_ids,
        })

    return {**graph, "nodes": nodes, "edges": edges, "layers": layers, "tour": tour}


def load_semantics(inter: Path) -> dict:
    """合并 semantic*.json（支持主 agent 单文件或子 agent 分批多文件）。"""
    merged = {"nodes": {}, "layers": [], "tour": [], "project": {}}
    for path in sorted(inter.glob("semantic*.json")):
        data = load_json(path, {}) or {}
        if not isinstance(data, dict):
            continue
        merged["nodes"].update(data.get("nodes") or {})
        merged["layers"].extend(data.get("layers") or [])
        if data.get("tour") and not merged["tour"]:
            merged["tour"] = data["tour"]
        for key, value in (data.get("project") or {}).items():
            if value:
                merged["project"][key] = value
    return merged


def cmd_assemble(args) -> int:
    root = Path(args.root).resolve()
    inter = intermediate_dir(root)
    skeleton = load_json(inter / "skeleton.json")
    if not skeleton:
        print("[ua] 缺少 intermediate/skeleton.json，请先运行 extract", file=sys.stderr)
        return 2
    semantic = load_semantics(inter)
    if not semantic["nodes"]:
        print("[ua] 提示：未找到 semantic*.json，全部节点将使用兜底摘要", file=sys.stderr)
    warnings = []

    nodes = apply_semantics(skeleton, semantic, warnings)
    layers = build_layers(nodes, semantic.get("layers"), warnings)
    tour = semantic.get("tour")
    if not isinstance(tour, list) or not tour:
        tour = build_tour(nodes, skeleton.get("edges", []))

    project = dict(skeleton.get("project") or {})
    for key, value in (semantic.get("project") or {}).items():
        if value:
            project[key] = value
    project["analyzedAt"] = iso_now()
    project["gitCommitHash"] = git_commit(root)

    graph = normalize_graph({
        "version": GRAPH_VERSION,
        "project": project,
        "nodes": nodes,
        "edges": skeleton.get("edges", []),
        "layers": layers,
        "tour": tour,
    }, warnings)
    report = validate_graph(graph)

    write_json(data_dir(root) / "knowledge-graph.json", graph)
    write_json(data_dir(root) / "meta.json", {
        "lastAnalyzedAt": project["analyzedAt"],
        "gitCommitHash": project["gitCommitHash"],
        "version": GRAPH_VERSION,
        "analyzedFiles": len(skeleton.get("files") or []),
    })
    write_json(inter / "review.json", report)

    stats = report["stats"]
    print(f"[ua] assemble 完成：{stats['totalNodes']} 节点 / {stats['totalEdges']} 边"
          f" / {stats['totalLayers']} 层 / {stats['tourSteps']} 步导览")
    print(f"[ua] 输出：{data_dir(root) / 'knowledge-graph.json'}")
    for warning in warnings:
        print(f"[ua] 警告：{warning}", file=sys.stderr)
    for issue in report["issues"]:
        print(f"[ua] 问题：{issue}", file=sys.stderr)
    return 0 if not report["issues"] else 1


# --------------------------------------------------------------------------
# Phase 6 — 确定性校验（移植自上游 inline validator）
# --------------------------------------------------------------------------

def validate_graph(graph) -> dict:
    issues, warnings = [], []
    nodes = graph.get("nodes")
    edges = graph.get("edges")
    if not isinstance(nodes, list):
        issues.append("graph.nodes 缺失或不是数组")
        nodes = []
    if not isinstance(edges, list):
        issues.append("graph.edges 缺失或不是数组")
        edges = []

    node_ids, seen = set(), {}
    for index, node in enumerate(nodes):
        node_id = node.get("id")
        if not node_id:
            issues.append(f"Node[{index}] 缺少 id")
            continue
        for field in ("type", "name", "summary", "tags"):
            if not node.get(field):
                issues.append(f"Node[{index}] '{node_id}' 缺少 {field}")
        if node_id in seen:
            issues.append(f"重复节点 ID '{node_id}'（下标 {seen[node_id]} 与 {index}）")
        else:
            seen[node_id] = index
        node_ids.add(node_id)

    for index, edge in enumerate(edges):
        if edge.get("source") not in node_ids:
            issues.append(f"Edge[{index}] source '{edge.get('source')}' 不存在")
        if edge.get("target") not in node_ids:
            issues.append(f"Edge[{index}] target '{edge.get('target')}' 不存在")

    layers = graph.get("layers")
    if not isinstance(layers, list):
        if layers:
            warnings.append("graph.layers 不是数组")
        layers = []
    tour = graph.get("tour")
    if not isinstance(tour, list):
        if tour:
            warnings.append("graph.tour 不是数组")
        tour = []

    assigned = {}
    for layer in layers:
        for node_id in layer.get("nodeIds") or []:
            if node_id not in node_ids:
                issues.append(f"Layer '{layer.get('id')}' 引用了不存在的节点 '{node_id}'")
            if node_id in assigned:
                issues.append(f"节点 '{node_id}' 同时出现在多个层")
            assigned[node_id] = layer.get("id")

    for node in nodes:
        if node.get("type") in FILE_LEVEL_TYPES and node["id"] not in assigned:
            issues.append(f"文件节点 '{node['id']}' 未归属任何层")

    for index, step in enumerate(tour):
        for node_id in step.get("nodeIds") or []:
            if node_id not in node_ids:
                issues.append(f"Tour step[{index}] 引用了不存在的节点 '{node_id}'")

    connected = set()
    for edge in edges:
        connected.add(edge.get("source"))
        connected.add(edge.get("target"))
    for node in nodes:
        if node.get("id") and node["id"] not in connected:
            warnings.append(f"节点 '{node['id']}' 没有任何边（孤岛）")

    node_types, edge_types = {}, {}
    for node in nodes:
        node_type = node.get("type", "unknown")
        node_types[node_type] = node_types.get(node_type, 0) + 1
    for edge in edges:
        edge_type = edge.get("type", "unknown")
        edge_types[edge_type] = edge_types.get(edge_type, 0) + 1

    return {
        "issues": issues,
        "warnings": warnings,
        "stats": {
            "totalNodes": len(nodes),
            "totalEdges": len(edges),
            "totalLayers": len(layers),
            "tourSteps": len(tour),
            "nodeTypes": dict(sorted(node_types.items())),
            "edgeTypes": dict(sorted(edge_types.items())),
        },
    }


def cmd_validate(args) -> int:
    root = Path(args.root).resolve()
    path = Path(args.graph).resolve() if args.graph else data_dir(root) / "knowledge-graph.json"
    graph = load_json(path)
    if not graph:
        print(f"[ua] 找不到知识图：{path}", file=sys.stderr)
        return 2
    report = validate_graph(graph)
    write_json(intermediate_dir(root) / "review.json", report)
    stats = report["stats"]
    print(f"[ua] validate：{stats['totalNodes']} 节点 / {stats['totalEdges']} 边"
          f" / {stats['totalLayers']} 层 / {stats['tourSteps']} 步导览")
    print(f"[ua] 节点类型：{stats['nodeTypes']}")
    print(f"[ua] 边类型：{stats['edgeTypes']}")
    for warning in report["warnings"][:20]:
        print(f"[ua] 警告：{warning}", file=sys.stderr)
    for issue in report["issues"]:
        print(f"[ua] 问题：{issue}", file=sys.stderr)
    return 0 if not report["issues"] else 1


# --------------------------------------------------------------------------
# 单文件查看器渲染
# --------------------------------------------------------------------------

# 源码内嵌上限：单文件 320KB、总量 16MB。超过只保留路径，不做内联。
MAX_EMBED_FILE = 320 * 1024
MAX_EMBED_TOTAL = 16 * 1024 * 1024
BINARY_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".ico", ".svgz",
    ".pdf", ".zip", ".gz", ".tar", ".7z", ".woff", ".woff2", ".ttf", ".otf",
    ".eot", ".so", ".dll", ".exe", ".bin", ".pyc", ".class", ".jar", ".lock",
}


def collect_sources(graph: dict, root: Path) -> dict:
    """把节点引用到的源文件读进内存，供查看器内联展示。"""
    sources: dict[str, str] = {}
    total = 0
    for node in graph.get("nodes", []):
        rel = node.get("filePath")
        if not rel or rel in sources:
            continue
        path = root / rel
        try:
            if not path.is_file():
                continue
            info = path.stat()
            if info.st_size > MAX_EMBED_FILE:
                continue
            if path.suffix.lower() in BINARY_SUFFIXES:
                continue
            if total + info.st_size > MAX_EMBED_TOTAL:
                break
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if "\x00" in text[:2048]:
            continue
        sources[rel] = text
        total += len(text)
    return sources


def cmd_render(args) -> int:
    root = Path(args.root).resolve()
    graph_path = data_dir(root) / "knowledge-graph.json"
    graph = load_json(graph_path)
    if not graph:
        print(f"[ua] 找不到 {graph_path}，请先运行 assemble", file=sys.stderr)
        return 2
    template_path = Path(__file__).resolve().parent.parent / "assets" / "viewer.html"
    if not template_path.is_file():
        print(f"[ua] 缺少查看器模板：{template_path}", file=sys.stderr)
        return 2
    payload = json.dumps(graph, ensure_ascii=False).replace("</", "<\\/")
    # 节点里的 filePath 是相对路径，必须把绝对根目录注进去，源码跳转才能用
    root_literal = json.dumps(str(root).replace("\\", "/"), ensure_ascii=False)
    sources = collect_sources(graph, root)
    sources_literal = json.dumps(sources, ensure_ascii=False).replace("</", "<\\/")
    # 有 diff.json 就注入改动叠加层，页面据此提供「影响面」入口
    diff_overlay = load_json(data_dir(root) / "diff.json", None)
    diff_literal = json.dumps(diff_overlay, ensure_ascii=False).replace("</", "<\\/")
    # domain.json 是可选的领域层（agent 在 §7.4 写），没有就由查看器按分层兜底
    domains = load_json(data_dir(root) / "domain.json", None)
    domains_literal = json.dumps(domains, ensure_ascii=False).replace("</", "<\\/")
    html = (read_text(template_path)
            .replace("/*__UA_GRAPH__*/null", payload)
            .replace('/*__UA_ROOT__*/""', root_literal)
            .replace("/*__UA_SOURCES__*/null", sources_literal)
            .replace("/*__UA_DIFF__*/null", diff_literal)
            .replace("/*__UA_DOMAINS__*/null", domains_literal))
    out = Path(args.out).resolve() if args.out else data_dir(root) / "dashboard.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"[ua] 3D 查看器已生成：{out}")
    print(f"[ua] 已内嵌 {len(sources)} 个源文件（点击节点直接看实现）")
    if domains:
        print(f"[ua] 领域视图：{len(domains.get('domains', []))} 个域（来自 domain.json）")
    return 0


# --------------------------------------------------------------------------
# 改动影响面：git 工作区 → 图节点
# --------------------------------------------------------------------------

def git_changed_files(root: Path, base: str) -> set[str]:
    """已跟踪的改动 + 暂存区 + 未跟踪文件，全部转成 posix 相对路径。"""
    commands = [
        ["git", "-C", str(root), "diff", "--name-only", "--relative", base],
        ["git", "-C", str(root), "diff", "--name-only", "--relative", "--cached"],
        ["git", "-C", str(root), "ls-files", "--others", "--exclude-standard"],
    ]
    files: set[str] = set()
    for command in commands:
        try:
            result = subprocess.run(command, capture_output=True, text=True,
                                    timeout=30, check=False)
        except (OSError, subprocess.SubprocessError):
            continue
        if result.returncode != 0:
            continue
        for line in result.stdout.splitlines():
            rel = line.strip().replace("\\", "/")
            if rel:
                files.add(rel)
    return files


def cmd_diff(args) -> int:
    root = Path(args.root).resolve()
    graph = load_json(data_dir(root) / "knowledge-graph.json")
    if not graph:
        print(f"[ua] 找不到知识图谱，请先运行 assemble", file=sys.stderr)
        return 2
    try:
        probe = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--is-inside-work-tree"],
            capture_output=True, text=True, timeout=20, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        probe = None
    if not probe or probe.returncode != 0:
        print(f"[ua] {root} 不是 git 仓库，无法计算改动", file=sys.stderr)
        return 1

    files = git_changed_files(root, args.base)
    # .ua/（或 .understand-anything/）是本工具自己的产物，不该算进改动
    try:
        scratch = data_dir(root).relative_to(root).as_posix().rstrip("/") + "/"
    except ValueError:
        scratch = ""
    if scratch:
        files = {rel for rel in files if not rel.startswith(scratch)}
    norm = lambda s: (s or "").replace("\\", "/")
    node_ids = [node["id"] for node in graph.get("nodes", []) if norm(node.get("filePath")) in files]
    # changed / affected 是查看器唯一读取的两个字段（文件路径口径）：
    # changed = 本次改动的文件；affected = 与改动节点有边相连的文件（上游/下游，不含自身）
    changed = sorted(files)
    by_id = {node["id"]: node for node in graph.get("nodes", [])}
    node_set = set(node_ids)
    affected = set()
    for edge in graph.get("edges", []):
        source, target = edge.get("source"), edge.get("target")
        if source in node_set or target in node_set:
            for other in (source, target):
                if other in node_set:
                    continue
                path = norm((by_id.get(other) or {}).get("filePath"))
                if path and path not in files:
                    affected.add(path)
    payload = {
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "base": args.base,
        "changed": changed,
        "affected": sorted(affected),
        "files": changed,
        "nodeIds": node_ids,
    }
    out = data_dir(root) / "diff.json"
    write_json(out, payload)
    if not files:
        print("[ua] 工作区干净：没有未提交改动")
    else:
        print(f"[ua] 改动 {len(files)} 个文件 · 命中 {len(node_ids)} 个节点 → {out}")
    print('[ua] 重新运行 render 后，页面顶部会出现「影响面」入口')
    return 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

# --------------------------------------------------------------------------
# 渐进查询：AI 先读图，再按需读源码（每次只打印几十行，避免整库进上下文）
# --------------------------------------------------------------------------

def _query_graph(args):
    root = Path(args.root).resolve()
    path = Path(args.graph).resolve() if args.graph else data_dir(root) / "knowledge-graph.json"
    if not path.is_file():
        raise SystemExit(f"没有找到知识图：{path}\n先运行：ua.py extract {root} && ua.py assemble {root}")
    graph = json.loads(read_text(path))
    return root, graph, path


def _layer_index(graph) -> dict:
    idx = {}
    for layer in graph.get("layers") or []:
        for node_id in layer.get("nodeIds") or []:
            idx[node_id] = layer.get("id") or "?"
    return idx


def _root_name(path: Path) -> str:
    return path.parent.parent.name if path.parent.name in (".ua", ".understand-anything") else path.stem


def _short(node_id: str, graph, limit: int = 58) -> str:
    node = graph["byId"].get(node_id)
    if not node:
        return node_id
    name = node.get("name") or node_id
    # 同名符号（多个文件都有 main/index）必须带出处，否则「谁调用了它」看不出是谁
    if node.get("type") in ("function", "class") and node.get("filePath"):
        counts = graph.get("_nameCount")
        if counts is None:
            counts = {}
            for item in graph["byId"].values():
                if item.get("type") in ("function", "class"):
                    key = item.get("name")
                    counts[key] = counts.get(key, 0) + 1
            graph["_nameCount"] = counts
        if counts.get(name, 0) > 1:
            name = f"{name} @{node['filePath']}"
    return name if len(name) <= limit else name[: limit - 1] + "…"


def _resolve(graph, needle: str):
    """接受完整 id，或唯一子串（含文件名/符号名），返回 id 或候选列表。"""
    by_id = graph["byId"]
    if needle in by_id:
        return needle, []
    low = needle.lower().replace("\\", "/")
    hits = [i for i in by_id if low in i.lower()]
    if not hits:
        hits = [i for i, n in by_id.items()
                if low in str(n.get("name") or "").lower() or low in str(n.get("filePath") or "").lower()]
    if len(hits) == 1:
        return hits[0], []
    # 路径优先落到文件节点：show scripts/foo.py 不该被文件里的函数淹没
    pref = f"file:{low}"
    if pref in hits:
        return pref, []
    hits.sort(key=len)
    return None, hits


def _fmt_node(node) -> str:
    bits = [node.get("type") or "?"]
    if node.get("line"):
        bits.append(f"L{node['line']}")
    if node.get("complexity"):
        bits.append(f"complexity={node['complexity']}")
    if node.get("sizeLines"):
        bits.append(f"{node['sizeLines']}L")
    return " · ".join(bits)


def cmd_query(args) -> int:
    _root, graph, path = _query_graph(args)
    graph["byId"] = {n["id"]: n for n in graph.get("nodes") or []}
    nodes, edges = graph["nodes"], graph.get("edges") or []
    layer_of = _layer_index(graph)
    what = args.what

    files = {}
    for n in nodes:
        fp = n.get("filePath")
        if fp:
            files.setdefault(fp, []).append(n)

    if what == "stats":
        project = graph.get("project") or {}
        types = {}
        for n in nodes:
            types[n.get("type") or "?"] = types.get(n.get("type") or "?", 0) + 1
        lay = {}
        for fp, ns in files.items():
            lid = layer_of.get("file:" + fp) or layer_of.get(ns[0]["id"]) or "?"
            lay[lid] = lay.get(lid, 0) + 1
        deg = {i: [0, 0] for i in graph["byId"]}
        for e in edges:
            if e["source"] in deg:
                deg[e["source"]][1] += 1
            if e["target"] in deg:
                deg[e["target"]][0] += 1
        hubs = sorted(deg.items(), key=lambda kv: kv[1][0] + kv[1][1], reverse=True)[:6]
        print(f"project  {project.get('name') or _root_name(path)}")
        print(f"files    {len(files)}  ·  nodes {len(nodes)}  ·  edges {len(edges)}"
              f"  ·  layers {len(graph.get('layers') or [])}  ·  tour {len(graph.get('tour') or [])}")
        print("layers   " + " | ".join(f"{k} {v}" for k, v in sorted(lay.items(), key=lambda kv: -kv[1])))
        print("types    " + " | ".join(f"{k} {v}" for k, v in sorted(types.items(), key=lambda kv: -kv[1])))
        print("hubs     " + " | ".join(f"{_short(i, graph, 44)} in{d[0]}/out{d[1]}" for i, d in hubs))
        # 图龄与新鲜度：先回答「这份图还能不能直接用」，再决定要不要重跑流水线
        meta = {}
        try:
            meta = json.loads(read_text(path.parent / "meta.json"))
        except (OSError, ValueError):
            pass
        at = str(meta.get("lastAnalyzedAt") or "").replace("T", " ")[:16]
        old = str(meta.get("gitCommitHash") or "")[:8]
        head = git_commit(_root)[:8]
        if not old:
            fresh = "非 git 仓库 / 未记录 commit"
        elif head and old != head:
            fresh = f"工作区已到 {head}，图可能过期（ua.py diff 或重跑 extract/assemble）"
        else:
            fresh = "与工作区一致"
        print(f"graph    {at or '未知时间'} · commit {old or '-'} · {meta.get('analyzedFiles') or '?'} 文件 · {fresh}")
        print("next     ua.py query ls --root <项目>  →  query show <id>  →  只读需要的源码行")
        return 0

    if what == "ls":
        rows = []
        for fp, ns in files.items():
            lid = layer_of.get("file:" + fp) or layer_of.get(ns[0]["id"]) or "?"
            if args.layer and args.layer != lid:
                continue
            if args.path and not fp.startswith(args.path.replace("\\", "/")):
                continue
            fn = sum(1 for n in ns if n.get("type") == "function")
            cls = sum(1 for n in ns if n.get("type") == "class")
            node = graph["byId"].get("file:" + fp) or {}
            ins = sum(1 for e in edges if e["target"] == "file:" + fp)
            outs = sum(1 for e in edges if e["source"] == "file:" + fp)
            rows.append((lid, fp, node.get("sizeLines") or 0, fn, cls, ins, outs))
        rows.sort(key=lambda r: (r[0], r[1]))
        total = len(rows)
        rows = rows[: max(1, args.limit)]
        last = None
        for lid, fp, lines, fn, cls, ins, outs in rows:
            if lid != last:
                print(f"[{lid}]")
                last = lid
            size = f"{lines}L" if lines else "—"
            print(f"  {fp:<52} {size:>6} fn={fn} cls={cls} in={ins} out={outs}")
        print(f"-- {len(rows)}/{total} files（--limit 可调，--layer/--path 可筛）")
        return 0

    if what == "outline":
        target = (args.target or "").replace("\\", "/")
        match = [fp for fp in files if fp == target]
        if not match:
            match = [fp for fp in files if target.lower() in fp.lower()]
        if len(match) != 1:
            print("需要唯一的文件路径，候选：" if match else "没有这个文件：")
            for fp in match[:20]:
                print("  " + fp)
            return 1
        fp = match[0]
        syms = [n for n in files[fp] if n.get("type") in ("function", "class", "config", "document")]
        syms.sort(key=lambda n: (n.get("line") or 0))
        node = graph["byId"].get("file:" + fp) or {}
        print(f"{fp}  ({node.get('sizeLines') or 0}L, symbols {len(syms)})")
        for n in syms:
            print(f"  L{str(n.get('line') or '?'):<5} {str(n.get('type')):<9} {n.get('name')}")
        return 0

    if what == "show":
        target = args.target or ""
        nid, cand = _resolve(graph, target)
        if not nid:
            print("需要更精确的名字，候选：" if cand else f"没有节点：{target}")
            for c in cand[:20]:
                print(f"  {c}  ({_fmt_node(graph['byId'][c])})")
            return 1
        node = graph["byId"][nid]
        print(f"{nid}\n{_fmt_node(node)}")
        if node.get("filePath"):
            print(f"file     {node['filePath']}")
        if node.get("summary"):
            print(f"summary  {node['summary']}")
        if node.get("tags"):
            print("tags     " + ", ".join(map(str, node["tags"])))
        ins = [e for e in edges if e["target"] == nid]
        outs = [e for e in edges if e["source"] == nid]
        for label, group in (("in ", ins), ("out", outs)):
            if not group:
                continue
            print(f"{label}    {len(group)} edges")
            for e in group[: args.limit]:
                other = e["source"] if label == "in " else e["target"]
                arrow = "<-" if label == "in " else "->"
                print(f"  {str(e.get('type')):<14} {arrow} {_short(other, graph)}")
            if len(group) > args.limit:
                print(f"  … {len(group) - args.limit} more")
        return 0

    if what in ("deps", "impact"):
        nid, cand = _resolve(graph, args.target or "")
        if not nid:
            print("需要更精确的名字，候选：" if cand else "没有节点")
            for c in cand[:20]:
                print("  " + c)
            return 1
        if what == "deps":
            rels = ("imports", "imports_from", "requires", "depends_on", "references",
                    "calls", "inherits", "implements")
            group = [e for e in edges if e.get("type") in rels and nid in (e["source"], e["target"])]
            print(f"{nid}  ({len(group)} relation edges)")
            for e in group:
                if e["source"] == nid:
                    print(f"  -> {_short(e['target'], graph)}   [{e.get('type')}]")
                else:
                    print(f"  <- {_short(e['source'], graph)}   [{e.get('type')}]")
            return 0
        # impact：反向可达（谁会被我影响），按层展开并汇总到文件级——改这个文件要连带看哪些文件
        depth = max(1, int(args.depth))
        seen = {nid}
        frontier = [nid]
        seen_files = set()
        for d in range(1, depth + 1):
            nxt = []
            for cur in frontier:
                for e in edges:
                    if e["target"] == cur and e["source"] not in seen:
                        seen.add(e["source"])
                        nxt.append(e["source"])
            if not nxt:
                break
            leaves = sorted({graph["byId"][i].get("filePath") or i for i in nxt})
            print(f"depth {d}: {len(nxt)} nodes / {len(leaves)} files")
            for fp in leaves[: args.limit]:
                if fp in seen_files:
                    continue
                seen_files.add(fp)
                print(f"  {fp}")
            if len(leaves) > args.limit:
                print(f"  … {len(leaves) - args.limit} more")
            frontier = nxt
        print(f"-- affected {len(seen) - 1} nodes / {len(seen_files)} files (depth<={depth})")
        return 0

    if what == "tour":
        for step in graph.get("tour") or []:
            names = ", ".join(_short(i, graph, 30) for i in (step.get("nodeIds") or [])[:6])
            print(f"{step.get('order')}. {step.get('title')}  [{len(step.get('nodeIds') or [])}] {names}")
        return 0

    if what == "search":
        q = (args.target or "").lower()
        hits = [n for n in nodes if q and (q in n["id"].lower() or q in str(n.get("summary") or "").lower())]
        print(f"{len(hits)} matches for {q!r}")
        for n in hits[: args.limit]:
            print(f"  {n['id']}")
        return 0

    raise SystemExit(f"未知查询：{what}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ua",
        description="Understand Anything — 把代码库变成可交互知识图（零依赖）",
    )
    parser.add_argument("--version", action="version", version=f"ua {VERSION}")
    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="扫描文件、识别语言框架、解析 importMap、切分批次")
    scan.add_argument("root", nargs="?", default=".")
    scan.add_argument("--exclude", action="append", default=[],
                      help="额外排除模式，逗号分隔（优先级最高）")
    scan.set_defaults(func=cmd_scan)

    extract = sub.add_parser("extract", help="提取顶层符号，产出确定性骨架图")
    extract.add_argument("root", nargs="?", default=".")
    extract.set_defaults(func=cmd_extract)

    assemble = sub.add_parser("assemble", help="合并语义层，生成 knowledge-graph.json")
    assemble.add_argument("root", nargs="?", default=".")
    assemble.set_defaults(func=cmd_assemble)

    validate = sub.add_parser("validate", help="校验图完整性并输出 review.json")
    validate.add_argument("root", nargs="?", default=".")
    validate.add_argument("--graph", help="指定图文件路径（默认用数据目录里的）")
    validate.set_defaults(func=cmd_validate)

    render = sub.add_parser("render", help="生成单文件 HTML 查看器")
    render.add_argument("root", nargs="?", default=".")
    render.add_argument("--out", help="输出路径（默认 .ua/dashboard.html）")
    render.set_defaults(func=cmd_render)

    diff = sub.add_parser("diff", help="对比 git 工作区改动，产出 diff.json 供影响面分析")
    diff.add_argument("root", nargs="?", default=".")
    diff.add_argument("--base", default="HEAD", help="对比基准（默认 HEAD）")
    diff.set_defaults(func=cmd_diff)

    query = sub.add_parser("query", help="渐进查询知识图（stats/ls/outline/show/deps/impact/tour/search）")
    query.add_argument("what", choices=["stats", "ls", "outline", "show", "deps", "impact", "tour", "search"])
    query.add_argument("target", nargs="?", default="", help="文件路径 / 节点 id / 关键子串")
    query.add_argument("--root", default=".", help="项目根目录（默认当前目录）")
    query.add_argument("--graph", help="指定 knowledge-graph.json 路径")
    query.add_argument("--layer", help="ls 只看某一层")
    query.add_argument("--path", help="ls 只看某个目录前缀")
    query.add_argument("--depth", type=int, default=2, help="impact 反向扩散深度（默认 2）")
    query.add_argument("--limit", type=int, default=12, help="每个列表最多打印多少行（默认 12）")
    query.set_defaults(func=cmd_query)

    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
