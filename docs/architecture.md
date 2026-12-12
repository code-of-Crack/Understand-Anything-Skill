# 架构说明

**中文** · [English](en/architecture.md)

面向贡献者：这个项目由「确定性流水线」和「零依赖查看器」两半组成，中间只通过上游兼容的 JSON 契约耦合。

```
源码 ──scan/extract──► skeleton.json ──assemble──► knowledge-graph.json ──render──► dashboard.html
                              ▲                        ▲
                     semantic.json（Agent 写）      diff.json / domain.json（可选）
```

## 1. 三条不变量

1. **结构确定，语义靠人**：文件、符号、imports、calls 由 `ua.py` 确定性产出；摘要/标签/层/导览由 Agent 读源码后写。两者分文件存放，`assemble` 才合并。
2. **中间产物落盘**：扫描结果、骨架、校验都写 `<UA_DIR>/intermediate/`，不进上下文；`query` 只读切片，禁止整读 JSON。
3. **只读分析**：除 `<UA_DIR>/` 外不改被分析项目；渲染产物是单文件，无服务、无网络。

## 2. 目录职责

| 路径 | 职责 |
|---|---|
| `scripts/ua.py` | 唯一 CLI：`scan / extract / assemble / validate / render / diff / query` |
| `scripts/build_viewer.py` | 把 `assets/viewer.src/*.part` 按文件名顺序拼成 `assets/viewer.html` |
| `assets/viewer.src/*.part` | 查看器源码，按职责分片（CSS / 数据 / 核心 / 绘制 / 交互 / 外壳 / 详情 / 源码 / 功能 / 启动） |
| `assets/viewer.html` | 拼接产物，含 `/*__UA_GRAPH__*/null` 等占位符，`render` 时替换 |
| `tests/` | `test_pipeline.py`（流水线）、`test_viewer.mjs`（查看器逻辑）、`*_check.mjs`（CDP 验收） |

## 3. 流水线各阶段的契约

- **scan**：`{files, languages, frameworks, importMap, batches[]}`。
- **extract**：节点（file / function / class / config / document …）+ `contains` / `imports` / `calls` / `inherits` / `implements` 边。`calls` 只连确定性引用（同文件、或全项目唯一名、或调用方 import 了目标文件）。
- **semantic**：Agent 写 `{nodes: {id: {summary, tags}}, layers?, tour?}`，可拆多片。
- **assemble**：合并 → 补默认 → 归一化（去重、删悬空边、每个文件节点入层）→ 原子写出 `knowledge-graph.json` + `meta.json` + `review.json`。
- **validate**：独立复查，问题写 `review.json`，退出码 `1` 表示非致命问题。
- **render**：读 `assets/viewer.html`，替换五个占位符（图 / 根目录 / 源码 / diff / domain），输出单文件 HTML。

## 4. 查看器架构

- **渲染**：Canvas 2D + 手写透视投影，无 WebGL、无框架。结构图按「层 × 深度」批量绘制，节点按颜色/透明度分桶后 `fillRect` 批量落笔。
- **三视图**：结构图（分层球壳 + 3D 力导向）、领域图（层泳道 → 文件夹框 → 文件卡，纯 2D 命中测试）、知识图（社区球 + 球内粒子物理）。
- **布局**：领域图布局是「窗口宽度 + 三级偏移」的纯函数，缩放不参与重排；框体从子元素包围盒反算，卡片坐标不引用框坐标（避免正反馈抖动）。
- **性能**：>3500 节点且 >9000 边时隐藏普通关系边（LOD），只画选中/追踪/悬停相关边；`calls` 边超 8000 条时做确定性抽样，高亮边不抽样。
- **状态**：单一 `S` 状态对象 + `sync()` 重渲染；视图状态互相独立，切换不丢。

## 5. 测试策略

| 层次 | 工具 | 覆盖 |
|---|---|---|
| 流水线 | `tests/test_pipeline.py`（unittest） | scan/extract/assemble/validate、calls 边、query、fixture 端到端 |
| 查看器逻辑 | `tests/test_viewer.mjs`（Node） | 投影、领域布局、影响面、物理、搜索、数据契约 |
| 真实浏览器 | `tests/*_check.mjs`（CDP + headless Edge/Chrome） | 交互、领域框体、避让、球体物理、大图 LOD |
| 模板一致性 | `build_viewer.py --check` | 分片与 `viewer.html` 是否同步 |

CI 跑前两层（跨 Python 3.9/3.12、Windows/Linux）；CDP 测试需要浏览器二进制，本地按需执行。

## 6. 常见扩展点

- **新语言**：在 `ua.py` 的扫描/符号提取里加扩展名与函数/类正则；补 `tests/fixtures/demo` 用例。
- **新边类型**：`extract` 产出边 + `assemble` 权重表 + 查看器 `EDGE_STYLE` 颜色 + `query` 的关系过滤。
- **新视图**：新增 `D.xxxLayout()` + `drawXxx()` + `domainHit` 类似命中测试 + 顶部 `viewSeg` 一项。
- **新 query 子命令**：`cmd_query` 加分支即可，输出保持「一行一条、可管道」。
- **改查看器**：只改 `assets/viewer.src/*.part`，然后 `build_viewer.py`（`--check` 会拦住忘记拼接的情况）。
