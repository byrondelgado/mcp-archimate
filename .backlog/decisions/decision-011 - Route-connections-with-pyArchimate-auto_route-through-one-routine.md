---
updated_date: '2026-12-02T15:26:49Z'
title: Route connections with pyArchimate auto_route, through one routine
date: '2026-07-28T09:14:00Z'
id: decision-011
status: accepted
---
## Context
<!-- SECTION:CONTEXT:BEGIN -->
pyArchimate ships `auto_route()`, and using it is the obvious choice: one call
instead of a routing implementation to maintain. An early version of this project
carried a Graphviz dependency to compute routes instead; that was removed in
ARC-015 because a native binary is an unacceptable price for a public `uvx`
install.

**Through pyArchimate 1.12 `auto_route()` did not work.** `RoutingConfig
.node_clearance` was 25px while its own anchors sat 13px off the node edge, so
every corridor search began on a blocked cell and routed nothing. The MCP
therefore built its own router (ARC-015, ARC-022, ARC-031): clearance-aware
anchors, upstream `ObstacleMap` A* for the search, a dogleg fallback, guarded
collinear separation on top of `displace_collinear_segments`, and a dense-view
gate that stripped every bendpoint past ~36 connections.

**pyArchimate 2.3 fixed `auto_route()`.** ARC-065.06 exposed it as the
`auto_route_view` tool; ARC-065.05 compared both routers on identical placements
(measurements in `docs/LAYOUT_IMPROVEMENT_PLAN.md`):

- Upstream drew no segment through a node interior on any fixture. The MCP
  router drew 10 to 747, almost all from connections it left without bendpoints
  (by design past the dense gate), which Archi draws straight from centre to
  centre. pyArchimate's SVG renderer orthogonalizes such lines, so the SVG hid
  the defect; only Archi showed it.
- Upstream left far fewer shared corridors (1 vs 54 collinear overlaps on the
  corridor fixture, 21 vs 108 on a 43-node chain).
- Upstream costs more connection crossings, 2-4x the bendpoints, and time that
  grows superlinearly (about 1 s at 60 nodes / 90 connections, 10 s at 200
  nodes, 26 s at 300).
- Upstream ends routes off the node centre and relies on an orthogonal anchor to
  meet the edge; with a chopbox anchor that last stretch is diagonal.

The user reviewed the rendered pairs in Archi, configured with orthogonal
anchors, on 2026-12-02 and chose upstream.
<!-- SECTION:CONTEXT:END -->
## Decision
<!-- SECTION:DECISION:BEGIN -->
**Route every connection with pyArchimate's `auto_route`, through one routine.**

`layout.route_connections_with_pyarchimate` is the only router.
`auto_layout_view` reaches it through `layout.route_view_connections`, the shared
epilogue that runs under both placement engines; `auto_route_view` calls it
directly. Routing improvements go into that wrapper, not into a second router.

The MCP router is removed: anchors, `ObstacleMap` search, dogleg fallback,
collinear separation and its guards, and the dense-view straight-line gate.
Every view is routed except the generated coverage view, which keeps straight
lines because it is validator scaffolding rather than a diagram to read.

Routing failure is handled differently by the two callers. `auto_route_view`
returns an error with the view restored exactly. `auto_layout_view` keeps the
placement it just computed, leaves every connection straight, and reports the
failure as `routing.error`: losing a finished layout over a routing failure
would be worse than straight lines.
<!-- SECTION:DECISION:END -->
## Consequences
<!-- SECTION:CONSEQUENCES:BEGIN -->
- One router to maintain, and it is upstream's. The MCP-side code is a thin
  wrapper: it pins `allow_node_move=False` and verifies no node moved, learns
  which connections upstream rewrote by wrapping `remove_all_bendpoints` for the
  call (upstream names skips only in warning text), and snapshots every
  bendpoint and node position so an upstream `success=False` restores the view.
- Diagrams assume Archi's orthogonal anchor. With the default chopbox anchor, the
  last stretch of each connection is drawn diagonally.
- Large views are slow (superlinear: ~10 s at 200 nodes, ~26 s at 300). There is
  no dense-view shortcut, deliberately: the old one stripped bendpoints and Archi
  drew those lines through nodes. Making large views faster is follow-up work
  (ARC-065.08), to be done inside the wrapper.
- Upstream treats every node with children as a non-obstacle (Groupings, layer
  bands, a Node holding a Device) and every other node, notes included, as an
  obstacle. That matches what the MCP router enforced by category; tests pin
  both.
- A Grouping's connections to its own nested members are now routed where the
  MCP router left them straight. pyArchimate's SVG renderer hides them.
- `layout.py` imports pyArchimate's **internal** layout surface (`LayoutConfig`,
  `RoutingConfig`, `auto_layout`, `auto_route` from `pyArchimate.view.layout`),
  which carries no stability guarantee. This is the direct cause of the tight
  `~=2.3.0` pin; see decision-006.
- Never run upstream `auto_layout` **after** routing: it preserves waypoints
  byte-for-byte, so moving nodes underneath them strands every bendpoint in empty
  canvas.
- No system dependency. `uvx mcp-archimate` needs nothing but Python.

**Enforced by:** `layout.route_connections_with_pyarchimate`,
`layout.route_view_connections`, the tests asserting `auto_layout_view` and
`auto_route_view` produce identical routes, the note, band and nested-child
obstacle tests, the restore-on-failure tests, and the measurements in
`docs/LAYOUT_IMPROVEMENT_PLAN.md`. Originally extracted from ARC-015, ARC-022 and
ARC-031; reversed by ARC-065.05 and ARC-065.07.
<!-- SECTION:CONSEQUENCES:END -->
