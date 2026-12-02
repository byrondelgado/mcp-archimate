---
updated_date: '2026-12-02T15:05:10Z'
date: '2026-07-28T09:14:00Z'
id: decision-011
title: 'Route connections in the MCP, not with pyArchimate auto_route'
status: accepted
---
## Context
<!-- SECTION:CONTEXT:BEGIN -->
pyArchimate ships `auto_route()`, and using it would be the obvious choice — one
call instead of a routing implementation to maintain. An early version of this
project did the opposite of obvious for a different reason: it carried a Graphviz
dependency to compute routes. Both were wrong.

**Graphviz was a system dependency for a diagram nicety.** It made the server
unusable for anyone who had not installed a native binary, which is an
unacceptable price for a public `uvx` install. Removed in ARC-015.

**Upstream `auto_route()` did not work through 1.12.** Its own configuration
contradicted itself: `RoutingConfig.node_clearance` is 25px, while `auto_route`'s
anchors sat 13px off the node edge. Every corridor search therefore began on a
cell the obstacle map had already marked blocked, found nothing, and routed
nothing. This was not a tuning issue — it failed on every connection. Confirmed
against 1.11.2 and re-verified on 1.12.0.

**Status (2026-12-02, pyArchimate 2.3.0):** `auto_route()` now routes. On a
three-node probe it went from "no valid orthogonal path found" and 0 bendpoints
(1.12.4) to a 4-bendpoint route with no warnings. It is exposed as the explicit
`auto_route_view` tool (ARC-065.06). Whether it should also replace the MCP
router inside `auto_layout_view` is the open question of the ARC-065.05 spike;
until that concludes, the decision below stands.
<!-- SECTION:CONTEXT:END -->
## Decision
<!-- SECTION:DECISION:BEGIN -->

**Compute the anchors here, delegate the search upstream.**

`layout.route_connections_around_nodes` computes clearance-aware anchors — placed
outside `node_clearance` so the search starts on a free cell — and then hands the
corridor search to pyArchimate's `ObstacleMap` A*. The pathfinding is upstream's;
only the anchoring is ours. A dogleg fallback covers the cases A* cannot solve.

Routing is **engine-independent**: it runs in the shared epilogue of
`auto_layout_view` under both placement engines (see decision-003). No Graphviz,
no system dependency.

**Collinear separation** (`separate_collinear_connection_segments`) follows the
same pattern — use upstream, but guard it. Routes are collected first,
connections that ended up sharing a corridor are pulled apart with pyArchimate's
`displace_collinear_segments`, and only then are bendpoints written.

The bare upstream helper is a **regression**, not an improvement:

- It moves the first and last waypoints, which are this repo's node anchors, off
  the node centreline — so node-exit stubs go diagonal.
- It reasons about other segments but not about obstacles, so it pushes segments
  into nodes.

Two guards turn it into a win, and **both are mutation-tested**:

1. An anchor may only slide along its own stub axis, and must stay
   `node_clearance` outside the node.
2. Any displacement whose segment newly enters a node interior, or an
   `ObstacleMap`-blocked cell, is reverted.

The two criteria in guard 2 are tracked **separately on purpose**. Merging them
masks the case of a segment that was already inside a clearance zone and newly
enters an interior.

<!-- SECTION:DECISION:END -->
## Consequences
<!-- SECTION:CONSEQUENCES:BEGIN -->
- A routing implementation to maintain. It was justified by upstream being
  unusable; since 2.3 that reason is gone, and ARC-065.05 re-evaluates the
  choice with measurements and a human review of rendered output — verify on
  real fixtures rather than trusting a changelog.
- **Two routers coexist.** `auto_layout_view` always routes with the MCP router.
  `auto_route_view` routes with upstream `auto_route` only, and never places:
  it pins `allow_node_move=False`, verifies no node moved, reports which
  connections upstream rewrote by wrapping `remove_all_bendpoints` for the call
  (upstream names skips only in free-text warnings), and restores every
  bendpoint if upstream returns `success=False`, because it can fail after
  clearing some. A later `auto_layout_view` call re-routes with the MCP router
  and discards upstream's routes.
- Upstream treats any node with children as a non-obstacle (groups, layer bands,
  a Node holding a Device) and notes as obstacles; the MCP router's obstacle
  rule is by category. The two can route the same view differently for that
  reason alone.
- `layout.py` imports pyArchimate's **internal** layout surface (`ObstacleMap`,
  `Rectangle`, `RoutingConfig`, `auto_route` and others from
  `pyArchimate.view.layout`), which carries no stability guarantee. This is the
  direct cause of the tight `~=2.3.0` pin — see decision-006.
- Do not "simplify" collinear separation to a bare upstream call. The guards are
  the reason it helps.
- Never run upstream `auto_layout` **after** routing: it preserves waypoints
  byte-for-byte, so moving nodes underneath them strands every bendpoint in empty
  canvas.
- `remove_uturn_waypoints` and `compute_corner_clearance` were evaluated and
  **rejected as no-ops** against this router. Their measured numbers are in
  `docs/LAYOUT_IMPROVEMENT_PLAN.md`; do not re-adopt them without new
  measurements.
- No system dependency. `uvx mcp-archimate` needs nothing but Python.

**Enforced by:** `layout.route_connections_around_nodes`,
`separate_collinear_connection_segments` and its two guards,
`layout.route_connections_with_pyarchimate`, the mutation tests covering them,
and the measurements in `docs/LAYOUT_IMPROVEMENT_PLAN.md`.
Extracted from ARC-015, ARC-022 and ARC-031; amended by ARC-065.06.
<!-- SECTION:CONSEQUENCES:END -->
