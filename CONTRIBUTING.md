# Contributing

[中文](#中文) · [English](#english)

---

## 中文

感谢你愿意贡献。这个项目很小，规则也只有几条。

### 环境

| 依赖 | 用途 |
|---|---|
| Python 3.9+ | 流水线、查询、渲染（**不允许引入第三方库**） |
| Node.js 18+ | 查看器逻辑测试与 CDP 验收 |
| Edge / Chrome | 仅 `tests/*_check.mjs` 需要 |

### 提交前自检

```bash
python scripts/check.py        # 模板一致性 + 流水线 + 查看器逻辑
# 或分开跑
python skills/understand-anything/scripts/build_viewer.py --check
python skills/understand-anything/tests/test_pipeline.py
node   skills/understand-anything/tests/test_viewer.mjs
```

装了 `make` 的话 `make check` 等价。浏览器验收测试（`domain_frame_check` / `lod_check` / `sphere_physics_check`）需要本机有浏览器，CI 不跑，本地改到相关视图时请手动跑一遍。

### 仓库约定

- **零依赖**：`scripts/ua.py` 只用标准库；查看器不引入框架、不联网。
- **中文注释 + 英文标识符**：注释、文档用中文；变量、函数、CSS 变量用英文。
- **只读分析**：除 `<PROJECT>/.ua/` 外不写被分析项目。
- **原子写**：任何产物先写临时文件再替换，失败保留旧图。
- **改查看器必须走分片**：只改 `assets/viewer.src/*.part`，然后 `python scripts/build_viewer.py`；`--check` 会拦住忘记拼接的提交。
- 不要提交 `demo/deerflow.html`（26MB 生成物，已在 `.gitignore`）、探针 profile、`__pycache__`。

### 常见贡献路径

| 想做什么 | 从哪下手 |
|---|---|
| 支持新语言 | `ua.py` 的扩展名/符号正则 + `tests/fixtures/demo/` 加样例 |
| 新增边类型 | `extract` 产出 → `assemble` 权重表 → 查看器 `EDGE_STYLE` → `query` 过滤 |
| 新增视图 | `D.xxxLayout()` + `drawXxx()` + 命中测试 + 顶栏 `viewSeg` |
| 新增 `query` 子命令 | `cmd_query` 加分支，输出保持一行一条 |
| 文档 | `docs/`（中文）与 `docs/en/`（英文）内容要同步 |

### 提交信息

用 Conventional Commits，描述可以是中文：

```
feat: 领域图支持拖拽缩放手柄
fix: 大图节点在 2200 节点以上不绘制
docs: 补充 dashboard 深链参数
test: 增加 LOD 验收探针
```

### PR 流程

1. Fork 或新建分支（`feat/xxx`、`fix/xxx`）。
2. 改代码 + 补测试/文档。
3. `python scripts/check.py` 全绿。
4. 提 PR，填写模板里的「改了什么 / 为什么 / 怎么验证」。
5. 涉及查看器的改动请附截图（`demo/preview/` 下的对比图即可）。

---

## English

Thanks for contributing. The project is small and the rules are short.

### Environment

| Dependency | Purpose |
|---|---|
| Python 3.9+ | Pipeline, query, render (**no third-party libraries allowed**) |
| Node.js 18+ | Viewer logic tests and CDP acceptance |
| Edge / Chrome | Only for `tests/*_check.mjs` |

### Before you commit

```bash
python scripts/check.py        # template sync + pipeline + viewer logic
# or individually
python skills/understand-anything/scripts/build_viewer.py --check
python skills/understand-anything/tests/test_pipeline.py
node   skills/understand-anything/tests/test_viewer.mjs
```

`make check` is equivalent if you have `make`. The browser acceptance tests (`domain_frame_check`, `lod_check`, `sphere_physics_check`) need a local browser, are not run in CI, and should be run locally when you touch the relevant views.

### Repository conventions

- **Zero dependencies**: `scripts/ua.py` uses the standard library only; the viewer has no framework and no network access.
- **Chinese comments, English identifiers**; docs exist in both Chinese and English and must stay in sync.
- **Read-only analysis**: nothing outside `<PROJECT>/.ua/` is written.
- **Atomic writes**: artifacts are written to a temp file and swapped; failures keep the previous graph.
- **Viewer changes go through parts**: edit `assets/viewer.src/*.part`, then run `python scripts/build_viewer.py`; `--check` blocks commits that forgot to rebuild.
- Do not commit `demo/deerflow.html` (26MB generated file, already ignored), probe profiles or `__pycache__`.

### Common contribution paths

| Goal | Start here |
|---|---|
| New language support | Extension/symbol regexes in `ua.py` + samples in `tests/fixtures/demo/` |
| New edge type | `extract` emission → `assemble` weights → viewer `EDGE_STYLE` → `query` filtering |
| New view | `D.xxxLayout()` + `drawXxx()` + hit test + top-bar `viewSeg` |
| New `query` subcommand | Add a branch in `cmd_query`; keep output one line per row |
| Docs | `docs/` (Chinese) and `docs/en/` (English) must match |

### Commit messages

Conventional Commits; Chinese descriptions are fine:

```
feat: add resize handles to the domain view
fix: large-graph nodes were not painted above 2200 nodes
docs: document dashboard deep-link parameters
test: add LOD acceptance probe
```

### PR flow

1. Fork or create a branch (`feat/xxx`, `fix/xxx`).
2. Change code, add tests and docs.
3. `python scripts/check.py` must pass.
4. Open a PR and fill in "what / why / how verified".
5. Viewer changes should include screenshots (before/after under `demo/preview/` is fine).
