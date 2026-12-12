# Install: any skill-capable agent

[中文](../install.md) · **English**

This skill follows the **Agent Skills convention**: one directory plus a `SKILL.md`. Hosts scan their skills root at startup, so installation is a single step — copy `skills/understand-anything/` as a whole. Do not split it up.

```
skills/understand-anything/
├── SKILL.md      ← required; the agent uses it to decide when and how to run
├── scripts/      ← ua.py (pipeline + query), build_viewer.py
├── assets/       ← viewer template, embedded at render time
├── tests/        ← self-checks, optional
└── demo/         ← samples and screenshots, optional
```

## 0. Requirements

| Dependency | Version | Required |
|---|---|---|
| Python | 3.9+ | Yes — the pipeline, queries and renderer are pure standard library |
| Node.js | 18+ | Only for `tests/*.mjs` browser checks |
| Browser | any modern browser | To open `dashboard.html` |

No `pip install`, no network access, no database.

## 1. Hosts with native skills support

Drop the directory into the host's skills root. Keep the folder name `understand-anything` so it matches the `name` in `SKILL.md`.

| Host | User-level directory | Project-level directory |
|---|---|---|
| **DeepSeek Harness** | `%DSH_HOME%\skills\` (default `C:\Users\<you>\.dsh\skills\`) | — |
| **Claude Code** | `~/.claude/skills/` | `<repo>/.claude/skills/` |
| **Cursor** (recent versions) | `~/.cursor/skills/` | `<repo>/.cursor/skills/` |
| **GitHub Copilot / VS Code** (recent versions) | — | `<repo>/.github/skills/` |
| **Other hosts** | See the host's "skills directory" docs | Usually project-level wins |

```bash
# macOS / Linux (Claude Code)
cp -r skills/understand-anything ~/.claude/skills/

# Windows PowerShell (DeepSeek Harness)
Copy-Item -Recurse skills\understand-anything "$env:DSH_HOME\skills\"
```

> Skills directories change quickly across hosts. When unsure, just ask the agent: **"Where is your skills directory? Copy this folder into it for me"** — most agents can answer and do it.

### Want `git pull` to take effect immediately? Symlink it

```bash
# macOS / Linux
ln -s "$(pwd)/skills/understand-anything" ~/.claude/skills/understand-anything

# Windows (Developer Mode or elevated PowerShell)
New-Item -ItemType Junction -Path "$env:DSH_HOME\skills\understand-anything" `
  -Target "<repo>\skills\understand-anything"
```

## 2. Hosts without native skills: use a rules file

Any agent that reads project rules or context files can use it. Add a short entry instruction so the agent **reads `SKILL.md` first and then uses `query` progressively (§2.5)**:

| Host | Rules file |
|---|---|
| Cursor | `.cursor/rules/understand-anything.mdc` |
| GitHub Copilot | `.github/copilot-instructions.md` |
| Gemini CLI | `GEMINI.md` |
| OpenAI Codex CLI | `AGENTS.md` |
| Windsurf | `.windsurfrules` |
| Cline / Roo Code | `.clinerules` |
| Anything else | The host's system prompt / rules file |

Paste this (adjust paths):

```markdown
## Understand Anything

Before exploring an unfamiliar repo, read `skills/understand-anything/SKILL.md` and
use `python skills/understand-anything/scripts/ua.py query ...` progressively as
described in §2.5. Never read knowledge-graph.json wholesale or browse source
directories first. To build a graph, follow the seven-phase pipeline in SKILL.md.
```

## 3. CLI only (no skill host)

The pipeline is plain CLI and works in any terminal:

```bash
python skills/understand-anything/scripts/ua.py --version     # ua 4.0.0
python skills/understand-anything/scripts/ua.py --help
```

## 4. Verify

```bash
python <skills-root>/understand-anything/scripts/ua.py --version
```

Ask your agent to list available skills — `understand-anything` and its description should appear. Then run the bundled fixture:

```bash
cp -r skills/understand-anything/tests/fixtures/demo /tmp/ua-demo
python skills/understand-anything/scripts/ua.py scan     /tmp/ua-demo
python skills/understand-anything/scripts/ua.py extract    /tmp/ua-demo
python skills/understand-anything/scripts/ua.py assemble   /tmp/ua-demo
python skills/understand-anything/scripts/ua.py query stats --root /tmp/ua-demo
python skills/understand-anything/scripts/ua.py render     /tmp/ua-demo
```

Open `/tmp/ua-demo/.ua/dashboard.html`. If it renders, the whole chain works.

## 5. Upgrade and uninstall

```bash
git pull                                          # upgrade the repo
cp -r skills/understand-anything <skills-root>/   # overwrite install (skip with symlinks)

rm -rf <skills-root>/understand-anything          # uninstall; leaves project .ua/ untouched
```

`<PROJECT>/.ua/` holds analysis artifacts and is independent of the skill. Removing the skill never affects existing graphs.

## 6. Windows notes

- Quote paths containing spaces: `python "C:\path with space\ua.py" scan "D:\my code"`.
- Try `python` first; if missing use `python3` or `py -3`.
- Paths longer than 260 characters may be rejected; keep projects in short paths.

## 7. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Agent cannot see the skill | One nesting level too deep (e.g. `skills/understand-anything/understand-anything/`); `SKILL.md` must sit at the skill directory root |
| Agent reads source instead of the graph | Host did not load `SKILL.md`, or the rules file lacks the "read SKILL.md first" instruction; see section 2 |
| `ua.py` raises an encoding error | Python < 3.9; upgrade or use `python3` |
| Rendered HTML is blank | Stale template; run `python scripts/build_viewer.py` to rebuild `assets/viewer.html`, then `render` again |
