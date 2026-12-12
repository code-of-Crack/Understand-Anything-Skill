# Documentation

[中文](../README.md) · **English**

| Document | What it covers | Read it when |
|---|---|---|
| [install.md](install.md) | Installing into Claude Code / DeepSeek Harness / Cursor / Copilot / Gemini CLI / Codex and any skill-capable agent; verify, upgrade, uninstall | First run |
| [usage.md](usage.md) | Five-stage pipeline, `semantic.json` contract, the eight `ua.py query` subcommands, artifacts, troubleshooting | Building or querying a graph |
| [dashboard.md](dashboard.md) | `dashboard.html` tutorial: three views, search, filters, paths, export, tour, shortcuts, deep links | After opening a graph |
| [architecture.md](architecture.md) | Pipeline, data contract, viewer internals, testing strategy | Contributing or extending |

## 60-second quick start

```bash
# 1) Copy the skill into your agent's skills directory (Claude Code shown)
cp -r skills/understand-anything ~/.claude/skills/

# 2) Ask your agent to analyse a project
#    "Use understand-anything to analyse ~/code/my-project"
```

No skill host? Run the CLI directly:

```bash
python skills/understand-anything/scripts/ua.py scan     ~/code/my-project
python skills/understand-anything/scripts/ua.py extract  ~/code/my-project
python skills/understand-anything/scripts/ua.py assemble ~/code/my-project
python skills/understand-anything/scripts/ua.py render   ~/code/my-project
# then double-click ~/code/my-project/.ua/dashboard.html
```

Requirements: Python 3.9+, **zero third-party dependencies**; Node 18+ only for browser acceptance tests.
