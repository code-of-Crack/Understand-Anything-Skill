# Understand Anything Skill

[中文](README.md) · **English**

[![CI](https://github.com/code-of-Crack/Understand-Anything-Skill/actions/workflows/ci.yml/badge.svg)](https://github.com/code-of-Crack/Understand-Anything-Skill/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776ab.svg)](docs/en/install.md)
[![Dependencies: 0](https://img.shields.io/badge/dependencies-0-brightgreen.svg)](docs/en/architecture.md)

> Turn any codebase into an **interactive 3D knowledge nebula**: nodes are files / functions / classes / configs / services, edges are `contains` / `imports` / `calls`.
> A zero-dependency Python pipeline plus an offline single-file viewer. Agents read the graph before the source, saving the tokens spent guessing at directory structure.

![Structural view: 8854 nodes / 34255 edges, DeerFlow](skills/understand-anything/demo/preview/deerflow-structural.png)

The screenshot above is a real repository with 8854 nodes and 34255 edges. Relation edges are hidden by default on large graphs; selecting a node or starting a trace expands only its edges — **see the structure first, inspect relationships on demand**.

## Documentation

| Document | Contents |
|---|---|
| [Install](docs/en/install.md) | Any skill-capable agent: Claude Code, DeepSeek Harness, Cursor, Copilot, Gemini CLI, Codex, Windsurf, Cline; verify, upgrade, uninstall |
| [Usage](docs/en/usage.md) | Five-stage pipeline, `semantic.json` contract, eight `query` subcommands, artifacts, troubleshooting |
| [dashboard.html tutorial](docs/en/dashboard.md) | Three views, search, filters, paths, export, tour, shortcuts, deep links, mobile |
| [Architecture](docs/en/architecture.md) | Pipeline contracts, viewer internals, testing strategy, extension points |

## Repository layout

```
.
├── README.md / README.en.md  # Chinese / English readme
├── LICENSE
├── CONTRIBUTING.md / CODE_OF_CONDUCT.md / SECURITY.md / SUPPORT.md
├── CHANGELOG.md
├── .editorconfig / .gitignore / .gitattributes
├── .github/                  # CI, issue/PR templates, CODEOWNERS
├── Makefile                  # make check / test / render
├── scripts/                  # repo checks: check.py, check_links.py
├── docs/                     # install / usage / dashboard / architecture, with docs/en/
└── skills/
    └── understand-anything/  # ← the skill itself; copy this whole folder
        ├── SKILL.md
        ├── scripts/
        ├── assets/
        ├── tests/
        └── demo/
```

The repository root only holds repository-level files; **the skill lives entirely under `skills/understand-anything/`**, so it can be copied, symlinked or vendored into any agent's skills directory.

## Quick start

**1) Install into your agent** (pick one, see [docs/en/install.md](docs/en/install.md)):

```bash
# Claude Code
cp -r skills/understand-anything ~/.claude/skills/

# DeepSeek Harness (Windows)
Copy-Item -Recurse skills\understand-anything "$env:DSH_HOME\skills\"
```

**2) Ask:**

> Use understand-anything to analyse this project and generate its 3D knowledge graph

The agent follows [`SKILL.md`](skills/understand-anything/SKILL.md).

**3) Or run the CLI** (no skill host required):

```bash
SKILL=skills/understand-anything
python $SKILL/scripts/ua.py scan     <PROJECT>
python $SKILL/scripts/ua.py extract  <PROJECT>
python $SKILL/scripts/ua.py assemble <PROJECT>   # write semantic.json in between for summaries
python $SKILL/scripts/ua.py render   <PROJECT>
# double-click <PROJECT>/.ua/dashboard.html
```

Requirements: Python 3.9+, **zero third-party dependencies**; Node 18+ only for tests.

## What it does

| Capability | Description |
|---|---|
| Structural view | Layer shells plus force-directed layout; colour by layer, drag to rotate, wheel to zoom, click for details |
| Domain view | Layer lane → folder box → file card drill-down; boxes fit their contents; cross-module calls aggregate |
| Knowledge view | Community detection into spheres; drag a sphere, particles collide with inertia inside |
| Call graph | `calls` edges answer "who calls / instantiates this", used by details, tracing, impact and `query` |
| Impact analysis | Change a file or function and see every affected file and layer |
| Progressive reading | `query stats → ls → outline → show → deps/impact` answers structure questions in about 3k tokens (the raw JSON is 160k characters) |
| Large graphs | 8854 nodes / 34255 edges: nodes stay legible, relation edges expand on demand |

![Domain view: layers → folders (module-level calls)](skills/understand-anything/demo/preview/deerflow-domain.png)

![Domain view expanded: file cards and cross-module calls](skills/understand-anything/demo/preview/deerflow-domain-expanded.png)

![Knowledge view: community spheres and particle physics](skills/understand-anything/demo/preview/deerflow-knowledge.png)

## Acknowledgements

This project is an independent reimplementation and skill packaging of **[Egonex-AI/Understand-Anything](https://github.com/Egonex-AI/Understand-Anything)**. The inspiration, data contract and the three-view product design come from that open-source project (MIT License). Many thanks to its authors and contributors.

| Borrowed from upstream | Implemented independently here |
|---|---|
| 13 node types, 26 edge types and weights, field names and ID conventions of `knowledge-graph.json` / `semantic.json` | Zero-dependency `ua.py` pipeline: `scan → extract → assemble → validate → render`, standard library only |
| The structural / domain / knowledge views and the three Persona levels (overview / learn / deep) | A hand-written Canvas 2D perspective viewer (no WebGL, no React), one offline file |
| Impact analysis, tour player and semantic summaries | Deterministic `calls / inherits / implements` extraction and reverse call queries |
| Scenarios covered by the nine upstream slash commands | `ua.py query` progressive reading (stats / ls / outline / show / deps / impact / tour / search) |
| — | Domain-view adaptive frames, sphere particle inertia, large-graph LOD, path finding, weighted search, CDP acceptance tests |

- Upstream: <https://github.com/Egonex-AI/Understand-Anything> (MIT)
- No upstream source code was copied; when contracts differ, [`SKILL.md`](skills/understand-anything/SKILL.md) is authoritative.
- The data format stays upstream-compatible, so graphs can feed upstream viewers and MCP servers.

## Demo

- [`skills/understand-anything/demo/dashboard.html`](skills/understand-anything/demo/dashboard.html): a 205-node / 457-edge sample viewer, double-click to open.
- The 26MB 8854-node DeerFlow demo is not committed (excluded via `.gitignore`); regenerate it:

```bash
python skills/understand-anything/scripts/ua.py render <a-large-project> \
  --out skills/understand-anything/demo/deerflow.html
```

## Project structure

```
.
├── .github/                  # CI, issue/PR templates, CODEOWNERS
├── scripts/
│   ├── check.py              # one-shot check: template sync + pipeline + viewer logic
│   └── check_links.py        # Markdown relative-link check
├── docs/
│   ├── README.md             # documentation index (Chinese)
│   ├── install.md            # installation for any agent
│   ├── usage.md              # pipeline and query
│   ├── dashboard.md          # viewer tutorial
│   ├── architecture.md       # internals for contributors
│   └── en/                   # English translations
└── skills/
    └── understand-anything/
        ├── SKILL.md          # the agent-facing manual (contracts / pipeline / rendering / tests)
        ├── scripts/
        │   ├── ua.py         # single-file pipeline: scan/extract/assemble/validate/render/diff/query
        │   └── build_viewer.py
        ├── assets/
        │   ├── viewer.src/*.part
        │   └── viewer.html
        ├── tests/
        │   ├── test_pipeline.py
        │   ├── test_viewer.mjs
        │   ├── *_check.mjs
        │   └── fixtures/demo/
        └── demo/
            ├── dashboard.html
            └── preview/*.png
```

## Tests

```bash
python scripts/check.py                                           # template + pipeline + viewer
python scripts/check_links.py                                     # Markdown relative links
# or individually
python skills/understand-anything/tests/test_pipeline.py          # 7 pipeline tests
node   skills/understand-anything/tests/test_viewer.mjs           # viewer logic
python skills/understand-anything/scripts/build_viewer.py --check # template vs parts

# Browser acceptance (needs Edge/Chrome; headless profile is created and cleaned up)
node skills/understand-anything/tests/domain_frame_check.mjs
node skills/understand-anything/tests/lod_check.mjs               # skips when the large demo is absent
node skills/understand-anything/tests/sphere_physics_check.mjs
```

CI runs the first two layers on Ubuntu/Windows × Python 3.9/3.12 and checks documentation links in a separate job.

## Performance

| Size | Structural frame | Knowledge frame | Domain frame |
|---|---|---|---|
| 205 nodes / 457 edges | 2ms | 2ms | <1ms |
| 8854 nodes / 34255 edges | 27–40ms (relation edges hidden) | 36–46ms | 4ms |

## Contributing

| I want to… | See |
|---|---|
| Report a bug / request a feature | The [issue templates](.github/ISSUE_TEMPLATE/bug_report.yml); include your environment and the first two lines of `query stats` |
| Open a PR | [CONTRIBUTING.md](CONTRIBUTING.md): environment, conventions, `python scripts/check.py`, commit style |
| Discuss usage and ideas | [GitHub Discussions](https://github.com/code-of-Crack/Understand-Anything-Skill/discussions) |
| Report a security issue | [SECURITY.md](SECURITY.md) — privately, never as a public issue |
| Ask a question | [SUPPORT.md](SUPPORT.md) and `docs/` first |

Viewer changes should include before/after screenshots; documentation changes must update both languages.

## License

Released under the [MIT License](LICENSE) (Copyright © 2026 Crack).

Upstream [Egonex-AI/Understand-Anything](https://github.com/Egonex-AI/Understand-Anything) is also MIT-licensed; its copyright belongs to its authors. See the acknowledgement section above for the scope of what was borrowed.
