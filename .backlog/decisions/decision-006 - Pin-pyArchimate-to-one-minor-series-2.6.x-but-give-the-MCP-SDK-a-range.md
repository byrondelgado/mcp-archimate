---
updated_date: '2026-12-08T19:51:10Z'
title: Pin pyArchimate to one minor series (2.6.x) but give the MCP SDK a range
date: '2026-07-27T21:38:00Z'
id: decision-006
status: accepted
---
## Context
<!-- SECTION:CONTEXT:BEGIN -->
The two main dependencies are pinned in deliberately different *shapes*, which
reads as inconsistency unless the reason is recorded.

**`mcp` was over-pinned once already.** A three-part `~=1.21.1` capped the SDK at
1.21.2 and froze it for **eight months**. Nothing in this project needed the cap;
the SDK import surface is two lines in `mcp_app.py` — `FastMCP` and
`ToolAnnotations` — so the tight pin bought no safety and cost every intervening
improvement.

**`pyArchimate` is the opposite case.** `layout.py` imports its *internal* layout
surface — `LayoutConfig`, `RoutingConfig`, `auto_layout` and `auto_route` from
`pyArchimate.view.layout` (until ARC-065.07 also `ObstacleMap`, `Rectangle` and
`displace_collinear_segments`) — which carries no stability guarantee whatsoever. A minor bump can and does move
things this project reaches into.

The 1.12 → 2.3 evaluation (ARC-065, 2026-12-02) proved the point. No imported
symbol was removed, yet two silent behaviour changes broke 16 tests:
`LayoutConfig.grid_size` dropped from 240 to 80, and `displace_collinear_segments`
stopped moving a connection's first and last segment by default. A loose pin would
have shipped both to users without a single import error. 2.x also requires
Python 3.11 (`enum.StrEnum`).

The 2.3 → 2.4 evaluation (ARC-066, 2026-12-04) was the quiet case: no imported
symbol moved and no test changed. 2.4 adds post-routing crossing reduction to
`auto_route`, on by default (`RoutingConfig(reduce_crossings=True)`), and
deprecates `LayoutConfig.algorithm` / `routing_style`, which the MCP never sets.
Routes still differ from 2.3, which is exactly what the evaluation exists to look
at; the default was kept on measured evidence (fewer crossings at near-equal
routing time).

The 2.4 → 2.5 evaluation (ARC-067, 2026-12-07) was quiet again: no imported
symbol moved, no existing test changed, and placement and routes for both layout
engines are byte-identical to 2.4.0 (2.4.1 in between was a refactor-only patch).
2.5 adds a jArchi bridge the MCP does not use and moves Archi bendpoint
encoding into `helpers.diagram`. The one user-visible difference is the SVG
renderer, which now draws `Container` nodes (the MCP's layer bands) as group
frames instead of falling through to the element renderer; a test pins it.

The 2.5 → 2.6 evaluation (ARC-070, 2026-12-08) was the first since 2.3 to change
output. No imported symbol moved. Upstream feature 022 adds a final routing
stage (`separate_overlapping_ends`) that changes `internal` routes on larger
views (fewer collinear overlaps, same crossings), and a `crossing_ordering`
placement option, on by default, that changes `pyarchimate` placement. The MCP
now sets that option explicitly, as it does the grid size; the measurements are
in decision-003 and `docs/LAYOUT_IMPROVEMENT_PLAN.md`.
<!-- SECTION:CONTEXT:END -->
## Decision
<!-- SECTION:DECISION:BEGIN -->
**Pin by blast radius, not by habit.**

- **`mcp>=1.28.1,<2.0.0`** — an explicit range, deliberately *not* `~=`. The `<2`
  ceiling follows upstream's own v1/v2 branch split at 1.25.0: v2 renames
  `FastMCP` to `MCPServer` and moves low-level `Server` handlers to constructor
  parameters. Do not reintroduce the three-part shape.
- **`pyArchimate~=2.6.0`** — three-part, 2.6.x only. Every minor bump earns an
  evaluation task (as 1.11.2 did in ARC-012, 1.12.0 in ARC-028, 2.3.0 in
  ARC-065, 2.4.0 in ARC-066, 2.5.0 in ARC-067 and 2.6.0 in ARC-070) rather than arriving silently.
- **`pydantic>=2.11.0,<3.0.0`** and **`lxml>=6.1.0,<7.0.0`** — ranges to the next
  major, the ordinary case.
- **`requires-python` follows pyArchimate's floor** (`>=3.11` since 2.x), together
  with ruff's `target-version` and the CI matrix. The project cannot claim an
  interpreter its core dependency refuses to install on.

The **`[cli]` extra is dev-only**, in `[dependency-groups].dev`, not a runtime
dependency. It pulls in 7 packages transitively (`typer`, `rich`, `pygments`,
`markdown-it-py`, `mdurl`, `shellingham`, `annotated-doc`) for a console script
no runtime user invokes.
<!-- SECTION:DECISION:END -->
## Consequences
<!-- SECTION:CONSEQUENCES:BEGIN -->
- pyArchimate upgrades are deliberate work with a task attached, not a lockfile
  refresh. That is the price of using its internal layout API, and it is paid
  knowingly.
- A pyArchimate major can raise the Python floor; when it does, the project's
  floor moves with it (Python 3.10 support ended with the 2.3 pin).
- SDK improvements arrive without intervention, bounded by the v2 ceiling.
- `uv run mcp dev` still works for contributors, because `uv` installs dev groups
  by default. In a runtime-only install the `mcp` console script exits with
  `Error: typer is required` — dev tooling only.
- Dropping the extra does **not** shrink the HTTP or crypto tree: `uvicorn`,
  `starlette`, `sse-starlette`, `httpx`, `jsonschema`, `pydantic-settings`,
  `pyjwt`/`cryptography` and `click` are unconditional base dependencies of
  `mcp` and ship either way.
- If `pyArchimate` ever stabilises a public layout API, the pin can loosen. Until
  then it stays tight.

**Enforced by:** the pin shapes and their explanatory comments in
`pyproject.toml`, which are load-bearing — do not tidy them away.
<!-- SECTION:CONSEQUENCES:END -->
