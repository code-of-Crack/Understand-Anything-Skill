# Architecture

[中文](../architecture.md) · **English**

For contributors. The project splits into a **deterministic pipeline** and a **dependency-free viewer**, coupled only by an upstream-compatible JSON contract.

```
source ──scan/extract──► skeleton.json ──assemble──► knowledge-graph.json ──render──► dashboard.html
                              ▲                          ▲
                     semantic.json (agent)         diff.json / domain.json (optional)
```

## 1. Three invariants

1. **Structure is deterministic, semantics come from a human/agent.** Files, symbols, imports and calls are produced deterministically by `ua.py`; summaries, tags, layers and tours are written after reading source. They live in separate files and are merged only in `assemble`.
2. **Intermediate artifacts stay on disk.** Scan results, skeletons and reviews go to `<UA_DIR>/intermediate/` instead of the context window; `query` reads slices, never the whole JSON.
3. **Read-only analysis.** Nothing outside `<UA_DIR>/` is modified; the rendered artifact is a single file with no server and no network.

## 2. Directory responsibilities

| Path | Responsibility |
|---|---|
| `scripts/ua.py` | The only CLI: `scan / extract / assemble / validate / render / diff / query` |
| `scripts/build_viewer.py` | Concatenates `assets/viewer.src/*.part` in filename order into `assets/viewer.html` |
| `assets/viewer.src/*.part` | Viewer source split by concern (CSS / data / core / draw / interact / shell / detail / source / features / boot) |
| `assets/viewer.html` | Generated template with `/*__UA_GRAPH__*/null` placeholders replaced by `render` |
| `tests/` | `test_pipeline.py` (pipeline), `test_viewer.mjs` (viewer logic), `*_check.mjs` (CDP acceptance) |

## 3. Stage contracts

- **scan**: `{files, languages, frameworks, importMap, batches[]}`.
- **extract**: nodes (file / function / class / config / document …) plus `contains` / `imports` / `calls` / `inherits` / `implements` edges. `calls` only records deterministic references: same file, project-unique name, or the caller importing the target file.
- **semantic**: the agent writes `{nodes: {id: {summary, tags}}, layers?, tour?}`, optionally sharded.
- **assemble**: merge → defaults → normalise (dedupe, drop dangling edges, put every file node in a layer) → atomically write `knowledge-graph.json`, `meta.json`, `review.json`.
- **validate**: independent review; problems go to `review.json`; exit code `1` means non-fatal issues.
- **render**: load `assets/viewer.html`, replace five placeholders (graph / root / sources / diff / domains), write one HTML file.

## 4. Viewer architecture

- **Rendering**: Canvas 2D with hand-written perspective projection — no WebGL, no framework. The structural view batches by layer × depth; nodes are bucketed by colour/alpha and painted with `fillRect`.
- **Three views**: structural (layer shells + 3D force layout), domain (layer lanes → folder boxes → file cards, pure 2D hit-testing), knowledge (community spheres with particle physics inside each sphere).
- **Layout**: domain layout is a pure function of window width plus three offset maps; zoom never reflows. Boxes are derived from child bounding boxes, and card coordinates never reference box coordinates (which would create positive-feedback jitter).
- **Performance**: above 3500 nodes and 9000 edges, ordinary relation edges are hidden (LOD) and only selected/traced/hovered edges are drawn; above 8000 `calls` edges a deterministic sample is drawn, never thinning highlighted edges.
- **State**: a single `S` object plus `sync()`; each view keeps its own state across switches.

## 5. Testing strategy

| Layer | Tool | Coverage |
|---|---|---|
| Pipeline | `tests/test_pipeline.py` (unittest) | scan/extract/assemble/validate, calls edges, query, fixture end-to-end |
| Viewer logic | `tests/test_viewer.mjs` (Node) | projection, domain layout, impact, physics, search, data contract |
| Real browser | `tests/*_check.mjs` (CDP + headless Edge/Chrome) | interaction, domain frames, avoidance, sphere physics, large-graph LOD |
| Template sync | `build_viewer.py --check` | parts vs `viewer.html` consistency |

CI runs the first two layers (Python 3.9/3.12, Windows/Linux); CDP tests need a browser binary and are run locally on demand.

## 6. Common extension points

- **New language**: add extensions and symbol regexes to `ua.py` scanning/extraction; add fixture cases under `tests/fixtures/demo`.
- **New edge type**: emit it in `extract`, add it to the `assemble` weight table, give it a colour in the viewer's `EDGE_STYLE`, and teach `query` to filter it.
- **New view**: add `D.xxxLayout()` + `drawXxx()` + a hit test like `domainHit` + an entry in the top-bar `viewSeg`.
- **New query subcommand**: add a branch in `cmd_query`, keeping output one-line-per-row and pipe-friendly.
- **Viewer changes**: edit only `assets/viewer.src/*.part`, then run `build_viewer.py` (`--check` catches forgotten rebuilds).
