# 安装：放到任意可加载 skill 的 Agent

**中文** · [English](en/install.md)

本 skill 遵循 **Agent Skills 约定**：一个目录 + 一份 `SKILL.md`，宿主启动时扫描它的 skills 根目录。所以安装动作只有一步——把 `skills/understand-anything/` 整个搬过去，不要拆开。

```
skills/understand-anything/
├── SKILL.md      ← 必需，Agent 靠它决定何时触发、怎么执行
├── scripts/      ← ua.py（流水线 + query）、build_viewer.py
├── assets/       ← 查看器模板，render 时内嵌
├── tests/        ← 自检用，可选
└── demo/         ← 示例与截图，可选
```

## 0. 前置条件

| 依赖 | 版本 | 是否必需 |
|---|---|---|
| Python | 3.9+ | 必需（流水线、查询、渲染全是标准库） |
| Node.js | 18+ | 仅跑 `tests/*.mjs` 时需要 |
| 浏览器 | 任意现代浏览器 | 打开 `dashboard.html` |

不需要 `pip install`，不需要联网，不需要数据库。

## 1. 原生支持 skills 的宿主

把目录放进宿主的 skills 根，目录名保持 `understand-anything`（与 `SKILL.md` frontmatter 的 `name` 一致）。

| 宿主 | 用户级目录 | 项目级目录 |
|---|---|---|
| **DeepSeek Harness** | `%DSH_HOME%\skills\`（默认 `C:\Users\<你>\.dsh\skills\`） | — |
| **Claude Code** | `~/.claude/skills/` | `<repo>/.claude/skills/` |
| **Cursor**（新版本） | `~/.cursor/skills/` | `<repo>/.cursor/skills/` |
| **GitHub Copilot / VS Code**（新版本） | — | `<repo>/.github/skills/` |
| **其他宿主** | 见宿主文档的「skills 目录」 | 同左，通常项目级优先 |

```bash
# macOS / Linux（以 Claude Code 为例）
cp -r skills/understand-anything ~/.claude/skills/

# Windows PowerShell（以 DeepSeek Harness 为例）
Copy-Item -Recurse skills\understand-anything "$env:DSH_HOME\skills\"
```

> 各宿主的 skills 目录更新很快，不确定时可以直接问 Agent：**「你的 skills 目录在哪？帮我把这个目录放进去」**——大多数 Agent 能自己回答并完成拷贝。

### 想让 `git pull` 直接生效？用软链

```bash
# macOS / Linux
ln -s "$(pwd)/skills/understand-anything" ~/.claude/skills/understand-anything

# Windows（开发者模式或管理员 PowerShell）
New-Item -ItemType Junction -Path "$env:DSH_HOME\skills\understand-anything" `
  -Target "<仓库路径>\skills\understand-anything"
```

这样仓库更新后无需重复拷贝。

## 2. 没有原生 skills 支持的宿主：用规则文件接入

任何能读项目规则 / 上下文文件的 Agent 都能用。在对应文件里加一段「入口指令」，让它**先读 SKILL.md、再按 §2.5 用 `query` 渐进读图**：

| 宿主 | 规则文件 |
|---|---|
| Cursor | `.cursor/rules/understand-anything.mdc` |
| GitHub Copilot | `.github/copilot-instructions.md` |
| Gemini CLI | `GEMINI.md` |
| OpenAI Codex CLI | `AGENTS.md` |
| Windsurf | `.windsurfrules` |
| Cline / Roo Code | `.clinerules` |
| 其他 | 宿主文档里的 system prompt / rules 文件 |

追加内容（按实际路径改）：

```markdown
## Understand Anything

分析陌生仓库前，先读 `skills/understand-anything/SKILL.md`，按 §2.5 用
`python skills/understand-anything/scripts/ua.py query ...` 渐进读图；
禁止整读 knowledge-graph.json 或先逐目录翻源码。需要建图时按 SKILL.md 的七阶段流水线执行。
```

## 3. 不用 skill 也能用

流水线是纯 CLI，任何终端都能跑：

```bash
python skills/understand-anything/scripts/ua.py --version     # ua 4.0.0
python skills/understand-anything/scripts/ua.py --help
```

## 4. 验证安装

```bash
python <skills目录>/understand-anything/scripts/ua.py --version
```

再让 Agent 执行一次「列出你当前可用的 skills」，应能看到 `understand-anything` 及其描述。最后用一个最小项目试跑：

```bash
# 复制自带的多语言 fixture，避免污染仓库
cp -r skills/understand-anything/tests/fixtures/demo /tmp/ua-demo
python skills/understand-anything/scripts/ua.py scan  /tmp/ua-demo
python skills/understand-anything/scripts/ua.py extract /tmp/ua-demo
python skills/understand-anything/scripts/ua.py assemble /tmp/ua-demo
python skills/understand-anything/scripts/ua.py query stats --root /tmp/ua-demo
python skills/understand-anything/scripts/ua.py render /tmp/ua-demo
```

最后一条会生成 `/tmp/ua-demo/.ua/dashboard.html`，双击能打开就说明链路通了。

## 5. 升级与卸载

```bash
git pull                                  # 升级仓库
cp -r skills/understand-anything <skills根>/   # 覆盖安装（软链则无需此步）

rm -rf <skills根>/understand-anything     # 卸载（只删这个目录，不动项目里的 .ua）
```

`<PROJECT>/.ua/` 是分析产物，和 skill 本体无关，删除 skill 不会影响已有的图。

## 6. Windows 注意

- 路径含空格要加引号：`python "C:\path with space\ua.py" scan "D:\my code"`。
- 先试 `python`，失败再 `python3`（或 `py -3`）。
- 长路径（>260 字符）可能被系统拒绝，建议项目放在较短路径下。

## 7. 常见安装问题

| 现象 | 原因 / 处理 |
|---|---|
| Agent 看不到这个 skill | 目录层级多了一层（如 `skills/understand-anything/understand-anything/`）；`SKILL.md` 必须在 skill 目录根部 |
| 触发后 Agent 直接读源码 | 宿主没加载到 `SKILL.md`，或规则文件没写「先读 SKILL.md」；按第 2 节补规则 |
| `ua.py` 报编码错误 | Python < 3.9；升级或用 `python3` |
| 渲染出的 HTML 打不开 / 空白 | 用了旧版模板；执行 `python scripts/build_viewer.py` 重建 `assets/viewer.html` 后重新 `render` |
