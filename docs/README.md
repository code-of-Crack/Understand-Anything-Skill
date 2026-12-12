# 文档

**中文** · [English](en/README.md)

| 文档 | 内容 | 适合谁 |
|---|---|---|
| [install.md](install.md) | 安装到 Claude Code / DeepSeek Harness / Cursor / Copilot / Gemini CLI / Codex 等任意可加载 skill 的 Agent；验证、升级、卸载 | 第一次使用 |
| [usage.md](usage.md) | 五步流水线、`semantic.json` 写法、`ua.py query` 八个子命令、产物与排错 | 要建图 / 要查图的人 |
| [dashboard.md](dashboard.md) | `dashboard.html` 使用教程：三视图操作、搜索、筛选、路径、导出、导览、快捷键、深链 | 打开图之后 |
| [architecture.md](architecture.md) | 流水线各阶段的契约、查看器架构、测试策略、常见扩展点 | 想改代码 / 写插件的人 |

## 60 秒快速开始

```bash
# 1) 把 skill 目录放到你的 Agent 的 skills 目录（以 Claude Code 为例）
cp -r skills/understand-anything ~/.claude/skills/

# 2) 让 Agent 分析一个项目（它会自己按 SKILL.md 走流水线）
#    「用 understand-anything 分析 ~/code/my-project」
```

不想装 skill，也可以直接跑 CLI：

```bash
python skills/understand-anything/scripts/ua.py scan  ~/code/my-project
python skills/understand-anything/scripts/ua.py extract ~/code/my-project
python skills/understand-anything/scripts/ua.py assemble ~/code/my-project
python skills/understand-anything/scripts/ua.py render  ~/code/my-project
# 然后双击 ~/code/my-project/.ua/dashboard.html
```

要求：Python 3.9+，**零第三方依赖**；Node 18+ 仅用于跑浏览器验收测试。
