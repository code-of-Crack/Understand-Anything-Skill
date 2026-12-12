# Understand Anything Skill

**中文** · [English](README.en.md)

[![CI](https://github.com/code-of-Crack/Understand-Anything-Skill/actions/workflows/ci.yml/badge.svg)](https://github.com/code-of-Crack/Understand-Anything-Skill/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776ab.svg)](docs/install.md)
[![Dependencies: 0](https://img.shields.io/badge/dependencies-0-brightgreen.svg)](docs/architecture.md)

> 把任意代码库变成**可交互的三维知识星云**：节点 = 文件 / 函数 / 类 / 配置 / 服务，边 = `contains` / `imports` / `calls`。
> 零依赖 Python 流水线 + 离线单文件查看器；AI 先读图、再读源码，把「翻目录猜结构」的 token 省下来。

![结构图：8854 节点 / 34255 边的 DeerFlow](skills/understand-anything/demo/preview/deerflow-structural.png)

上图是 8854 节点、34255 边的真实仓库。节点多时关系边默认隐藏，点选节点或开「路径追踪」才展开——**先看清结构，再按需看关系**。

## 文档

| 文档 | 内容 |
|---|---|
| [安装：任意可加载 skill 的 Agent](docs/install.md) | Claude Code / DeepSeek Harness / Cursor / Copilot / Gemini CLI / Codex / Windsurf / Cline；验证、升级、卸载 |
| [使用：从源码到知识图](docs/usage.md) | 五步流水线、`semantic.json` 契约、`query` 八个子命令、产物与排错 |
| [dashboard.html 使用教程](docs/dashboard.md) | 三视图操作、搜索、筛选、路径、导出、导览、快捷键、深链、移动端 |
| [架构说明](docs/architecture.md) | 流水线契约、查看器内部结构、测试策略、扩展点 |

英文文档见 [`README.en.md`](README.en.md) 与 [`docs/en/`](docs/en/README.md)，两份内容保持同步。

## 仓库布局

```
.
├── README.md / README.en.md  # 中文 / English readme
├── LICENSE
├── CONTRIBUTING.md           # 贡献指南（中英双语）
├── CODE_OF_CONDUCT.md        # 行为准则
├── SECURITY.md               # 安全策略与威胁模型
├── SUPPORT.md                # 提问与支持
├── CHANGELOG.md              # 版本记录
├── .editorconfig / .gitignore / .gitattributes
├── .github/                  # CI、Issue / PR 模板、CODEOWNERS
├── Makefile                  # make check / test / render（Windows 可直接用 python scripts/check.py）
├── scripts/                  # 仓库级自检：check.py、check_links.py
├── docs/                     # 安装 / 使用 / 查看器 / 架构，含 docs/en/
└── skills/
    └── understand-anything/  # ← Skill 本体，整目录可拷进 Agent 的 skills 目录
        ├── SKILL.md
        ├── scripts/
        ├── assets/
        ├── tests/
        └── demo/
```

仓库根只放仓库级文件；**skill 本体集中在 `skills/understand-anything/`**，方便整体拷贝、软链或作为子模块挂到任意 Agent 的 skills 目录。

## 快速开始

**1）安装到你的 Agent**（任选其一，详见 [docs/install.md](docs/install.md)）：

```bash
# Claude Code
cp -r skills/understand-anything ~/.claude/skills/

# DeepSeek Harness（Windows）
Copy-Item -Recurse skills\understand-anything "$env:DSH_HOME\skills\"
```

**2）说一句话**：

> 用 understand-anything 分析这个项目，生成 3D 知识图

Agent 会按 [`SKILL.md`](skills/understand-anything/SKILL.md) 走完整流水线。

**3）或者直接跑 CLI**（不需要 skill 宿主）：

```bash
SKILL=skills/understand-anything
python $SKILL/scripts/ua.py scan     <PROJECT>
python $SKILL/scripts/ua.py extract  <PROJECT>
python $SKILL/scripts/ua.py assemble <PROJECT>   # 中间可写 semantic.json 补摘要
python $SKILL/scripts/ua.py render   <PROJECT>
# 双击 <PROJECT>/.ua/dashboard.html
```

环境要求：Python 3.9+，**零第三方依赖**；Node 18+ 仅用于测试。

## 它能做什么

| 能力 | 说明 |
|---|---|
| 3D 结构图 | 分层球壳 + 力导向布局，文件/符号/配置按层着色；拖拽旋转、滚轮缩放、点击查看详情 |
| 领域图 | 层泳道 → 文件夹框 → 文件卡三级下钻；框体随内容伸缩，模块间调用聚合显示 |
| 知识图 | 社区检测后聚成球体，可拖球、球内粒子带惯性碰撞与回弹 |
| 调用关系 | `calls` 边回答「谁调用/实例化了它」，详情、追踪、影响面、`query` 全部可用 |
| 影响面 | 改一个文件/函数，反向扩散列出受影响的文件与层 |
| 渐进读图 | `query stats → ls → outline → show → deps/impact`，一次看懂结构约 3k token（整读 JSON 是 16 万字符） |
| 大图可用 | 8854 节点 / 34255 边：结构图节点清晰、关系边按需展开 |

![领域图：层 → 文件夹（模块级调用）](skills/understand-anything/demo/preview/deerflow-domain.png)

![领域图展开：文件卡与跨模块调用](skills/understand-anything/demo/preview/deerflow-domain-expanded.png)

![知识图：社区球体 + 粒子物理](skills/understand-anything/demo/preview/deerflow-knowledge.png)

## 参考与致谢

本项目是 **[Egonex-AI/Understand-Anything](https://github.com/Egonex-AI/Understand-Anything)** 的独立重实现与 Skill 封装。灵感、数据契约与三视图的产品设计来自该开源项目（MIT License），在此向作者与贡献者致谢。

| 沿用上游 | 本仓库独立实现 |
|---|---|
| 13 种节点类型、26 种边类型与权重表、`knowledge-graph.json` / `semantic.json` 的字段命名与 ID 约定 | 零依赖 `ua.py` 流水线：`scan → extract → assemble → validate → render`，纯标准库 |
| 「结构图 / 领域图 / 知识图」三视图，以及 Persona 三档（概览 / 学习 / 深入）的概念 | Canvas 2D 手写透视投影查看器（非 WebGL、非 React），单文件离线可开 |
| 影响面（Diff Impact）、导览（Tour）、语义摘要的用法 | `calls / inherits / implements` 确定性抽取与反向调用查询 |
| 上游 9 个斜杠命令覆盖的场景 | `ua.py query` 渐进读图（stats / ls / outline / show / deps / impact / tour / search） |
| — | 领域图三级框体自适应、球体粒子惯性、大图 LOD、路径查找、加权搜索、CDP 验收测试 |

- 上游项目地址：<https://github.com/Egonex-AI/Understand-Anything>（MIT）
- 本仓库没有复制上游源码；契约有出入时以 [`SKILL.md`](skills/understand-anything/SKILL.md) 为准。
- 数据格式保持上游兼容，产出的图可以直接喂给上游 viewer / MCP server。

## 演示

- [`skills/understand-anything/demo/dashboard.html`](skills/understand-anything/demo/dashboard.html)：205 节点 / 457 边的示例查看器，双击即开。
- 26MB 的 8854 节点大图演示 `demo/deerflow.html` 未入库（`.gitignore` 已排除，可再生成）：

```bash
python skills/understand-anything/scripts/ua.py render <一个大项目> \
  --out skills/understand-anything/demo/deerflow.html
```

## 项目结构

```
.
├── .github/
│   ├── workflows/ci.yml      # Python 3.9/3.12 × Ubuntu/Windows 矩阵 + 文档链接检查
│   ├── ISSUE_TEMPLATE/       # bug / feature 表单
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── CODEOWNERS
├── scripts/
│   ├── check.py              # 一键自检：模板一致性 + 流水线 + 查看器逻辑
│   └── check_links.py        # Markdown 相对链接检查
├── docs/
│   ├── README.md            # 文档索引
│   ├── install.md           # 安装（任意 Agent）
│   ├── usage.md             # 流水线与 query
│   ├── dashboard.md         # 查看器教程
│   ├── architecture.md      # 架构与扩展点
│   └── en/                  # 英文版
└── skills/
    └── understand-anything/
        ├── SKILL.md                 # 给 Agent 的完整操作手册（契约 / 流水线 / 渲染 / 测试）
        ├── scripts/
        │   ├── ua.py                # 单文件流水线：scan/extract/assemble/validate/render/diff/query
        │   └── build_viewer.py      # 将 assets/viewer.src/*.part 拼成 assets/viewer.html
        ├── assets/
        │   ├── viewer.src/*.part    # 查看器源码（按模块拆分）
        │   └── viewer.html          # 拼接产物（渲染时内嵌进 dashboard.html）
        ├── tests/
        │   ├── test_pipeline.py     # 7 个流水线用例（含调用关系、渐进查询）
        │   ├── test_viewer.mjs      # 查看器逻辑（投影 / 领域 / 影响面 / 物理 / 搜索）
        │   ├── *_check.mjs          # CDP 验收：交互 / 框体 / 避让 / 球体物理 / LOD
        │   └── fixtures/demo/       # 多语言测试仓库（TS / Python / Go / Markdown / JSON）
        └── demo/
            ├── dashboard.html       # 示例查看器
            └── preview/*.png        # 视图截图
```

## 测试

```bash
python scripts/check.py                                           # 一键：模板 + 流水线 + 查看器
python scripts/check_links.py                                     # 文档相对链接
# 或分开跑
python skills/understand-anything/tests/test_pipeline.py          # 流水线 7 用例
node   skills/understand-anything/tests/test_viewer.mjs           # 查看器逻辑
python skills/understand-anything/scripts/build_viewer.py --check # 模板与分片是否一致

# 浏览器端验收（需要 Edge/Chrome；会自建 headless profile，用完退出）
node skills/understand-anything/tests/domain_frame_check.mjs
node skills/understand-anything/tests/lod_check.mjs               # 大图 demo 不在仓库时自动 skip
node skills/understand-anything/tests/sphere_physics_check.mjs
```

CI 在 Ubuntu / Windows × Python 3.9 / 3.12 上跑前两步，并独立检查文档链接。

## 性能参考

| 规模 | 结构图单帧 | 知识图单帧 | 领域图单帧 |
|---|---|---|---|
| 205 节点 / 457 边 | 2ms | 2ms | <1ms |
| 8854 节点 / 34255 边 | 27–40ms（关系边默认隐藏） | 36–46ms | 4ms |

## 参与贡献

| 想做什么 | 看这里 |
|---|---|
| 报告 bug / 提需求 | 用 [Issue 模板](.github/ISSUE_TEMPLATE/bug_report.yml)，附上环境与 `query stats` 前两行 |
| 提 PR | [CONTRIBUTING.md](CONTRIBUTING.md)：环境、约定、`python scripts/check.py`、提交信息规范 |
| 讨论用法与想法 | [GitHub Discussions](https://github.com/code-of-Crack/Understand-Anything-Skill/discussions) |
| 报告安全问题 | [SECURITY.md](SECURITY.md)（走私密渠道，别开公开 Issue） |
| 提问前先自查 | [SUPPORT.md](SUPPORT.md) 与 `docs/` |

改动涉及查看器时，请一并附上前后截图；文档改动需要中英两份同步。

## 许可

本仓库以 [MIT License](LICENSE) 发布（Copyright © 2026 Crack）。

上游 [Egonex-AI/Understand-Anything](https://github.com/Egonex-AI/Understand-Anything) 同样使用 MIT License，其版权归原作者所有；本项目的致谢与借鉴范围见上文「参考与致谢」。
