# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed

- **Python imports**: bare package names (`from models import Classes`) resolve to `models/__init__.py` instead of being dropped; relative imports (`from .x`, `from .. import y`) resolve by package level; re-exports in `__init__.py` are followed to the defining module, so `dao/classes_dao.py` now links to `models/classes.py` and call edges reach the real class. Imports inside `if TYPE_CHECKING` / `try` blocks are scanned via `ast`.
- **C/C++ includes**: `#include "util.h"` resolves after stripping the header extension.
- **Go packages**: `import "module/pkg/dir"` resolves to every `.go` file in that package directory.
- **JS/TS specifiers**: `?raw` / `#hash` suffixes no longer prevent resolution.

## [4.0.0] - 2026-12-12

First public release as an agent skill.

### Added

- **Pipeline**: `ua.py scan / extract / assemble / validate / render / diff / query` as a single zero-dependency script.
- **Call graph**: deterministic `calls`, `inherits` and `implements` edges, including reverse "who calls this" queries.
- **Three views**: structural (layer shells + force layout), domain (layer → folder → file, module-level call aggregation), knowledge (community spheres with particle physics).
- **Progressive reading**: `query stats / ls / outline / show / deps / impact / tour / search`; `stats` reports graph age against the worktree commit.
- **Large-graph LOD**: relation edges hidden above 3500 nodes and 9000 edges; nodes stay legible and edges expand on selection.
- **Domain view frames**: zoom-independent layout; folder and layer boxes fit their contents, grow when cards are dragged out and shrink back.
- **Viewer features**: source drawer with syntax highlighting, impact analysis, trace/path highlighting, path finder (BFS), weighted fuzzy and offline semantic search, filters, PNG/SVG/JSON export, five themes, zh/en i18n, guided tour, onboarding, deep links, mobile layout.
- **Docs**: install, usage, dashboard tutorial and architecture notes in Chinese and English.
- **Tests**: 7 pipeline tests, viewer logic tests, and CDP acceptance probes for interaction, domain frames, avoidance, sphere physics and LOD.
- **Project hygiene**: CI (Python 3.9/3.12 × Ubuntu/Windows), issue/PR templates, CONTRIBUTING, CODE_OF_CONDUCT, SECURITY, `scripts/check.py`, `make check`.

### Notes

- Data format is compatible with [Egonex-AI/Understand-Anything](https://github.com/Egonex-AI/Understand-Anything) (MIT).
- `dashboard.html` embeds source code; do not publish graphs of private repositories.

[Unreleased]: https://github.com/code-of-Crack/Understand-Anything-Skill/compare/v4.0.0...HEAD
[4.0.0]: https://github.com/code-of-Crack/Understand-Anything-Skill/releases/tag/v4.0.0
