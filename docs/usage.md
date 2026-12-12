# 使用说明：从源码到可交互知识图

**中文** · [English](en/usage.md)

一次完整分析 = **五步流水线 + 一个查询工具**。脚本负责确定性结构（文件、符号、imports、calls），Agent 负责读源码写摘要；两者分别落盘，互不污染。

```
scan → extract → [semantic.json] → assemble → validate → render
                                      ↑
                               Agent 读源码后写
```

## 0. 产物落在哪

```
<PROJECT>/.ua/                       # 已有 .understand-anything/ 时用后者
├── knowledge-graph.json             # 权威图（上游兼容）
├── dashboard.html                   # 离线查看器，双击即开
├── meta.json                        # 分析时间 / commit / 文件数
├── diff.json                        # 可选，ua.py diff 生成
└── intermediate/
    ├── scan-result.json             # 文件清单 / 语言 / 批次
    ├── skeleton.json                # 确定性骨架
    ├── semantic.json                # Agent 写的摘要/标签（可拆 semantic.<n>.json）
    └── review.json                  # 校验报告
```

## 1. `scan` — 文件清单与批次

```bash
python scripts/ua.py scan <PROJECT> [--exclude "tests/*,docs/*,dist/*"]
```

- 识别语言、框架、入口文件，解析 `importMap`，按目录切成 `batches[]`。
- 默认排除 `node_modules`、`.git`、`dist` 等；`--exclude` 优先级最高，可叠加。
- 产物：`intermediate/scan-result.json`。

大仓库建议先排除生成物和测试夹具，图会干净很多：

```bash
python scripts/ua.py scan <PROJECT> --exclude "frontend/**,backend/tests/**,**/__snapshots__/**"
```

## 2. `extract` — 确定性骨架与关系边

```bash
python scripts/ua.py extract <PROJECT>
```

产出文件/顶层函数/顶层类节点，以及：

| 边 | 含义 | 来源 |
|---|---|---|
| `contains` | 文件 → 它定义的符号 | 符号提取 |
| `imports` | 文件 → 文件 | `importMap` |
| `calls` | 谁调用 / 实例化了谁 | 正文标识符 + 同名符号解析 |
| `inherits` / `implements` | 类继承 / 实现 | 类声明 |

`calls` 的解析规则（全确定性、零依赖）：同文件引用直接连；跨文件要求目标符号名全项目唯一，或调用方 `import` 了目标文件；`import` / `package` / 注释行不算调用；名字 <4 字符的跨文件引用不连。这正是「函数被哪些文件调用」的数据来源。

产物：`intermediate/skeleton.json`。

## 3. 语义 — Agent 写 `semantic.json`

按 [SKILL.md §4](../skills/understand-anything/SKILL.md) 的契约写 `<UA_DIR>/intermediate/semantic.json`（或分片 `semantic.<n>.json`）：

```json
{
  "nodes": {
    "file:src/app.ts": {
      "summary": "应用装配层：创建 App 实例、挂载 DOM。所有 UI 入口都经过这里。",
      "tags": ["前端", "装配", "入口"]
    }
  },
  "layers": [
    { "id": "ui", "name": "UI 层", "nodeIds": ["file:src/app.ts"] }
  ],
  "tour": [
    { "title": "从入口开始", "nodeIds": ["file:src/app.ts"], "desc": "先看装配，再看路由。" }
  ]
}
```

硬规则：

1. **每个文件级节点必须有 `summary`**，否则 assemble 只填兜底文案，图就废了。
2. 摘要写「这个文件是什么、导出什么、被谁依赖」，不写实现细节。
3. 标签 2–6 个，从「领域 / 角色 / 质量 / 技术」四类里选。
4. 大仓库分批：每批一个 subagent 只写自己的 `semantic.<batchIndex>.json`，不要回传文件内容。

`layers` / `tour` 不写也能跑：脚本按路径启发式分层，按「概览 → 入口 → 被依赖度」生成 8 步导览。

## 4. `assemble` — 合并、分层、导览、校验

```bash
python scripts/ua.py assemble <PROJECT>
```

合并所有 `semantic*.json` → 补默认值 → 归一化（去重、删悬空边、保证每个文件节点入层）→ 原子写出 `knowledge-graph.json`、`meta.json`、`review.json`。失败时保留上一版图。

## 5. `validate` — 独立复查

```bash
python scripts/ua.py validate <PROJECT>
```

报告缺摘要的节点、断边、孤立点、层覆盖率，写入 `review.json`；退出码 `1` 表示有非致命问题。

## 6. `render` — 生成离线查看器

```bash
python scripts/ua.py render <PROJECT>                    # → <PROJECT>/.ua/dashboard.html
python scripts/ua.py render <PROJECT> --out demo/x.html   # 指定输出
```

把图、源码片段、主题、i18n 全部内嵌进单个 HTML：无服务、无网络、无依赖，双击即开。查看器怎么用见 [dashboard.md](dashboard.md)。

## 7. `diff` — 改动影响面（可选）

```bash
python scripts/ua.py diff <PROJECT> --base HEAD
python scripts/ua.py render <PROJECT>        # 重渲后页面出现「差异」开关
```

对比 git 工作区改动，产出 `diff.json`（改动的文件 / 受影响文件），渲染后顶栏的「差异」按钮可开叠加层：改过的节点标红、受影响的标琥珀。

## 8. `query` — 给 AI 和人都省 token 的读图方式

**永远不要整读 `knowledge-graph.json`**（中型仓库 10 万字符起步）。用切片：

```bash
python scripts/ua.py query stats   --root <PROJECT>                    # 规模/分层/类型/枢纽/图龄
python scripts/ua.py query ls      --root <PROJECT> --layer core --limit 40
python scripts/ua.py query outline scripts/app.py --root <PROJECT>     # 文件符号表（含行号）
python scripts/ua.py query show    configure_stdout --root <PROJECT>   # 节点档案 + 入边出边
python scripts/ua.py query deps    scripts/app.py --root <PROJECT>     # imports + calls 双向
python scripts/ua.py query impact  configure_stdout --root <PROJECT> --depth 2
python scripts/ua.py query tour    --root <PROJECT>
python scripts/ua.py query search  "auth" --root <PROJECT>
```

| 子命令 | 回答的问题 | 典型输出 |
|---|---|---|
| `stats` | 这个项目多大？分几层？哪儿是枢纽？图过期了吗？ | ~500 字符 |
| `ls` | 该先看哪些文件？ | 每文件 1 行 |
| `outline` | 这个文件里有什么、在第几行？ | 符号表 |
| `show` | 它是谁？谁在调用它？它调用谁？ | 节点档案 |
| `deps` | 它和哪些文件互相依赖 / 调用？ | 双向列表 |
| `impact` | 改它会波及哪些文件？ | 反向扩散树 |
| `tour` | 推荐的阅读顺序？ | 8 步 |
| `search` | 哪个节点叫这个名字？ | 匹配列表 |

命名解析：`target` 可以是完整节点 id、文件路径、或唯一子串；命中多个会列出候选（同名符号显示为 `main @scripts/app.py`），把 target 写长一点再试。

`query stats` 最后一行是**图龄**：

```
graph    2026-12-12 11:14 · commit 8bbb925 · 44 文件 · 与工作区一致
```

显示「图可能过期」时，先 `ua.py diff` 叠加改动，或重跑 `scan/extract/assemble`，不要默默覆盖。

## 9. 常见问题

| 问题 | 处理 |
|---|---|
| 图太大、查看器卡 | `scan` 加 `--exclude` 排除测试/生成物；超 3500 节点的图会自动隐藏关系边（点选后展开） |
| 函数没有「被调用」信息 | 该符号名在项目里不唯一，或调用方没 `import` 它；`calls` 只连确定性引用 |
| 摘要全是兜底文案 | `semantic.json` 没覆盖文件节点；用 `query ls` 找出没写摘要的文件 |
| `query` 说找不到图 | 还没 `assemble`，或 `--root` 指错了；检查 `<PROJECT>/.ua/knowledge-graph.json` |
| 图过期 | `meta.json` 的 commit 与工作区不一致；`ua.py diff` 或全量重跑 |
| 中文路径 / 空格 | 参数整体加引号；Windows 建议短路径 |
| 只想看图不重建 | `render` 已有 `knowledge-graph.json` 即可，不会重新扫描 |
