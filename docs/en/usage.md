# Usage: from source tree to interactive graph

[中文](../usage.md) · **English**

A full analysis is **five pipeline stages plus one query tool**. Scripts produce deterministic structure (files, symbols, imports, calls); the agent reads source and writes summaries. The two never mix.

```
scan → extract → [semantic.json] → assemble → validate → render
                                      ↑
                            agent writes after reading source
```

## 0. Where artifacts live

```
<PROJECT>/.ua/                       # .understand-anything/ is used when present
├── knowledge-graph.json             # authoritative graph (upstream-compatible)
├── dashboard.html                   # offline viewer, double-click to open
├── meta.json                        # analysis time / commit / file count
├── diff.json                        # optional, produced by ua.py diff
└── intermediate/
    ├── scan-result.json             # file list / languages / batches
    ├── skeleton.json                # deterministic skeleton
    ├── semantic.json                # summaries/tags written by the agent
    └── review.json                  # validation report
```

## 1. `scan` — file list and batches

```bash
python scripts/ua.py scan <PROJECT> [--exclude "tests/*,docs/*,dist/*"]
```

- Detects languages, frameworks and entry points; parses `importMap`; splits files into `batches[]`.
- Excludes `node_modules`, `.git`, `dist` and similar by default. `--exclude` has the highest priority.
- Produces `intermediate/scan-result.json`.

For large repos, exclude generated code and fixtures first — the graph gets much cleaner:

```bash
python scripts/ua.py scan <PROJECT> --exclude "frontend/**,backend/tests/**,**/__snapshots__/**"
```

## 2. `extract` — deterministic skeleton and relation edges

```bash
python scripts/ua.py extract <PROJECT>
```

Emits file / top-level function / top-level class nodes plus:

| Edge | Meaning | Source |
|---|---|---|
| `contains` | file → symbols it defines | symbol extraction |
| `imports` | file → file | `importMap` |
| `calls` | who calls / instantiates whom | identifier scan + name resolution |
| `inherits` / `implements` | class inheritance | class declarations |

`calls` resolution is fully deterministic and dependency-free: same-file references always connect; cross-file references require a project-unique target name, or the caller importing the target file; `import` / `package` / comment lines are not calls; cross-file names shorter than 4 characters are skipped. This is the data behind "which files call this function".

Produces `intermediate/skeleton.json`.

## 3. Semantics — the agent writes `semantic.json`

Follow the contract in [SKILL.md §4](../../skills/understand-anything/SKILL.md) and write `<UA_DIR>/intermediate/semantic.json` (or shards `semantic.<n>.json`):

```json
{
  "nodes": {
    "file:src/app.ts": {
      "summary": "App assembly layer: creates the App instance and mounts it to the DOM. Every UI entry point goes through here.",
      "tags": ["frontend", "assembly", "entry"]
    }
  },
  "layers": [
    { "id": "ui", "name": "UI", "nodeIds": ["file:src/app.ts"] }
  ],
  "tour": [
    { "title": "Start at the entry", "nodeIds": ["file:src/app.ts"], "desc": "Assembly first, then routing." }
  ]
}
```

Hard rules:

1. **Every file-level node needs a `summary`**, otherwise `assemble` fills in fallback text and the graph is useless.
2. Summaries say what the file is, what it exports and who depends on it — not implementation details.
3. Use 2–6 tags drawn from domain / role / quality / technology.
4. For big repos, fan out to subagents: each writes its own `semantic.<batchIndex>.json` and never echoes file contents back.

`layers` / `tour` are optional: the script layers by path heuristics and generates an 8-step tour ordered by overview → entry points → fan-in.

## 4. `assemble` — merge, layer, tour, validate

```bash
python scripts/ua.py assemble <PROJECT>
```

Merges all `semantic*.json`, fills defaults, normalises (dedupe, drop dangling edges, ensure every file node belongs to a layer), then atomically writes `knowledge-graph.json`, `meta.json` and `review.json`. On failure the previous graph is preserved.

## 5. `validate` — independent review

```bash
python scripts/ua.py validate <PROJECT>
```

Reports nodes missing summaries, dangling edges, isolated nodes and layer coverage into `review.json`. Exit code `1` means non-fatal problems were found.

## 6. `render` — build the offline viewer

```bash
python scripts/ua.py render <PROJECT>                    # → <PROJECT>/.ua/dashboard.html
python scripts/ua.py render <PROJECT> --out demo/x.html   # custom output
```

Embeds the graph, source snippets, themes and i18n into one HTML file: no server, no network, no dependencies. See [dashboard.md](dashboard.md).

## 7. `diff` — change impact (optional)

```bash
python scripts/ua.py diff <PROJECT> --base HEAD
python scripts/ua.py render <PROJECT>        # the "Diff" toggle appears after re-render
```

Compares the git worktree against a base and writes `diff.json` (changed files / affected files). The top-bar "Diff" button overlays changed nodes in red and affected ones in amber.

## 8. `query` — token-efficient reading for agents and humans

**Never read `knowledge-graph.json` wholesale** (100k+ characters for a mid-size repo). Slice it:

```bash
python scripts/ua.py query stats   --root <PROJECT>                    # size/layers/types/hubs/graph age
python scripts/ua.py query ls      --root <PROJECT> --layer core --limit 40
python scripts/ua.py query outline scripts/app.py --root <PROJECT>     # symbol table with line numbers
python scripts/ua.py query show    configure_stdout --root <PROJECT>   # node profile + in/out edges
python scripts/ua.py query deps    scripts/app.py --root <PROJECT>     # imports + calls, both directions
python scripts/ua.py query impact  configure_stdout --root <PROJECT> --depth 2
python scripts/ua.py query tour    --root <PROJECT>
python scripts/ua.py query search  "auth" --root <PROJECT>
```

| Subcommand | Answers | Typical size |
|---|---|---|
| `stats` | How big, how layered, where are the hubs, is the graph stale? | ~500 chars |
| `ls` | Which files should I read first? | one line per file |
| `outline` | What is in this file, on which line? | symbol table |
| `show` | What is it, who calls it, what does it call? | node profile |
| `deps` | Which files does it depend on / get called by? | bidirectional list |
| `impact` | What breaks if I change it? | reverse expansion |
| `tour` | In what order should I read? | 8 steps |
| `search` | Which node has this name? | match list |

Targets can be a full node id, a file path, or a unique substring. Multiple matches list candidates (duplicate names render as `main @scripts/app.py`); make the target longer and retry.

The last line of `query stats` is **graph age**:

```
graph    2026-12-12 11:14 · commit 8bbb925 · 44 files · up to date
```

When it says the graph may be stale, run `ua.py diff` or rerun `scan/extract/assemble`. Do not silently overwrite.

## 9. FAQ

| Problem | Fix |
|---|---|
| Graph too large, viewer slow | Add `--exclude` to `scan`; graphs above 3500 nodes hide relation edges automatically (expand on selection) |
| No "called by" info for a function | The name is not project-unique, or the caller does not import the file; `calls` only records deterministic references |
| Summaries are all fallback text | `semantic.json` misses file nodes; use `query ls` to find files without summaries |
| `query` says no graph found | `assemble` has not run, or `--root` is wrong; check `<PROJECT>/.ua/knowledge-graph.json` |
| Graph is stale | `meta.json` commit differs from the worktree; run `ua.py diff` or rebuild |
| Non-ASCII / spaces in paths | Quote the whole argument; prefer short paths on Windows |
| Just want to look, not rebuild | `render` only needs an existing `knowledge-graph.json`; it does not rescan |
