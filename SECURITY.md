# Security Policy

[中文](#中文) · [English](#english)

## 中文

### 支持范围

| 版本 | 支持 |
|---|---|
| 4.x | ✅ |
| < 4.0 | ❌ |

### 报告漏洞

请不要公开提 Issue。优先使用 GitHub 的 **Security → Report a vulnerability**（私密公告），或通过仓库 Issues 私信维护者。我们会尽快确认并给出修复计划。

### 威胁模型与安全设计

本项目的定位是**离线、只读、零依赖**的分析工具，攻击面有意做得非常小：

- 运行时**不联网**；渲染出的 `dashboard.html` 内嵌全部数据，不发起网络请求。
- 流水线**只读**被分析项目，不执行其中的代码、不安装依赖、不跑构建。
- 唯一写入口是 `<PROJECT>/.ua/`，且所有产物采用「写临时文件 → 原子替换」。
- `ua.py` 只用 Python 标准库，没有供应链依赖。

### 使用注意

- `render` 会把被分析项目的**源码片段内嵌进 HTML**。分析私有/闭源仓库时，不要把生成的 `dashboard.html` 公开分享。
- 查看器对图数据做纯文本渲染（`esc()` / `textContent`），不执行节点里的内容；但仍建议只分析可信来源的代码库。
- 本工具不收集遥测。

## English

### Supported versions

| Version | Supported |
|---|---|
| 4.x | ✅ |
| < 4.0 | ❌ |

### Reporting a vulnerability

Please do not open a public issue. Prefer GitHub **Security → Report a vulnerability** (private advisory), or contact the maintainers through repository Issues. We will confirm and propose a fix as soon as possible.

### Threat model and security design

This project is deliberately an **offline, read-only, dependency-free** analysis tool with a very small attack surface:

- No network access at runtime; the rendered `dashboard.html` embeds all data and makes no requests.
- The pipeline **only reads** the analysed project — it does not execute its code, install dependencies or run builds.
- The only write location is `<PROJECT>/.ua/`, and every artifact is written via temp file + atomic replace.
- `ua.py` uses the Python standard library only; there are no supply-chain dependencies.

### Usage notes

- `render` **embeds source snippets into the HTML**. Do not publish `dashboard.html` generated from private or closed-source repositories.
- The viewer renders graph data as plain text (`esc()` / `textContent`) and does not execute node contents; still, only analyse codebases from trusted sources.
- The tool collects no telemetry.
