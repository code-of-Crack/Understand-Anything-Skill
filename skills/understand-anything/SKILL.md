---
name: understand-anything
description: 把任意代码库转成可交互的三维知识星云（节点 = 文件/函数/类/配置/服务，边 = imports/contains/calls），产出上游兼容的 knowledge-graph.json 与离线单文件仪表盘；已建图的项目用 ua.py query 渐进读取结构、关系与调用链（stats → ls → outline → show → deps/impact），避免整读源码和 JSON 省 token（3D 结构图 + 领域流程图 + 知识社区图三视图、参考版点云渲染、语法高亮源码、引导式导览、影响面扩散、加权模糊 + 中文语义搜索、路径查找、导出、主题、面包屑、视角档位、移动端布局）。当用户说「理解这个项目」「生成 3D 架构图 / 知识图谱 / 节点云图」「新人导读」「改动影响面分析」「understand」「understand-anything」或需要按依赖顺序学习一个陌生仓库时使用。
---

# Understand Anything

## 0. 这个 Skill 的使命

把任意代码库变成**一张能点、能搜、能追问的图**，而不是一份读完就忘的长报告。

成功的标准只有三条：

1. 产物是 `.ua/knowledge-graph.json`——**结构化数据**，能被程序消费，也能被人浏览。
2. 配套 `.ua/dashboard.html`——**双击即开**，离线、零依赖、无服务、无门禁。
3. 每条摘要都能在源码里对上号——**图不猜，图只记录**。

> 原项目的价值不在 React 仪表盘，而在**数据契约**与**流水线**。这个 Skill 迁移的是这两样，其余用最小实现替换。

---

## 1. 不可违背的六条契约

1. **结构确定，语义靠人。** 文件、符号、imports 由脚本确定性产出，同输入同输出；summary / tags / 分层由你（agent）读源码后写。两者绝不混在同一个文件里。
2. **中间产物落盘，不进上下文。** 扫描结果、骨架、批次都写 `.ua/intermediate/`。上下文里只留结论与统计，否则大仓库必爆。读图也只读切片：一律走 §2.5 的 `ua.py query`，**禁止把 `knowledge-graph.json` / `skeleton.json` 整份读进上下文**。
3. **先图后文。** 没有 `knowledge-graph.json` 之前，不写任何「架构说明」。图是唯一事实源，文字是为图做的注解。
4. **上游 schema 优先。** 13 种节点、26 种边、权重表、ID 约定一律照抄，产出的图能直接喂给上游 viewer / MCP server。
5. **只读分析。** 除 `.ua/` 外不写任何文件；不改源码、不装依赖、不跑构建。
6. **失败保留旧图。** 脚本原子写入；任何一步失败都保留上一版 `knowledge-graph.json`，并如实报告失败阶段。

---

## 2. 路径与命令速查

| 变量 | 含义 | 默认 |
|---|---|---|
| `<SKILL_DIR>` | 本 Skill 的 Base directory（加载时给出） | 不需要猜 |
| `<PROJECT>` | 被分析项目根目录 | 当前工作目录，或用户给的路径 |
| `<UA_DIR>` | 数据目录 | 有 `.understand-anything/` 就用它，否则 `.ua/` |

Python 优先 `python`，失败再 `python3`。Windows 路径含空格必须加引号。

```bash
# 1) 扫描：文件清单 + 语言/框架 + importMap + 批次
python "<SKILL_DIR>/scripts/ua.py" scan "<PROJECT>" [--exclude "tests/*,docs/*"]

# 2) 提取：确定性骨架图（文件 / 顶层函数 / 顶层类 / contains / imports）
python "<SKILL_DIR>/scripts/ua.py" extract "<PROJECT>"

# 3) 语义：你写 <UA_DIR>/intermediate/semantic.json（或 semantic.<n>.json）
#    见 §4 契约

# 4) 组装：合并语义 + 分层 + 导览 + 归一化 + 校验，写出 knowledge-graph.json
python "<SKILL_DIR>/scripts/ua.py" assemble "<PROJECT>"

# 5) 校验：独立复查，输出 review.json
python "<SKILL_DIR>/scripts/ua.py" validate "<PROJECT>"

# 6) 渲染：生成 3D 单文件查看器（Canvas 透视投影，零依赖）
python "<SKILL_DIR>/scripts/ua.py" render "<PROJECT>"

# 7) 改动叠加（可选，需要 git）：把工作区改动落成 diff.json，重渲后页面可看影响面
python "<SKILL_DIR>/scripts/ua.py" diff "<PROJECT>" [--base HEAD]
```

退出码：`0` 成功，`1` 有非致命问题（看 stderr），`2` 前置产物缺失。

---

## 2.5 先读图，再读源码（省 token 的阅读顺序）

`.ua/` 里的产物是**给 AI 读的索引**，不是给人整份打开的 JSON。硬规则：**永远不要把 `knowledge-graph.json` / `skeleton.json` 整份读进上下文**（一个中型仓库就 10 万字符起步），用下面的查询命令按需切片。

**第一步不是 scan，是先判断图在不在、新不新**（`query stats` 最后一行 `graph` 会直接告诉你）：

| 情况 | 动作 |
|---|---|
| `<UA_DIR>/knowledge-graph.json` 不存在 | 走 §3 建图（Phase 0–7），建完再回到本节 |
| 存在，`graph` 行显示「与工作区一致」 | **直接按本节读图，禁止先 `ls`/`read` 源码** |
| 存在，但显示「图可能过期」 | 先问用户：读旧图 / `ua.py diff` 叠加改动 / 全量重建；不要默默覆盖 |
| 任务只是「讲架构 · 找入口 · 改动会波及谁」 | 不重建；本节命令够用，最多再读 3–5 个文件的关键行 |

```bash
# 全局体量：项目/文件/节点/边/层 + 类型分布 + 枢纽节点（约 400 字符）
python "<SKILL_DIR>/scripts/ua.py" query stats --root "<PROJECT>"

# 文件清单：每行 = 路径 · 行数 · 函数数 · 类数 · 入边 · 出边（默认只打 12 行）
python "<SKILL_DIR>/scripts/ua.py" query ls --root "<PROJECT>" [--layer core] [--path scripts/] [--limit 40]

# 单文件符号表：L 行号 + 类型 + 名字，没有代码
python "<SKILL_DIR>/scripts/ua.py" query outline scripts/app.py --root "<PROJECT>"

# 单节点档案：类型/行号/摘要 + 入边出边（按关系类型），默认 12 条
python "<SKILL_DIR>/scripts/ua.py" query show "scripts/app.py" --root "<PROJECT>"

# 依赖关系：imports/requires/depends_on 双向
python "<SKILL_DIR>/scripts/ua.py" query deps scripts/app.py --root "<PROJECT>"

# 影响面：反向扩散到文件级，回答「改这里要连带看哪些文件」
python "<SKILL_DIR>/scripts/ua.py" query impact "configure_stdout" --root "<PROJECT>" --depth 2

# 导览顺序 / 模糊找名字
python "<SKILL_DIR>/scripts/ua.py" query tour --root "<PROJECT>"
python "<SKILL_DIR>/scripts/ua.py" query search "auth" --root "<PROJECT>"
```

`show` / `deps` / `impact` 里的 `calls` 边就是「**谁调用/实例化了它**」；`show` 打印的 `in` 列表 = 调用方，`impact` 从它反向扩散到调用方的文件。同名符号会显示成 `main @scripts/app.py`，避免只看到一堆 `main`。

推荐顺序（每步都可能提前结束，别跳着读）：

| 步 | 命令 | 得到什么 | 典型 token |
|---|---|---|---|
| 1 | `query stats` | 规模、分层、类型分布、枢纽 | ~150 |
| 2 | `query tour` / `query ls --layer X` | 该先看哪几个文件 | ~200–600 |
| 3 | `query outline <file>` | 文件里有哪些符号、在哪一行 | ~100–500 |
| 4 | `query show <id>` | 这个符号的身份 + 上下游 | ~200–800 |
| 5 | `query deps/impact` | 改动会波及谁 | ~150–600 |
| 6 | `read <file> offset=<line-10> limit=<60>` | 只在第 3–5 步锁定后才读源码 | 按需 |

**token 预算**：一次「看懂结构」通常 ≤3k token —— `stats`（~500 字符）+ `tour` 或 `ls`（~1–2k）+ 2×`outline`（~1k）+ 1×`show`（~1k）。同一份图整读要 16 万字符，差 300 倍。读源码前先问自己：`outline`/`show` 已经回答了吗？

命名解析规则：`query show/deps/impact` 的 target 可以是完整节点 id、文件路径、或唯一子串；命中多个时会列出候选（按长度排序，路径优先落到文件节点），此时把 target 写长一点再来一次，不要靠猜。

产物分工（都在 `<UA_DIR>/`，只按需查、不整读）：

| 文件 | 内容 | 什么时候用 |
|---|---|---|
| `knowledge-graph.json` | 权威图：节点/边/层/导览/摘要 | `query` 的唯一数据源 |
| `intermediate/skeleton.json` | 确定性骨架：文件、顶层符号、imports | 想复核 `query outline` 是否漏符号 |
| `intermediate/scan-result.json` | 文件清单、语言/框架、批次 | 判断「为什么这个文件没进图」 |
| `intermediate/review.json` | 校验报告（缺摘要、断边、孤立点） | Phase 6 之后看质量 |
| `meta.json` | 分析时间、git commit、文件数 | 判断图是否过期，决定要不要重跑 |

---

## 3. 七阶段流水线

每个阶段开始打印 `[Phase N/7] <名称>…`，结束打印一行结果。大仓库上这是用户唯一能感知进度的东西，别省。

### Phase 0 — 预检

1. 解析用户给的路径；相对路径按当前工作目录展开，`test -d` 失败就报错**停止**。
2. 解析 `<UA_DIR>`：

```bash
UA_DIR="$PROJECT/$([ -d "$PROJECT/.understand-anything" ] && echo .understand-anything || echo .ua)"
```

3. 若已有 `<UA_DIR>/knowledge-graph.json`，先问用户：**重建 / 只校验 / 只看图**。不要默认覆盖。
4. 记录 `git rev-parse HEAD`（拿不到就留空，不阻塞）。

### Phase 1 — 扫描

```bash
python "<SKILL_DIR>/scripts/ua.py" scan "$PROJECT"
```

产出 `<UA_DIR>/intermediate/scan-result.json`，含：

- `files[]`：`path` / `language` / `fileCategory` / `nodeType` / `sizeLines`
- `importMap`：**已解析成项目内相对路径**的 import 表（外部依赖被丢弃）
- `batches[]`：按顶层目录聚类的阅读批次
- `stats.complexity`：`small`（<50）/ `medium`（<300）/ `large`

**门禁**：`totalFiles > 300` 时，先告诉用户文件数并建议加目录范围或 `--exclude`，得到确认再继续。

### Phase 2 — 分组阅读

```bash
python "<SKILL_DIR>/scripts/ua.py" extract "$PROJECT"
```

产出 `<UA_DIR>/intermediate/skeleton.json`：节点和边都是**空摘要**的确定性骨架。这一步不花 token。

边有三种，缺一不可：

| 边 | 含义 | 来源 |
|---|---|---|
| `contains` | 文件 → 它定义的函数/类 | 符号提取 |
| `imports` | 文件 → 文件 | `importMap` |
| `calls` / `inherits` / `implements` | **谁调用/实例化/继承了谁**（文件模块级或函数体里，反向就是「被谁调用」） | 正文标识符 + 同名符号解析 |

`calls` 的解析规则（`build_reference_edges`，全确定性、零依赖）：同文件引用直接连；跨文件要求目标符号名全项目唯一，或调用方 `import` 了目标文件；`import` / `package` / 注释行不算调用；名字 <4 字符的跨文件引用不连；每个调用方最多 80 条、全项目最多 40000 条。目标同名多份时 `query` 会打印 `name @file` 消歧。

然后按 `batches[]` 读源码补语义：

- **≤ 20 个文件**：你直接串行读，一次一批。
- **> 20 个文件**：每批派一个 subagent，**最多 5 并发**，每个 subagent 只写自己的 `semantic.<batchIndex>.json`，不要回传文件内容。
- 单批失败重试 **一次**；仍失败就记进 `$PHASE_WARNINGS`，跳过该批，**绝不中断整条流水线**（部分图 > 没有图）。

读源码时只读「这个文件是什么、导出什么、被谁依赖」，不要通读实现细节——细节是 `/understand-explain` 的事，不是建图的事。

### Phase 3 — 语义写入

按 §4 契约写 `<UA_DIR>/intermediate/semantic.json`（或分批的 `semantic.<n>.json`）。

**每个 file 级节点都必须有 summary**，否则 Phase 5 只会填兜底文案，图就废了。

### Phase 4 — 分层与导览（可选覆盖）

不写也能跑：脚本会按路径启发式分层、按「概览 → 入口 → 被依赖度」生成 8 步导览。
只有当项目有**明确架构意图**（如 CQRS、六边形、多包 monorepo）时，才在 `semantic.json` 里给 `layers` / `tour` 覆盖。

### Phase 5 — 组装

```bash
python "<SKILL_DIR>/scripts/ua.py" assemble "$PROJECT"
```

脚本做四件事：合并 `semantic*.json` → 补默认值 → 归一化（去重、删悬空边、每个文件节点必须入层）→ 原子写 `knowledge-graph.json` + `meta.json` + `review.json`。

### Phase 6 — 校验

```bash
python "<SKILL_DIR>/scripts/ua.py" validate "$PROJECT"
```

`issues` 非空必须修：悬空边、重复 ID、未入层的文件节点、导览指向不存在的节点。
`warnings`（孤岛节点）可以留，但要在最终报告里如实说。

### Phase 7 — 渲染与汇报

```bash
python "<SKILL_DIR>/scripts/ua.py" render "$PROJECT"
```

汇报必须包含：项目名、文件数（按 `fileCategory` 拆）、节点数（按 type 拆）、边数（按 type 拆）、层名、导览步数、警告、以及**两个产物路径**。

---

## 4. 语义层契约（`semantic.json`）

这是唯一由你（agent）手写的文件。**键必须是 `skeleton.json` 里真实存在的节点 ID**，写错会被静默忽略。

```json
{
  "project": {
    "name": "ua-demo",
    "description": "一句话说清这个仓库在解决什么问题"
  },
  "nodes": {
    "file:src/app.ts": {
      "summary": "应用装配层：创建 App 实例、挂载到 DOM，并暴露 createApp 工厂。所有 UI 入口都经过这里。",
      "tags": ["前端", "装配", "入口"]
    },
    "function:src/app.ts:createApp": {
      "summary": "工厂函数，返回配置好的 App 实例。",
      "tags": ["工厂", "DI"]
    },
    "class:src/app.ts:App": {
      "summary": "持有应用状态并负责 DOM 挂载的根组件。",
      "tags": ["组件", "状态"]
    }
  },
  "layers": [
    { "id": "api", "name": "API / 接口层", "description": "对外暴露的 HTTP 与 RPC 边界" }
  ],
  "tour": [
    {
      "order": 1,
      "title": "项目概览",
      "description": "先读 README 建立边界感。",
      "nodeIds": ["document:README.md"]
    }
  ]
}
```

### 写摘要的四条硬规则

| 规则 | 说明 |
|---|---|
| **1–3 句** | 第一句说「它是什么」，第二句说「它和谁有关系」，第三句（可选）说「为什么这样设计」。 |
| **具体优于抽象** | ❌「处理业务逻辑」 ✅「把订单金额按优惠券类型折算，再落库」 |
| **语言跟随对话** | 默认中文；技术术语保留英文（middleware、hook、barrel），不硬翻。 |
| **不编造** | 没读懂的写「职责待确认」，并加 `待验证` 标签。宁可空，不可假。 |

### 标签规范

2–6 个，从这几类里选：**领域**（支付/鉴权/搜索）、**角色**（入口/工厂/适配器/中间件）、**质量**（遗留/热点/待重构）、**技术**（React/异步/缓存）。

### 分批写入

大仓库按批次写 `semantic.1.json`、`semantic.2.json`……`assemble` 会按文件名排序依次合并，**后写覆盖先写**。

---

## 5. 数据契约（上游兼容）

### 节点类型（13 种）

| type | 含义 | ID 约定 |
|---|---|---|
| `file` | 源码文件 | `file:<相对路径>` |
| `function` | 函数 / 方法 | `function:<路径>:<名称>` |
| `class` | 类 / 接口 / 类型 | `class:<路径>:<名称>` |
| `module` | 逻辑模块或包 | `module:<名称>` |
| `concept` | 抽象概念或模式 | `concept:<名称>` |
| `config` | 配置文件 | `config:<路径>` |
| `document` | 文档 | `document:<路径>` |
| `service` | 可部署服务（Dockerfile / K8s） | `service:<路径>` |
| `table` | 数据表 / 迁移 | `table:<路径>:<表名>` |
| `endpoint` | API 路由 | `endpoint:<路径>:<名称>` |
| `pipeline` | CI/CD 配置 | `pipeline:<路径>` |
| `schema` | GraphQL / Protobuf / Prisma | `schema:<路径>` |
| `resource` | 基础设施资源（Terraform） | `resource:<路径>` |

### 边类型（26 种）与权重

| 类别 | 类型 |
|---|---|
| 结构 | `imports` `exports` `contains` `inherits` `implements` |
| 行为 | `calls` `subscribes` `publishes` `middleware` |
| 数据流 | `reads_from` `writes_to` `transforms` `validates` |
| 依赖 | `depends_on` `tested_by` `configures` |
| 语义 | `related` `similar_to` |
| 基础设施 | `deploys` `serves` `provisions` `triggers` |
| Schema | `migrates` `documents` `routes` `defines_schema` |

| 权重 | 类型 |
|---|---|
| 1.0 | `contains` |
| 0.9 | `inherits` `implements` |
| 0.8 | `calls` `exports` `defines_schema` |
| 0.7 | `imports` `deploys` `migrates` |
| 0.6 | `depends_on` `configures` `triggers` |
| 0.5 | 其余（默认） |

`extract` 阶段会确定性地补三类关系边：`calls`（函数/类被调用或实例化，含模块级调用）、`inherits`（类 extends）、`implements`（类 implements）。节点详情里「被动调用」列的就是 `calls` 的入边，影响面（上游）也是沿它反向扩散；没有这三类边，选中一个函数就只剩「它在哪个文件」，等于图只记录了定义。

### 产物

```
<UA_DIR>/
├── knowledge-graph.json     # 交付物：完整图
├── dashboard.html           # 交付物：单文件查看器
├── meta.json                # commit hash + 分析时间 + 文件数
├── .understandignore        # 可选，排除规则（gitignore 语法）
└── intermediate/
    ├── scan-result.json     # 保留！下次增量靠它
    ├── skeleton.json        # 确定性骨架
    ├── semantic*.json       # 你写的语义
    └── review.json          # 校验报告
```

---

## 6. 3D 渲染契约

查看器是 **Canvas 2D + 手写透视投影**，不是 WebGL。理由：`three.js` 只能走 CDN，一断网就白屏；而 2000 节点以内的「2.5D」完全够炫，且 `node --check` 就能验收。

### 模块归属（一个能力只允许一个入口）

改界面前先对照这张表：**任何功能只能出现在它对应的区域**，重复入口会让人不知道该点哪个，也让后续维护出现「两处状态不同步」的经典 bug。

| 区域 | 独占职责 | 明确不做 |
|---|---|---|
| 顶栏 `#topbar` | 项目名、画像（概览/学习/深入）、视图（结构图/领域图/知识图）、差异开关、详情档（文件/类）、`FN` 函数开关、图例 chips、筛选、导出、路径、主题、语言、帮助 | 不放搜索框、不放统计 |
| 搜索行 `#searchRow` | **唯一**搜索入口：模糊/语义切换、`↑↓` 选择、`Enter` 打开、相关性条 | 不做全局快捷键以外的第二入口 |
| 画布 `#canvasWrap` | 3D 星云 / 领域层级图 / 知识社区球 / 导览 HUD / 右上角操作提示 / 相机条（`✋抓手·☝点击` 交互模式、`普通·路径` 点击模式、`＋·－` 领域缩放、折叠/展开/复位、自动旋转、重置视角，按视图显隐）/ 左下角知识视图专属的球体透明度滑块 `#sphereCtl` | 不放任何数据操作按钮；不承载搜索 |
| 右栏 `#sidebar` | 「信息」页（有选中 → 节点详情，**含路径追踪面板 + 经过该节点的路径列表**；无选中 → 项目概览 + 学习面板）与「文件」页（目录树）；整体可收起（`S.side`），收起后只留右缘 `‹` 把手 | 不重复放筛选/导出；不重复放球体透明度（在画布左下） |
| 面包屑 `#crumbs` | **唯一**的层级回溯（项目 → 目录 → 文件 → 符号） | 不与文件树互相替代 |
| 状态栏 `#statusbar` | 只读统计（节点/边/层/视图名）+ 快捷键提示 | 不放按钮 |
| 浮层 | 快捷键帮助、路径查找、导出菜单、主题菜单、筛选菜单、代码抽屉、新手上手 | 导览控制只在 HUD 与信息页步骤列表 |

两条推论：
- **详情档只控制「是否显示符号节点」**，不要再额外加「只看文件」按钮；`FN` 仅在「类」档可见。
- **相机操作只有两个**：自动旋转开关与重置视角。缩放/平移走滚轮与拖拽，不给它们再配按钮。
- **领域图那排 `＋ － 折叠 展开 复位` 不是相机操作**，改的是它自己的 2D 变换（`S.domainZoom/domainPan*`）与折叠状态（`S.domainCollapsed`），所以允许存在。

### 默认状态（打开第一眼看到的就是它）

| 项 | 默认 | 说明 |
|---|---|---|
| 视图 | `structural` | `?view=knowledge` / `?view=domain` 可深链 |
| 详情档 | `class` + `FN` 开 | 默认铺满**全量**星云；觉得糊就切「文件」档收敛到文件级 |
| 画像 | `learn` | 概览档隐藏符号节点、只留模块边；深入档推近镜头并加密标签 |
| 交互 | `grab`（抓手） | 左键拖 = 转视角；`h` 或芯片切「点击」后可直接拖节点；`Ctrl` 临时反切 |
| 右侧栏 | 展开（`S.side="open"`） | `›` 收起后宽度归零，右缘留 `‹` 把手，选中与页签状态不丢 |
| 相机 | `yaw 0.55` / `pitch -0.26` / 自动旋转开 | 拖拽、代码面板、导览时自动停转；**选中节点不再停转** |
| 领域图 | 全部文件夹收起、缩放贴合宽度 | 先看「层 → 文件夹」，点框再展开文件 |

视图切换会**按当前视图重新计算布局**（结构图 → 球壳 + 力导向；知识图 → 社区分簇；领域图 → 横向卡片），不会把上一视图的坐标带过去。

### 相机模型

球坐标三参数，全部由插值驱动（`cam` 是当前值，`target` 是目标值，每帧 `lerp 0.09`）：

| 参数 | 含义 | 默认 |
|---|---|---|
| `yaw` | 水平环绕角 | `0.55` |
| `pitch` | 俯仰角，夹在 `[-1.32, 1.32]` | `-0.26` |
| `dist` | 相机到原点的距离 | 按节点数自适应 |
| `fov` | 透视焦距 | `900` |

### 投影公式（改渲染必须先看懂这三行）

```js
// 先绕 Y 轴 yaw，再绕 X 轴 pitch，最后做透视除法
const rx = x * cosYaw - z * sinYaw;
let  rz = x * sinYaw + z * cosYaw;
const ry = y * cosPitch - rz * sinPitch;
     rz = y * sinPitch + rz * cosPitch;
const depth = rz + cam.dist;
const scale = cam.fov / depth;                 // 越远越小
screenX = width / 2 + rx * scale;
screenY = height / 2 + ry * scale;
```

`depth < 24` 的节点直接丢弃（在相机背后），否则会画出「翻转」的鬼影。

### 布局：分层球壳 + 3D 力导向

1. **初始位置**用斐波那契球面撒点，半径按层序号递增 → 天然形成「星球 + 卫星」结构。
2. **松弛**三轮力同时作用：球面斥力（`1/d²`，带截断半径）、边弹簧（`contains` 静止长度 30，其余 190）、向心回拉（每轮 `×0.9992`）。
3. **`contains` 边的短静止长度**是符号贴在文件周围的原因——删掉这条，函数会飞到天上去。

### 深度线索（"炫酷"的全部来源）

| 线索 | 实现 |
|---|---|
| 尺寸衰减 | 半径 `∝ scale`，远处自然变小 |
| 景深雾化 | `fog = 1 - (depth - 120) / (dist + 900)`，乘到透明度上 |
| 前后遮挡 | 节点按 `depth` 倒序绘制（画家算法） |
| 辉光 | 每层颜色预渲染一张 96px 径向渐变贴图，`drawImage` 复用；**禁止每帧 `createRadialGradient`** |
| 星空 | 静态星点 + 正弦呼吸，制造视差 |
| 选中脉冲 | 白色描边环，半径与透明度随时间正弦变化 |

### 视觉编码（3.0 修掉的两个真 bug）

**① 分层配色按索引取，禁止按 id 硬编码。**

`LAYER_PALETTE` 是 12 色高对比色板，第 N 层取 `PALETTE[N % 12]`。任何「`{data: 绿, ui: 蓝}` 白名单 + 兜底灰」的写法，遇到 `pipeline` / `security` / `ops` 这类自定义层 id 会**全部塌成同一个灰色**——图里明明写着 9 层，看上去只有一个颜色。

**② 符号必须继承所属文件的层。**

`layers[].nodeIds` 里只有文件级节点。若不做继承，`function` / `class` 永远落在 `other`：既没有层色，也无法被层开关关掉，只能一直糊在最里层干扰阅读。

```js
// contains 边是唯一的父子关系来源
for (const edge of edges) {
  if (edge.type !== "contains") continue;
  const child = nodeMap.get(edge.target);
  const parentLayer = layerOf.get(edge.source);
  if (child && parentLayer) child.layer = parentLayer;
}
```

**③ 可见性 = 层开关 ∩ 类型开关。**

```js
function isVisible(node) {
  return !hiddenLayers.has(node.layer) && !hiddenTypes.has(node.type);
}
```

图例因此拆成两组：**分层**（圆点色块）与**节点类型**（文件 / 函数 / 类 / 文档 / 配置…），外加「只看文件」「全部显示」两个快捷按钮。隐藏后相连的边必须一并消失——`draw()` 里两端都要过 `isVisible`，否则会留下「连到虚空」的线。

**④ 符号只留一线微光，文件保留完整辉光。**

两者尺寸差 6 倍以上（`glow: 2.35 vs 3.35`、`core: 0.44 vs 0.6`）时，内外圈才能一眼分开。全用同一种辉光强度，符号会把文件淹掉。

**⑤ 面板一律可折叠，不靠原生滚动条。**

Windows 上未样式化的 `overflow: auto` 会渲染成一条白色凹槽，把整个 HUD 的质感拉垮。约定：

| 面板 | 折叠层级 | 折叠后 |
|---|---|---|
| 图例 | ①整体 ②「分层」组 ③「节点类型」组 | 收成 `图例 −` 小胶囊 |
| 右侧详情栏 | 整体（`S.side`，`›` 按钮 / `data-side="min"`） | 宽度过渡到 0，右缘留 20×64 的 `‹` 把手，画布自动变宽 |
| 说明面板 | 整体 | 滑出屏幕，右侧留一条 26×78 竖把手 |

- 滚动条必须样式化：`scrollbar-width: thin` + `::-webkit-scrollbar { width: 4px }` + 深色 thumb；折叠本身是为了**不出现滚动**。
- 折叠不能把状态弄丢：侧栏收起只改 `#sidebar` 宽度与 `body[data-side]`，`S.tab / S.sel / 滚动位置` 全部保留，展开即原样。

**⑥ 连线按「关系类型」上色，不按层上色。**

层色只用于节点与卡片；边是关系，颜色必须表达「这条线在说什么」：

| 关系类别 | 颜色 | 线型 |
|---|---|---|
| `structural`（contains/imports…） | `#7fe3c0` 青绿 | 实线 |
| `behavioral`（calls/uses…） | `#ffc470` 琥珀 | 实线 |
| `dataflow`（reads/writes/passes…） | `#6fb6ff` 冰蓝 | 实线 |
| `dependency`（depends_on/extends…） | `#c9a4ff` 紫 | 实线 |
| `semantic`（references/related…） | `#8f939c` 灰 | 实线 |
| `infra`（deploys/configures…） | `#ff9e7a` 珊瑚 | 实线 |
| `domain`（belongs_to…） | `#f6d48a` 金 | 实线 |

`EDGE_COLOR` 只给「普通边」用；选中 `#e5b981`、追踪 `#f6d48a`、路径 `#fff` 三档高亮仍然压过类别色。合批键从 `颜色|透明度` 的层色（≤12 种）变成类别色（7 种），万级边仍只有几十个 path，性能不变（8142 节点实测 `structDraw 21–24ms`）。筛选面板的「边类别」开关也带同色圆点，关掉哪类一眼能对上。

**⑦ 大图先看节点，关系按需展开。**

节点数过 3500 且边数过 9000（`massive`）时：

- **节点必须可见**：>2200 节点走合批路径，按「层色 × 两档深度」收集点坐标，`alpha 0.92 / 0.55`、`2.2px / 1.8px` 的实心方块绘制——它们就是画面主体。历史上这里只 `pts.push()` 不落笔，直接导致「上万节点时只剩关系边和标签」，是大图观感的头号 bug。
- **普通关系边默认隐藏**：不画 `batches` 里的边，只画选中/悬停/追踪/路径/导览涉及的边（`nearSel / hot / traceEdge / pathEdge / tourHot`），也就是「点一下才看关系」；提示区第二行改成「节点较多：关系边已隐藏，点节点 / 悬停 / 追踪可展开它的边」（`lodEdges`，zh/en 双语）。
- 选中不再关闭合批（`flat` 条件里去掉 `!S.sel`），所以点节点看 281 条入边时仍是 50ms 级，而不是退回逐点辉光。
- 领域图和知识图不受影响：领域图本来就是聚合边，知识图靠球体表达关系。
- 说明面板折叠后点任意节点必须**自动展开**，否则用户以为「点了没反应」。
- 快捷键 `L` 折叠图例、`H` 折叠说明面板；在搜索框里打字时不能触发（先判 `document.activeElement`）。

### 源码查看（点节点 → 直接在页面里看实现）

`vscode://` 这类外部协议依赖**系统注册**：没装 IDE、或装了但没注册 URL handler，浏览器直接抛 `because the scheme does not have a registered handler`。所以主路径改成**渲染期内联源码**，外部协议只作为锦上添花：

1. `render` 阶段把 `nodes[].filePath` 指向的文件读成文本，注入 `const SOURCES = /*__UA_SOURCES__*/null;`
2. 点节点 → 弹出内置代码面板：行号列、符号行段高亮、自动滚动到目标行
3. IDE 跳转降级为面板右上角的可选按钮（`vscode://` / `idea://` / `file://` / 复制路径），选择存 `localStorage`

预算与保底：

| 项 | 上限 | 超限行为 |
|---|---|---|
| 单文件 | 320KB | 不内联，面板提示「未内嵌」，保留复制路径 |
| 总量 | 16MB | 停止内联剩余文件 |
| 二进制后缀 | `.png/.zip/.dll/...` | 跳过 |
| 渲染行数 | 目标前后约 340 行 | 只渲染窗口，给「显示全文」按钮 |

参照值：44 个源文件的项目 HTML 约 **0.49MB**，9 文件 demo 约 **60KB**——内联完全可接受。

三个硬约束：

1. **符号行范围靠同文件下一个符号推算**：`end = next.line - 1`，末尾符号取 `+30`。缺了它只能高亮一行，看不到函数体。
2. **绝对根目录仍要注入**：`在 IDE 打开` 和 `复制路径` 都需要 `PROJECT_ROOT`。
3. **注入前转义 `</`**：源码里出现 `</script>` 会提前终结脚本块，统一 `.replace("</", "<\\/")`（JSON 里 `\/` 合法）。

交互：详情卡「查看源码 · app.ts:12」、双击点云节点、按 `O` 三者同效；`Esc` 关闭面板（优先级高于清空选中）。

两处「自动定位」是硬要求（否则面板只是高亮，用户还得自己在大文件里翻）：

1. **切章节必滚到该章节**：代码面板左侧的课文式小节目录（`data-lesson`）点击后，`renderCode()` 末尾**总是**调 `scrollToCodeLine()`，把 `#codeScroll.scrollTop` 设成 `el.offsetTop - (clientHeight - el.offsetHeight)/2 + 8`（居中偏上），不再沿用旧的滚动位置。首次渲染若行元素还没挂上，用一次 `requestAnimationFrame` 重试。
2. **选中即同步**：面板开着时点画布/文件树里的任何符号，`selectNode()` 会把 `S.code.id` 换成该符号并重渲染，于是高亮与滚动一起到位；点的还是同一个符号才跳过重渲染。

### 影响面分析（对应上游 Diff Impact）

图里每条边都有方向，`D.byNode` 里每条邻接记录形如 `{ e, dir, other }`，一次遍历就能回答两个问题：

| 方向 | 问题 | 取 `dir` |
|---|---|---|
| `up` | 「改了我，谁会受影响」 | `in` |
| `down` | 「我依赖了谁」 | `out` |

- `impactOf(id, hops)` 逐层扩展，返回 `{ up: Map<id, 层数>, down: Map<id, 层数> }`；**必须传 `hops`**（详情卡固定 3 层）。
- `contains` 边一律跳过：文件包含函数是结构关系，不是变更传播关系；算进去会让「改一个文件 = 全部符号受影响」，信号被噪声淹掉。
- **`calls` 边是影响面的主信号**：`up` 第一跳就是「谁调用了我」。以前只抽 `contains/imports`，函数的上游永远是空集合，影响面和详情里的「被动调用」都没东西可显示；现在 `impactOf` 能一路从函数 → 调用方函数 → 调用方文件。
- 交互：选中节点 → 顶栏「聚焦」/ 详情卡动作 → `S.focus`；`selContext()` 算出 1 跳邻域，域外节点透明度压到 ~14%，`Esc` 或「项目概览」清空。
- 差异叠加：`ua.py diff` 写出的 `diff.json` 只认两个字段——`changed`（改动文件，红环 `#e05252`）与 `affected`（与改动节点相邻的文件，琥珀环 `#d4a030`）；页面顶部横幅显示「已修改 N · 受影响 M」，`D` 键或顶栏按钮开关。

> **必须排除 `contains`。** 「文件包含函数」是结构关系，不是变更传播关系。算进去的话，改动一个文件会把它的所有符号都标成受影响，噪声直接压过信号。

### 加权模糊搜索（`scoreNode`）

不做 embedding（离线、零依赖、不建索引），做实打实的**分词打分**。分数是**互斥阶梯**，命中即返回，不再叠加：

| 命中位置 | 分数 |
|---|---|
| 名称完全相等 | 100 |
| 名称前缀 | 90 |
| 名称词边界 | 85 |
| 名称包含 | 78 |
| 标签包含 | 62 |
| 路径包含 | 54 |
| 摘要包含 | 44 |
| 名称模糊子序列（`usrsvc` → `userService`） | 32 |
| 路径模糊子序列 | 18 |

结果按分数取前 24 条列进下拉，`↑↓` 选择、`Enter` 打开；画布同步把非命中点压暗。

### 语义搜索（`semanticScore`）

第二条打分通道走**中文同义词展开**，不是向量检索：

1. `SYNONYMS` 是「中文意图 → 英文词根」词表（认证→auth/token、扫描→scan/crawl、校验→validate…）。
2. `synonymsFor(q)` 除了精确命中词表，还会在查询里**包含**某个词表 key 时展开它——所以「扫描项目」这种带修饰词的中文问句不会整片 0 命中。
3. 四路加权：名称 34 / 标签 18 / 路径 10 / 摘要 9，上限 100。

新增中文概念时**只改 `SYNONYMS`**，两个打分函数会自动获益；不要另起一套关键词表（那正是重复模块）。

### 视角档位（overview / learn / deep，对应上游 Persona-Adaptive UI）

`S.persona`（默认 `learn`）不是换个名字，而是切一整套渲染参数，配置集中在 `PERSONA_CFG`（05-draw）：

| 档位 | 节点集 | 边集 | 标签 | 详情侧栏 | 相机 |
|---|---|---|---|---|---|
| 概览 overview | 仅文件级（隐藏 `function`/`class`） | 只留模块依赖：`contains` 与 domain 边收起 | 只标文件/文档/服务/配置，预算 180 | 摘要 + 类型分布；成员列表与影响面折叠，附「切到学习/深入」提示 | 自转 ×0.55 |
| 学习 learn | 文件 + 类/函数（`FN` 仍可关） | 全部 | 预算 320 | 成员列表 + 路径追踪 + 学习面板（导览） | 自转 ×1 |
| 深入 deep | 全量 | 全部 | 预算 560，符号名也参与标注（雾化阈值 0.16 → 0.06） | 额外显示「被依赖 / 依赖」计数，追踪默认 3 层 | 切档推近 ×1.12，自转 ×0.2 |

切档会落「详情粒度 + 函数开关 + 追踪层级」，然后 `layoutForView` + `fitView()`。`personaCfg()` 同时被 `isVisible` / `edgeVisible` / `drawNodeLabels` / `cameraStep` 共用——**禁止在别处再写一份 `S.persona === "overview"` 判断**，否则三档又会退化成看起来一样。

### 源码查看：语法高亮（零依赖）

按行 tokenize，六类 token：`comment / string / number / keyword / type / fn`。

- **必须从第 1 行开跑 tokenizer**，跨行块注释用 `{ inBlock }` 状态在行间传递。窗口化渲染（±140/200 行）时只跳过「渲染」，不能跳过「扫描」，否则从中间截断时块注释会整段错位——这是唯一容易翻车的地方。
- `#` 只在 hash 系语言（`py/sh/rb/yaml/toml`）算注释。无条件把 `#` 当注释会吞掉 `this.#field`。
- 先 `escapeCode()` 转义 `& < >` 再拼 `<span>`，**绝不能把源码当 HTML 插进去**（测试里有 `<script>` 断言）。

### 引导式导览（Tour Player）

`tour` 数组 + 播放器状态（`tourIndex` / `tourSet`）。

- 进入某步：`selected = 该步第一个 nodeId` → `focusOn()` 把相机转过去 → `target.dist ≤ 1200` 拉近
- 当前步骤节点画金色呼吸环，其余节点压到 26% 透明度，形成「聚光灯」
- 底部控制条：`‹ n/N › ✕`；方向键 `←/→` 翻页，`Esc` 退出
- 侧栏顶部同步显示步骤卡片，卡片里的节点可点
- **进导览前先存档**（`tourBackup = { activeLayer, activeCommunity, zoom, sel, hideLayers }`），退出时先 `fitView()` 再把这几个值盖回去。老版本只做了「进入时按步骤设置筛选」没有「退出时恢复」，于是导览结束只剩几个文件、筛选栏还是导览的状态——这是 bug，不是设计。

> 导览和影响面都会压暗画布，两者同时开要有个优先级：`impact` 先算，`tour` 只在非暗节点上再乘。否则透明度会被乘两次，图直接黑掉。

### 面包屑

`层 / 文件 / 符号` 三段，文件层可点击回到文件节点（id 规则 `file:<path>`）。

只在 `node.type !== "file"` 时插入文件层，否则文件节点会自己套自己。

### 悬停提示（自定义 tooltip）

图标按钮只靠图形表达含义太含糊，原生 `title` 又有 ~1s 延迟、不能控制位置、深色背景上对比差。统一换成一层自绘浮层：

- 全局只建一个 `#tipLayer`（`position:fixed`，`pointer-events:none`，玻璃拟态），事件委托在 `document` 上：`pointerover` 找最近的 `[title]` → 把 title 暂存到 `data-tip` 并**摘掉 `title`**（阻断系统 tooltip）→ 写入浮层并定位在元素下方 7px，空间不够翻到上方，左右夹在视口内。
- `pointerout`（含移到子元素）/ `mousedown`（捕获阶段）/ `wheel` / `scroll`（捕获）/ `keydown` / `resize` 一律收起，并把 `title` 原样还回去——**浮层永远不会挡点击、不会残留**。
- 所有按钮、图标、chip 只要写了 `title` 就自动获得该提示，新增按钮无需额外注册；`t()` 里已有 zh/en 两份文案，切语言后下一次悬停即生效。

### 领域视图（第二个主视图 = 模块调用图）

**层 → 文件夹 → 文件 三级折叠的模块图，不是「一层把文件全铺开」的列表**。一屏先看层级，点开才看文件。

- 层级：`层泳道（band）` → `文件夹组框（group，按 dirname 归并）` → `文件卡（card = MODULE_TYPES 节点）`。函数、类等符号仍归到所属文件（`moduleIdOf`），所以卡片数 = 模块数，不重复。
- **默认全部收起**（`S.domainCollapsed`）：泳道里只有一个个文件夹框，框上标 `文件夹名 · N 文件 · M 调用`；点框（或框头 `▸`）展开成文件卡，再点收起。收起态下所有进出这个文件夹的边聚合到框上（`w` = 次数），所以「外部和它怎么连」始终看得见；展开后才出现文件级细边。
- 泳道头另一个 `▾` 折叠整层（`layer:<id>`），适合先关掉文档/配置层。工具栏有 `全部收起 / 全部展开 / 复位`。
- 排布：泳道按「有跨模块调用的层靠前，空层沉底」排序；层内组框两列（窄屏一列），组内卡片按估计宽度排 2–6 列，列数由 `boxW` 反推，不用猜屏幕。**展开的文件夹框按实际内容定宽**（`usedCols = min(innerCols, 文件数)`，不再一律占满整列），组框/泳道框都从子元素的最外圈重算包围盒（`group = bbox(cards) + 标题条 + 内边距`，`band = bbox(groups) + 层头 + 内边距`）。
- 边：非 `contains` 的节点级边折叠成模块对 `A→B`（`w` = 次数，线宽/透明度随 `w`），按 `anchorOf` 取框边锚点画二次贝塞尔；两端分层色渐变。
- 卡片内容：文件名（`fitText` 像素截断）、路径、右侧 `←入度 →出度`、左侧层色条；选中/悬停/追踪各自换描边色，来源卡与目标卡各带一个小三角。
- 框体随内容自由伸缩：文件拖出去多少，组框就长多少；向外拖还会**逐级撑大**外层的文件夹框、泳道框；向内拖回来自动缩到「所有内部框的最外圈边界」，不留多余空白。卡片坐标只锚定排版原点（`gx/gy`）+ 自身偏移，**不引用 `g.x/g.w`**，否则「框按卡片撑大 → 卡片坐标又跟框走」会形成正反馈，拖一下抖三下。
- 交互：拖卡片写 `S.modOff[id]`，**不再用冻结框夹住**——框始终包住卡片，所以「文件只会在框里」是结果而不是限制；**组框整块可拖**（`S.groupOff[key]`，折叠框没有子卡片也能挪、框和卡一起走），拖层头/层内空白 = 拖整层（`S.layerOff[layer]`，层头 + 层内所有组同步移动）；只有标题条触发「点击展开/收起」；拖空白平移 `S.domainPan*`；**滚轮 = 以鼠标为中心缩放 `S.domainZoom`（0.3–2.5）**，`Shift+滚轮` 横向平移；`+ / -` 与工具栏 `＋ / －` 同步；`双击卡片` = 钉住复位 / 未钉住开源码，`双击组框` = 展开收起。层头与组头右侧的 `⠿` 是「可拖」提示。
- 三级拖动互相独立：`S.modOff`（文件，框跟着长）/ `S.groupOff`（文件夹，框与卡片同步）/ `S.layerOff`（层，层头与整层同步）；三者都只是偏移，**不参与分组计算**，所以层级关系（`groupOf` / `layerOf`）永远不变。复位按钮会同时清空三者。
- 命中测试走 `domainHit(x, y)` 的矩形（含 4px 外扩，卡片优先于组框），**不走透视投影**；命中结果带 `kind: "card" | "group" | "layerhead"`。
- 布局缓存在 `D.domCache`（键 = `domainVer` / 画布宽 / 偏移快照，**缩放不参与**——缩放是纯相机变换，若参与重排，每滚一格滚轮列数都会重算，框就随缩放变形了）；1198 个模块的项目单帧绘制约 25ms。
- 数据源：优先沿用 `domain.json` 的层名（没有就用图的 layers）；`domain.json` 缺失时这个视图照样有内容，不会空白。

### 知识视图（第三个主视图 = 社区球）

社区不是「堆在一起的圆点」，而是**一颗颗半透明玻璃球**，球里装着该社区的节点。

- 球心按 Fibonacci 球面分布（`R = 250 + 96*sqrt(k)`），半径按 `cbrt(节点数)` 增长并夹在 `62–152`，所以 2 个节点的社区不是个点，166 个的也不会吞掉画布。
- 球与球之间做 90 轮斥力松弛（`min = Ra+Rb+40`），保证不重叠。
- 球体绘制：投影球心 → 径向渐变填充（`S.sphereAlpha`，默认 0.14）→ 球壳描边 → **两条经纬椭圆**（横椭圆扁率跟随俯仰角），换视角时一眼能看出是球而不是圆。
- 节点在球内按 `r = R * 0.82 * sqrt(t)`（`t` 为该社区内的均匀分位）+ 黄金角螺旋分布，落位前对邻里做 `minGap` 松弛，**尽量铺开又不挤成一团**；拖动时被夹在 `R*0.92` 内，永远出不了球。
- 拖球：**点击模式下**直接拖球体任意位置（球心 + 全部成员节点一起走，`r*0.92` 内夹住节点）；**抓手模式下** `Alt+拖` 或拖球壳边缘（`r-15` 内的环带）才能搬球，其余位置是转相机；拖球内节点 = 只动那个节点（点击模式）或先选中再拖（抓手模式）。
- **球内粒子有惯性**：拖动球体时成员节点不会像贴纸一样硬跟着走——目标点随球移动，粒子只被带 `72%`，剩余落差由弹簧追（拖拽中 `k=0.15`），所以球突然加速/停下时粒子会向后甩、再荡回来；出界即撞球壁反弹（`r > R*0.9` 贴壁并把径向速度反向 `×1.55`、乘 `0.86` 损耗），松手后收紧弹簧（`k=0.21`）约 1–2 秒平息并脱离物理。只标记当前被拖球里的最多 `700` 个节点（`SPH_MAX`，超出按步长抽样），因此 8000 节点的知识图拖起来也不掉帧；这些节点在 `stepPositions` 里被跳过，不会和全局云团物理重复积分。
- 透明度滑块在画布左下 `#sphereCtl`（`2%–55%`，即时生效，不重排）——**只在知识视图出现**，别在筛选面板里再放一份。
- 社区标签 = 层名或 `社区 NN` + 节点数，画在球顶外侧。

### 两种交互模式（抓手 / 点击，快捷键 `h`）

相机条上的 `✋ 抓手 / ☝ 点击` 切换 `S.interact`，解决「想转视角」和「想摆布局」这两件互相打架的事：

| 模式 | 左键按在节点/卡片上 | 左键按在空白 | 想临时切模式 |
|---|---|---|---|
| `grab`（默认） | 转相机（和拖空白一样） | 转相机 | 按住 `Ctrl` = 临时点击模式 |
| `select` | 直接拖这个节点 / 卡片 / 知识球 | 转相机（不会误拖） | 按住 `Ctrl` = 临时抓手模式 |

- **不需要先点一下再拖**：点击模式下按下即拖（`drag.mode = "node" | "sphere" | "module"`），松手位移 ≤6px 才算单击选中。
- `Ctrl` 是**按下时判定**的瞬时开关（不是切换锁）：`grab = (S.interact !== "select") !== ctrlKey`，松手立刻恢复原模式。
- 模式只影响「按下落在什么上」，不影响滚轮缩放、`Shift/中键` 平移、领域图命中测试。
- 状态存在 `S.interact`，切换即 `sync()` 重绘芯片；`tests/interact_check.mjs` 用真鼠标事件覆盖：抓手拖=转、点击拖=移、空白拖=转、`Ctrl` 临时反切、知识球可拖。

### 拖拽、惯性与相机

| 操作 | 行为 |
|---|---|
| 拖空白（结构/知识图） | 转相机：`CAM.yaw += dx*0.0040`，`pitch` 夹在 `±1.15` |
| 松手 | 惯性：`spin` 角速度逐帧 `*0.915` 衰减，最大 `0.05 rad/帧`，不会一转好几圈 |
| 拖节点 | 点击模式：按下即拖；抓手模式：先在空白处转视角，要拖节点就按 `Ctrl` 或切模式。屏幕位移 → 世界位移（相机基向量 `right=(cos yaw,0,-sin yaw)`、`up=(-sin yaw*sin pitch, cos pitch, -cos yaw*sin pitch)`，除以该深度的投影缩放）；同时写 `px/py/pz`，拖动即时跟手 |
| 拖卡片/球 | 见上两节，都不改相机 |
| `Shift+拖` / 中键拖 | 平移画面（`CAM.vx/vy`） |
| 滚轮 | 缩放 `CAM.zoom`（0.3–4）；领域视图是围绕指针缩放 `S.domainZoom`（`0.3–2.5`），`Shift+滚轮` 横向平移 |

惯性只在**空闲时**叠加自转，避免惯性、缓动、自转三者打架。

**自转只看「有没有在拖」**：`S.sel`（选中节点）、打开代码面板、导览激活都会让自转停下——但选中本身不再永久停转（老版本选中一次就再也不转，是真 bug）。相机逻辑抽成 `cameraStep()`，`frame()` 只负责调度，`tests/test_viewer.mjs` 直接驱动它验证「选中后仍在转」。

### 云团物理（结构图 / 知识图）

节点不是硬贴在布局坐标上，每帧在 `px/py/pz` 附近做一层轻量物理（`stepPositions(dt)`，§C1b）：

- 弹簧：`k = 0.11` 拉回布局位置 `x/y/z`；阻尼 `0.87`；`v` 夹在 `±5`，远点不会被弹飞。
- 漂移：振幅 `0.11`（≤400 节点）/ `0.05`（>1200 节点），随 `sin(t*0.0013 + i*1.7)` 缓慢呼吸，像星云而不是静止点阵。
- 碰撞：按 26 单位网格采样邻近点，最小间距 `max(2, r*0.35)`，重叠时沿连线推开——这是「点不糊成一坨」的关键。
- **拖动避让**：只有「在拖某个节点」时生效（`drag.mode === "node"`）：取它的一跳邻居（`neighborsOf` 的邻接表，最多 80 个），距离 `<78` 就沿连线把邻居的目标位置推开 `(78-d)/d*0.2`，同时轻推 `px/py/pz` 一半距离——松手即停，不引入新的常驻物理开销。
- **球体粒子**：知识视图拖球时走独立的小物理（`SPH_LIVE`），与云团物理互斥，见上一节；被标记的节点在全局物理与通用缓动里都被 `continue` 跳过，避免二次积分导致永不静止。
- 代价控制：节点 > 2600、正在拖、增量布局进行中（`LAYOUT`）、领域视图时整段关闭，保证大图仍有可交互帧率。

### 两种点击模式（结构图的「普通 / 路径」）

右上相机控制条上的 `普通 / 路径` 两枚 chip（快捷键 `c`）切换 `S.clickMode`：

- **普通模式**：单击 = 选中 + 看详情；再拖才移动节点。
- **路径模式**：单击把节点依次压入 `S.pathNodes`（最多 12 个）。端点（第一个和最后一个）**同时点亮自己与一跳邻域**，中间点**只点亮自己**；链上相邻节点之间的边用白色 `2.1px` 高亮，端点画白环、中间点画强调色环。
- `pathHotSet()` 每帧现算（不缓存）：`{ all, ends, nodes, edges }`，所以改链、拖点、转相机都即时正确；清空（空点/Esc/再按 `c`）立刻恢复全亮。
- 该模式与「路径追踪」（`S.trace`）互不影响：追踪是数据驱动的上下游面，模式是手点的链。

### 路径追踪（点节点 → 一级一级向外高亮）

点击领域图/知识图的节点（或在详情面板点「路径追踪」）→ `S.trace = { id, up, down, open, chainIds }`：

1. **画布**：以当前节点为中心，向上游（`up` 层）染琥珀 `#ffb861`、向下游（`down` 层）染青 `#6cc4ff`；点击某条路径后，链上节点染金 `#f6d48a`；未命中的节点与边淡出。领域视图自动按**模块**追踪（节点先归到模块，再在模块图上展开），结构/知识视图按节点追踪。
2. **详情面板**（`traceHtml`）：上下游层级各一个步进器（0–9，默认 2）；`上游 N · 下游 M` 计数；「经过此节点的路径」可折叠列表（默认展开），每行是 `入口 → …N… → 出口` 的压缩链，点一下就把该链高亮到画布上。
3. **路径列表**：`chainsThrough(id)` 在节点图上做「一路走到没有入边/出边」的 DFS；`moduleChainsThrough(id)` 在模块图上做同样的事。链里一定包含当前节点本身（`ids` 至少两端），同类链去重，最长 9 段，最多 20–24 条。
4. `Esc` 或面板上的 `✕` 清除追踪；切换视图保留追踪（同一 id 仍然有效）。

### 路径查找弹窗（模糊输入 + 类型筛选）

不再是两个 `<select>`：

- 起点/终点各是一个输入框，输入即匹配（复用 `scoreNode` 打分，`pathMatches(q, type)` 取前 8 条），下拉点选后字段回填节点名 + 类型徽章。
- 类型 chips：`全部 / 文件 / 类 / 函数`（`S.pathType`），先把候选池收窄再打分。
- `Enter` 选中第一条建议，`Esc` 关闭建议；选满两端后「查找路径」才可点，结果仍是逐节点 + 边类型的纵向列表。
- `S.pathFrom / S.pathTo` 存 id（不是显示名），改主题/语言/尺寸都不会丢。

### 性能上限

布局分档（`relaxCloud`）：迭代数 `30 / 44 / 80 / 140 / 240`（>3000 / >1500 / >900 / >420 / 其余），斥力邻居采样 46–72。

**超过 1200 节点不再同步跑完**：`LAYOUT` 变成增量任务，`stepLayout(6ms)` 每帧只迭代 6 毫秒，底部显示「正在排布 N%」，期间画面照常可转可缩放；`finishLayout()` 才把 `x/y/z` 写进 `px/py/pz` 并 `fitView()`。所以「打开就白屏几秒」变成了「先看到球，再慢慢张开」。

| 规模 | 结构图 | 知识图 | 领域图 | 说明 |
|---|---|---|---|---|
| 205 节点 | 1–2ms | 1–2ms | <1ms | 全量松弛 + 全部辉光 |
| 2000 节点 | ~6ms | ~18ms | ~8ms | 辉光 LOD 开启（>2200 才关） |
| ≈8850 节点 / 34k 边（deer-flow 实测，关系边默认隐藏） | 27–40ms | 36–46ms | 3–6ms（收起）/ 64–89ms（全展开） | 布局总 CPU 约 0.6s（分 6ms/帧），领域 163 组、1500 条聚合边；点选后带 281 条入边约 50ms |

大图的三处关键优化（改动前结构图 45ms、知识图 239ms）：

- **边合批**：按 `(关系类别色, 透明度档)` 把上万条 `moveTo/lineTo` 收进一个 `Path2D` 循环再一次 `stroke()`，逐条 `stroke` 是卡顿元凶（类别色只有 7 种，比层色 12 种更省）。
- **辉光 LOD**：`shown.length > 2200` 时非重点节点不画 96px 贴图，知识图更狠——按颜色分桶画 2px `fillRect`（`fillStyle` 切换从 8k 次降到 7 次）。
- **标签配额**：90 / 180 / 320 条（按节点数），优先给选中/悬停/搜索命中/文件级节点，其余靠悬停 tooltip。
- **calls 边抽稀**：`calls` 超过 8000 条时按步长抽样绘制（`e._thin`），选中/追踪/路径高亮的那几条永不抽稀。数据、查询、影响面都不受影响——只是上万条同色细线在 8k 节点上本来也只是一层雾，少画 2/3 反而更清楚。

`relaxCloud` 顶部的注释就是这个上限的登记处。要再快先换 Barnes-Hut 或 WebGL。

### 扩展点

| 想改什么 | 改哪 |
|---|---|
| 配色 | `LAYER_PALETTE`（12 色，按层索引取） |
| 类型中文名 | `TYPE_LABELS` |
| 节点大小 | `TYPE_SIZE` |
| 自转速度 | `cameraStep()` 里的 `CAMT.yaw += 0.0012` |
| 拖拽灵敏度 / 惯性 | `bindPointer` 里的 `0.0040` / `0.0028` / 衰减 `0.915` |
| 云团物理手感 | `stepPositions` 的 `k=0.11` / 阻尼 `0.87` / 漂移振幅 |
| 模块卡片尺寸 / 列宽 | `CARD_W` / `CARD_H` / `CARD_GX` / `CARD_GY`，组框列数由 `boxW` 反推 |
| 泳道排序规则 | `domainLayout` 里的 `layerList.sort(...)` |
| 领域图默认展开 | `groupCollapsed()` 的默认值（现在是「默认收起」） |
| 社区球半径 / 透明度 | `layoutKnowledge` 的 `g.R` 公式、`S.sphereAlpha` |
| 路径深度上限 | `chainsThrough` 的 `maxLen 9` 与 `cap` |
| 雾化强度 | `draw()` 里的 `near` / `far` |
| 标签策略 | `drawNodeLabels` 的 `maxLabels` 与 `important` 判断 |
| 符号辉光 | `drawStructural` 里的 `glow` / `core` 系数 |

**改完必须跑** `node tests/test_viewer.mjs`（用最小 DOM 桩跑两帧主循环），它挡得住 90% 的「打开是白屏」事故。

---

## 7. Agent 侧工作流（对齐上游 9 个命令）

上游是 Claude Code 插件，用 9 个斜杠命令覆盖不同场景。本 skill 只有一条 `/understand` 主流程，其余能力**由你按下面的步骤现场完成**——脚本负责确定性数据，推理和写文件归你。

| 上游命令 | 本 skill 的做法 | 依赖 |
|---|---|---|
| `/understand` | §3 七阶段主流程 | `ua.py scan/extract/assemble/validate` |
| `/understand-dashboard` | `ua.py render` | 同上 |
| `/understand-diff` | `ua.py diff` + 影响面 | git |
| `/understand-explain <path>` | §7.1 单点深读 | 图 + 内嵌源码 |
| `/understand-onboard` | §7.2 入职导览 | `tour` |
| `/understand-chat <Q>` | §7.3 图谱问答 | 图 + 摘要 |
| `/understand-domain` | §7.4 业务域反推（降级） | 层 + tour |
| `/understand-knowledge <wiki>` | §7.5 知识库模式 | 同一套节点/边契约 |

### 7.1 单点深读（对应 `/understand-explain`）

触发：「讲讲 X 文件 / 函数」「X 是怎么实现的」。**不写文件**，除用户要求。

1. 在 `knowledge-graph.json` 里按 `name` / `filePath` 定位节点；命中多个就列出来让用户选。
2. 取出入边：**入边优先**——调用方才是理解的入口，先讲「谁在用它」。
3. 读源码对应行段（`line` 起 30–40 行），核对摘要与代码是否一致。不一致以**代码为准**，并在报告里标一句「摘要与实现有出入」。
4. 固定四段输出：**它是什么 / 谁在调它 / 它依赖谁 / 改动风险**。
5. 风险只讲结构（扇入扇出、是否在导览关键路径），不编业务后果。

### 7.2 入职导览（对应 `/understand-onboard`）

1. 读 `tour`（已按依赖排序），每步展开：标题 / 为什么先看它 / 关键节点 id / 一句话要点。
2. 写 `<UA_DIR>/ONBOARDING.md`，三节：**30 分钟路线**、**常见改动入口**、**术语表**。
3. 术语表只允许用节点 `tags` 和 `summary` 里的词，**不许自造**。
4. 每节末尾挂节点 id，方便读者回图里点。

### 7.3 图谱问答（对应 `/understand-chat`）

1. 把问题拆成关键词，用渲染层同一套打分（名称 > 路径 > 标签 > 摘要）选 3–5 个**种子节点**。
2. 从种子做 2 跳 BFS（正反向都走），收集子图。
3. 只回答「子图 + 摘要 + 源码」能支撑的部分，每条结论后挂节点 id 作为证据。
4. 子图覆盖不到就明说「图里没有这部分」，**不要用常识补全**——这是与普通问答的核心区别。

### 7.4 业务域反推（对应 `/understand-domain`，降级实现）

上游有独立 `domain-analyzer` agent 产出 `domains / flows / steps`。本 skill **不扩展 knowledge-graph schema**，改为：

1. 以 `layers` + `tour` 为骨架，沿调用链串出 3–5 条「主干流程」。
2. 每条写成 `入口 → 中间步骤 → 落库/输出`，节点用真实 id。
3. 存进 `<UA_DIR>/domain.json`（**独立产物**），并在报告里注明「推断结果，非上游 schema」。

```json
{
  "domains": [
    {
      "id": "auth",
      "name": "认证",
      "description": "登录、会话、权限校验",
      "steps": [
        { "name": "登录入口", "nodeIds": ["endpoint:POST /login"] },
        { "name": "校验凭据", "nodeIds": ["function:src/auth.ts:verify"] },
        { "name": "写入会话", "nodeIds": ["function:src/auth.ts:issueToken"] }
      ]
    }
  ]
}
```

**硬约束**：`steps[].nodeIds` 只能写图里真实存在的 id（否则查看器那张卡片会点不动）。写完记得重跑 `render`，输出里会打印「领域视图：N 个域」。

### 7.5 知识库模式（对应 `/understand-knowledge`）

节点/边契约不变，只换语义映射：wiki 页面 → `document` 节点，`[[wikilink]]` → `references` 边，分类 → `layer`。脚本无需改动，直接 `assemble`。社区聚类可用 `layers` 近似（按链接密度分组），不要另起 fields。

### 7.6 上游有、我们故意不做的

| 能力 | 原因 | 升级触发条件 |
|---|---|---|
| tree-sitter 精确 AST | 零依赖约束 | 用户要求支持 C++ 宏 / TS 泛型全量符号时 |
| 增量 fingerprint | 全量重建足够快（205 节点 ≈ 1s） | 单次 > 30s 或用户抱怨 token 消耗 |
| post-commit hook 自动更新 | 侵入用户仓库 | 用户明确要求「提交后自动刷新」 |
| MCP server | 单文件 HTML 已够用 | 需要被其他 agent 程序化查询时 |
| 语义向量搜索 | 需模型与索引 | 用户反馈关键词搜不到时先加同义词表 |

---

## 8. 规模策略

| 文件数 | 读源码方式 | 说明 |
|---|---|---|
| ≤ 20 | 你串行读 | 最快、最省编排开销 |
| 20–300 | 每批一个 subagent，≤ 5 并发 | 每批 ≤ 25 个文件，只回传 `semantic.<n>.json` |
| > 300 | 先门禁：要目录范围或 `--exclude` | 全量扫描 token 消耗极大，必须让用户先做减法 |

`importMap` 和符号由脚本产出，**不要**让 subagent 重新推导 import——那是重复劳动，也是漂移之源。

---

## 9. 失败处理

| 情况 | 动作 |
|---|---|
| subagent 失败 | 同 prompt 重试一次；再失败记 `$PHASE_WARNINGS`，跳过该批 |
| 脚本退出码 `2` | 前置产物缺失（多半是跳了 `scan`/`extract`），按提示补跑，别猜 |
| 校验 `issues` 非空 | 回到 `semantic.json` 修（多为节点 ID 写错），再跑 `assemble` |
| 任何阶段失败 | **保留上一版 `knowledge-graph.json`**，在最终报告里点名失败的阶段 |

**绝不静默吞错。** 每个失败都必须在最终汇报里可见。

---

## 10. 反模式

| 反模式 | 为什么错 | 正确做法 |
|---|---|---|
| 把 `summary` 写成文件路径 | 等于没写，图变成文件浏览器 | 说清「是什么 + 连到谁」 |
| 给每个函数都建节点 | 图爆炸，查看器卡死 | 只建顶层与类成员 |
| 手改 `knowledge-graph.json` | 下次 `assemble` 直接覆盖 | 改 `semantic.json` 重跑 |
| 用 LLM 猜 import 关系 | 与脚本结果冲突、不可复现 | 用 `scan-result.json` 的 `importMap` |
| 跳过 `validate` 直接汇报 | 悬空边进图，查看器点开是空的 | 校验不过不汇报 |
| 一上来就通读实现细节 | token 烧光，图还没建 | 先建图，细节留给 `/understand-explain` |
| 把当前状态镜像到 `body` 的 `data-*` 上，又用同名属性做点击委托选择器 | 任何冒泡到 `body` 的点击都会「命中」那个属性，事件被提前吞掉：浮层、菜单、文件树、导览按钮全都会点了没反应（v6 真实踩过，表现为「下一步」点击无效） | 委托选择器不要和 `body`/`html` 上的状态镜像同名；`hit()` 里显式排除 `document.body` 与 `document.documentElement` |
| 用 `?onboard=off` 之外的「记忆」判断引导是否需要显示 | `localStorage` 里一旦留下 `ua-onboarding-dismissed-v1`，浮窗就再也不出现，看起来像坏了 | 想再看一次用 `?onboard=force`；排查时先清这个 key |

---

## 11. 汇报前自检

- [ ] `knowledge-graph.json` 存在且 `validate` 退出码为 0
- [ ] 每个文件节点都有**非兜底**的 summary
- [ ] `dashboard.html` 里搜不到 `/*__UA_GRAPH__*/null`（说明注入成功）
- [ ] 导览步骤指向的节点都真实存在
- [ ] 层数 ≥ 2 时，各层颜色两两不同（`layerColor` 断言已覆盖）
- [ ] 图例能分别关掉「分层」与「函数 / 类」两组，且关掉后不留悬空边
- [ ] 图例与说明面板都能折叠，且没有原生的白色滚动条凹槽
- [ ] 点开任一文件节点，「查看源码」能弹出代码面板并高亮目标行（不依赖系统协议）
- [ ] `render` 输出里能看到「已内嵌 N 个源文件」，且 N > 0
- [ ] 选中任一文件节点 →「分析影响面」，HUD 出现上下游计数且画布确有分色
- [ ] 搜一个**模糊词**（如 `usrsvc`）能命中驼峰命名，说明打分没退化成 `includes`
- [ ] 三档确有不同的「节点数 / 边数 / 标签密度 / 侧栏」：概览 44 节点 9 边，学习/深入 205 节点 170 边（deep 还有度数与更密标签）
- [ ] 代码面板里关键字 / 字符串 / 注释**有三种颜色**（纯灰说明高亮没生效）
- [ ] 跨行块注释（`/* … */`）跨行后仍然整段是注释色
- [ ] 点「导览」能从第 1 步走到最后一步，相机每步都动，`Esc` 能退出
- [ ] 「领域图」第一眼是**层 → 文件夹**的两级框架（文件夹框标 `N 文件 · M 调用`），不是一屏文件；点框才展开文件卡，再点收起，收起时进出该框的边聚合成一条
- [ ] 领域图三级都能拖：文件卡（拖到哪儿框长到哪儿，向内拖自动缩回，始终包在框里）/ 文件夹框（折叠态也能整框挪，框和卡一起走）/ 层头（整层挪），层级关系不变；拖空白平移，滚轮/`＋－`能缩放（`0.3–2.5`），`复位`清空所有偏移
- [ ] 「知识图」是**半透明球体**：球壳 + 两条经纬线，节点在球内**尽量铺开**（不是挤在球心一团），球与球不重叠，左下角滑块能调透明度（`2%–55%`）
- [ ] 知识图里拖球内节点会在球内侧停住（不出球）；点击模式下拖球体任意位置能整颗球搬家（抓手模式下是 `Alt+拖` / 拖球壳）
- [ ] 拖知识球时内部粒子**不会像贴纸一样硬跟**：会滞后、向后甩、撞到球壁反弹，松手 1–2 秒内回位且不残留抖动
- [ ] 结构图/知识图默认是**抓手**：按住节点拖动 = 转相机；点 `✋/☝` 芯片或按 `h` 切**点击**模式后，按下即拖节点（不必先选中）；两种模式下按住 `Ctrl` 都能临时反切
- [ ] 选中节点后**自动旋转还在转**（`⟳` 开着时），打开代码面板/导览才停
- [ ] 节点有**云团般的轻微漂移**（>2600 节点或拖动时自动关掉），不是死板的点阵
- [ ] 结构图右上 `普通 / 路径`（快捷键 `c`）可切：路径模式下依次点三个节点，端点点亮自身+邻域、中间点只亮自己，节点之间的连线变白加粗
- [ ] 结构图/知识图的连线**按关系类型分色**（青绿 imports / 琥珀 calls / 蓝 dataflow / 紫 dependency…），筛选面板的「边类别」圆点同色
- [ ] 点领域图任一模块 → 该模块上游染琥珀、下游染青，侧栏「路径追踪」列出经过它的模块路径，点一条路径链上节点染金
- [ ] 已有图的项目走「先读图」入口：`query stats` 的 `graph` 行给出图龄与新鲜度，`ls → outline → show` 能回答结构/入口/谁在调用它，全程**没有**整读 `knowledge-graph.json` 或先翻源码\n- [ ] 领域图框体贴合内容：展开框按实际列数定宽（不占满整列），卡片拖出/拖回时组框与泳道框逐级扩大/缩回，滚轮缩放只改变大小、不改变框的相对位置
- [ ] 点「导览」走到最后再退出，**层级筛选/社区/缩放回到进入前的状态**（不是只剩导览那几个文件）
- [ ] 代码面板左侧章节点了会**滚到该章节起始行**（不是只高亮）；面板开着时点画布其他符号，面板立刻换文件并滚到位
- [ ] 右侧详情栏 `›` 能收起（画布变宽、右缘留 `‹` 把手），展开后选中的节点和滚动位置还在
- [ ] 悬停任一图标按钮 0.3s 内出现**自定义浮层提示**（不是系统 tooltip），移开/按下/滚动立刻消失
- [ ] 拖一个节点时会看到**邻居被挤开**（只动一跳邻居，松手即停）
- [ ] 8142 节点的图打开后底部出现「正在排布 N%」，期间能转能缩放，排布结束后自动 `fitView`，不白屏不冻结
- [ ] 大图（>3500 节点）打开时**节点清晰可见**（不是只剩边和标签），关系边默认隐藏且顶部提示「关系边已隐藏」，点节点/悬停/追踪才展开它的边
- [ ] 「路径」弹窗的起点/终点是**输入框**：输入 `scan` 出建议、`Enter` 或点选回填，类型 chips（全部/文件/类/函数）能收窄候选
- [ ] 点符号节点时，面包屑的**文件层**可点，且能跳回文件节点
- [ ] `node tests/test_viewer.mjs` 通过（3D 查看器冒烟，防白屏）
- [ ] `python scripts/ua.py query stats/ls/outline/show/deps/impact/tour/search --root <项目>` 每条都能在 1 屏内出结果，且不整读 `knowledge-graph.json`
- [ ] 打开页面第一眼是**全量星云**（205 节点级别的图能明显看到辉光球壳与卫星），不是几十个孤立点
- [ ] 切到「知识图」再切回「结构图」，两边的布局各自成立，没有残留坐标
- [ ] 改窗口大小（或折叠侧栏）后画面会重新贴合，不会停在旧尺寸上留白
- [ ] 新手上手浮窗第一次打开就出现，「下一步 / 上一步 / 不再显示」都真的动（点了没反应 = 事件委托被 `body` 的属性吞了）
- [ ] 顶栏三个菜单（筛选 / 导出 / 主题）里的条目点了都生效，文件树节点点了能选中
- [ ] 右上角两个相机按钮可用：`⟳` 停/开自转，`⤢` 回到初始视角
- [ ] 最终报告给了两个产物的**绝对路径**

---

## 12. 与 `codebase-deep-dive` 的边界

| | understand-anything | codebase-deep-dive |
|---|---|---|
| 产物 | 知识图 + 查看器 | 教学课程 + `.cdd` 知识库 |
| 目的 | **看清结构关系** | **学会并改动代码** |
| 深度 | 文件 / 顶层符号 | 逐行、执行链路、原理 |
| 何时用 | 「这仓库长什么样」「改动影响谁」 | 「我想学会它」「给我讲讲这段」 |

两者可以串联：先用本 Skill 出图定位，再用 `codebase-deep-dive` 深读关键节点。

---

## 13. 自测

```bash
python "<SKILL_DIR>/tests/test_pipeline.py"   # 流水线 7 用例：全链 + 语义覆盖 + 调用关系 + 渐进查询 + 零依赖 + ignore + git diff
node  "<SKILL_DIR>/tests/test_viewer.mjs"     # 查看器：投影 / 高亮 / 导览恢复 / 影响面 / 领域层级折叠 / 社区球 / 路径模式 / 物理 / 相机 / 搜索 / 主题 / 词典
python "<SKILL_DIR>/scripts/build_viewer.py" --check   # 模板是否与 assets/viewer.src 拼出来的一致
```

`tests/fixtures/demo/` 是一个 9 文件的多语言小仓库（TS / Python / Go / Markdown / JSON），跑通它等于跑通全链。

截图脚本：`node tests/walk_shots.mjs`（三视图 + 画像三档 + 追踪 + 路径模式 + 移动端 + 引导，覆盖 `demo/preview/*.png`）、`node tests/shot.mjs`（关系配色 / tooltip / 侧栏收起 / 组框拖动）。两者都会自建 headless profile 并在结束时退出，不会碰用户已开的浏览器。

浏览器端的巡检（三视图、画像、详情档、图例、筛选、搜索、源码、影响面、路径、导出、主题、语言、导览、帮助、文件树、面包屑、状态栏、快捷键、相机、配色、交互模式、侧栏折叠、浮层提示）按 §11 清单逐条手验；可自动复现的四条用 CDP 脚本：`node tests/interact_check.mjs`（抓手/点击/`Ctrl`/球体/导览恢复）、`node tests/domain_drag_check.mjs`（三级拖动 + 夹框 + 复位）、`node tests/avoid_check.mjs`（邻居避让）、`node tests/sphere_physics_check.mjs`（拖球惯性 + 撞壁反弹 + 回位后粒子脱离物理）、`node tests/lod_check.mjs`（大图节点可见 / 关系边默认隐藏 / 点选展开 / 单帧耗时）、`node tests/domain_frame_check.mjs`（缩放不变形 / 框体贴合 / 拖出扩大 / 拖回缩小 / 组框撑大泳道）。`demo/preview/*.png` 是最近一次巡检的截图（结构图 / 领域图收起+展开+组框拖动 / 知识球 / 路径模式 / 追踪 / 路径弹窗 / 移动端 / 8142 节点大图 / 关系配色 / tooltip / 侧栏收起）。

大图验收用 `deer-flow` 那类真项目（8142 节点）：`python scripts/ua.py render <项目> --out demo/deerflow.html`，再 `node tests/perf_probe.mjs demo/deerflow.html` 通过 CDP 读「布局耗时 / 三种视图单帧耗时」的中位数，确认结构图 ≈21–24ms、知识图 ≈19–21ms、领域图 ≈5–8ms。

