# dashboard.html tutorial

[中文](../dashboard.md) · **English**

The `dashboard.html` produced by `render` is a **single offline file**: graph data, source snippets, themes and both languages are embedded. Double-click to open — no server, no network, nothing uploaded.

![Structural view](../../skills/understand-anything/demo/preview/deerflow-structural.png)

> The screenshot shows the 8854-node / 34255-edge DeerFlow sample. With that many nodes, relation edges are hidden by default (a hint appears at the top); selecting a node or starting a trace draws only its edges. See the structure first, then inspect relationships on demand.

## 1. Layout

```
┌──────────────────────────────────────────────────────────────────────┐
│ project │ overview/learn/deep │ structural/domain/knowledge │ diff │ file/+class FN │ legend │ filter export path theme lang ? │
├──────────────────────────────────────────────────────────────────────┤
│ fuzzy/semantic │ search box                                          │
├───────────────────────────────────────────────┬──────────────────────┤
│                                               │ info │ files         │
│                   canvas                      │                      │
│        (camera controls / stage hint / crumbs) │  details / file tree │
│                                               │                      │
├───────────────────────────────────────────────┴──────────────────────┤
│ nodes · edges · layers · view                 ? shortcuts / focus search │
└──────────────────────────────────────────────────────────────────────┘
```

### Top bar

| Control | Action |
|---|---|
| Project name | Identifies the analysed project |
| **Overview / Learn / Deep** | Persona: conclusions only / summaries and tour / source code and more connections |
| **Structural / Domain / Knowledge** | Three views; each keeps its own state |
| **Diff** | Only present with `diff.json`; overlays changed / affected nodes |
| **File / +Class** | Detail level: files only, or classes too; with `+Class` an `FN` toggle expands functions (slower on big graphs) |
| **Legend chips** | Toggle node categories on/off (filled = shown, hollow = partial, grey = hidden) |
| **Filter (F)** | Node-type / edge-category panel |
| **Export (E)** | PNG / SVG / JSON |
| **Path (P)** | Shortest path between two nodes |
| **Theme** | Four dark themes plus light minimal; accent colour and fonts |
| **Language** | 中文 / EN, applied immediately |
| **?** | Keyboard help |

## 2. The three views

### Structural (3D nebula)

Nodes are distributed on layer shells with force-directed layout inside each layer; colour = layer, size = degree.

| Action | Effect |
|---|---|
| Drag empty space | Rotate (grab mode) |
| Wheel | Zoom; `Shift + wheel` pans horizontally |
| Middle-drag | Pan |
| Click a node | Select and show details |
| Double-click a node | Pin / unpin its position, or open source |
| `H` or "✋ grab / ☝ select" | Toggle between rotate-drag and node-drag |
| `C` or "normal / path" | Click mode: normal selection, or pick two nodes to find a path |
| `⟳` | Auto-rotate |
| `⤢` | Reset camera |

**Large graphs (>3500 nodes and >9000 edges):** relation edges are hidden by default and the stage shows "relation edges hidden". Selecting, hovering or tracing draws only the relevant edges. This protects frame rate; no data is lost.

### Domain (layer → folder → file)

![Domain view](../../skills/understand-anything/demo/preview/deerflow-domain.png)

A module-level call graph. Everything starts collapsed so you can see layers, folders and cross-module calls.

| Action | Effect |
|---|---|
| Click a folder box / `▸` | Expand file cards; click again to collapse |
| Click a layer's `▾` | Collapse the whole layer |
| Drag a file card | Move the file; its folder box grows automatically and shrinks back |
| Drag a folder box | Move the whole folder (box + cards), even when collapsed |
| Drag a layer header / layer background | Move the entire layer |
| Drag empty space | Pan |
| Wheel | Zoom around the cursor (0.3–2.5×) |
| `− + ⊟ ⊞ ⤢` | Zoom out / in / collapse all / expand all / reset |

Expanded folders show file cards and inter-file calls:

![Domain expanded](../../skills/understand-anything/demo/preview/deerflow-domain-expanded.png)

Edges are **aggregated**: cross-module calls between two files collapse into one edge whose width and opacity scale with call count; colours blend the two layer colours. Dragging never changes hierarchy.

### Knowledge (community spheres)

![Knowledge view](../../skills/understand-anything/demo/preview/deerflow-knowledge.png)

Community detection groups nodes into spheres; sphere positions encode inter-community relationships.

| Action | Effect |
|---|---|
| Drag a sphere | Move the whole community; nodes inside follow |
| Drag a node inside a sphere | Reposition it freely within the sphere |
| "Community sphere opacity" (bottom left) | 2%–55% |
| Wheel / drag empty space | Zoom / pan |

## 3. Search

- **Fuzzy**: weighted match on name, path, summary and tags, with a relevance bar.
- **Semantic**: offline semantic scoring over Chinese/English summaries and tags.
- `↑ ↓` to move, `Enter` to open, `Esc` to close; `/` focuses the box anytime.
- Selecting a result highlights and focuses the node; everything else fades.

## 4. Node details and source

The **Info** tab shows summary, type, file path and line number, tags, **definitions in this file** (for file nodes), **connections** grouped by edge type (`calls` in-edges are "called by / instantiated by"), **impact** (upstream / downstream counts), **trace** (depth steppers plus paths through the node; click a chain to highlight it), and **Open code** for the source drawer with line numbers and syntax highlighting, with surrounding context and truncation for large files.

The **Files** tab is a file tree; clicking a file opens its source. The breadcrumb (top left) shows the focused path and walks back up.

## 5. Filter, path, export, diff

| Feature | Usage |
|---|---|
| Filter `F` | Toggle node types and edge categories; "Reset all" restores |
| Path `P` | Enter start and end nodes (searchable), BFS finds the shortest path and highlights it |
| Export `E` | Current canvas as PNG, vector SVG, or the whole graph as JSON |
| Diff `D` | With `diff.json`: changed files red, affected files amber |

## 6. Tour

"Start tour" in the Info tab walks the project's steps (8 by default): each step focuses a node and shows its description and referenced components. `← →` move, `Esc` exits.

## 7. Keyboard shortcuts

| Key | Action |
|---|---|
| `?` | Toggle shortcut help |
| `/` | Focus search |
| `↑ ↓` | Move through search results |
| `← →` | Previous / next tour step |
| `Esc` | Close in order: menu → path → help → onboarding → source → focus → selection → layer filter → tour |
| `H` | Grab (rotate) ↔ select (drag nodes) |
| `C` | Click mode: normal ↔ path |
| `D` | Diff overlay |
| `F` | Filter panel |
| `E` | Export menu |
| `P` | Path finder |

## 8. Deep links

`dashboard.html` accepts URL parameters, either after `?` or `#`:

```
dashboard.html?view=domain&node=file:src/app.ts&tab=info
dashboard.html?view=knowledge&theme=dark-ocean&lang=en
dashboard.html?q=auth&code=1&onboard=off
dashboard.html?tour=2
```

| Parameter | Values |
|---|---|
| `view` | `structural` / `domain` / `knowledge` |
| `persona` | `overview` / `learn` / `deep` |
| `detail` | `file` / `class` |
| `lang` | `zh` / `en` |
| `theme` | `dark-gold` / `dark-ocean` / `dark-forest` / `dark-rose` / `light-minimal` |
| `tab` | `info` / `files` |
| `q` | Search query |
| `node` | Node id (selected and focused) |
| `code` | `1` opens that node's source |
| `tour` | Tour step index (0-based) |
| `onboard` | `off` skips onboarding / `force` shows it |

## 9. Mobile

Below 768px the layout becomes single-column: a bottom navigation toggles graph / info, the sidebar becomes a drawer, and controls are sized for touch. Good for a quick structural look; not ideal for reading source.

## 10. FAQ

| Problem | Note |
|---|---|
| Blank page or endless spinner | Open via `file://`; if blocked, open in a new tab. Very large files (>20MB) take a few seconds on first render |
| No source code in the graph | `render` embeds what the analysis read; `--exclude`d or oversized files have no source |
| Too many edges | Large graphs hide relation edges automatically; for small ones turn categories off with `F` |
| Chinese renders as boxes | Missing CJK fonts on the system |
| Want a cleaner graph | Re-run `scan` with `--exclude` for tests/generated code, then rebuild |
| Does any data leave the machine? | No. Everything is embedded; the page makes no network requests |

To change the viewer itself, edit `assets/viewer.src/*.part`, run `python scripts/build_viewer.py` to rebuild, then `render` again.
