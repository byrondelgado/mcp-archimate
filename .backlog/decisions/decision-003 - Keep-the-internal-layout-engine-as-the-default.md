---
updated_date: '2026-12-02T14:12:39Z'
date: '2026-07-27T21:38:00Z'
id: decision-003
title: Keep the internal layout engine as the default
status: accepted
---
## Context
<!-- SECTION:CONTEXT:BEGIN -->
`auto_layout_view` can place nodes two ways, selected per call by
`layout_engine`: this repository's own engine (`"internal"`) or pyArchimate's
upstream `auto_layout` (`"pyarchimate"`, added in ARC-030).

The obvious reading of the benchmark table favours upstream — its placement step
is about 3.6x faster. That reading is wrong twice over.

**On speed**, `auto_layout_view` is dominated by the shared routing epilogue, not
by placement. Upstream's airier placement gives the router *more* work, so below
the dense-routing gate the whole call is slower end to end: **157.9 ms versus
50.7 ms** on 43 nodes and 42 connections. It only wins past the gate — 1.3 ms
versus 5.3 ms at 200 nodes. (Measured on pyArchimate 1.12 with a 240px grid; not
yet re-measured on 2.3.)

**On correctness**, upstream `auto_layout` on 1.12 had **zero collision
detection**: `assign_grid_cells` never read node `w`/`h`, so one node a pixel
over `grid_size` produced overlapping boxes and still reported
`success=True, warnings=[]`. Since 2.x (evaluated 2026-12-02, ARC-065.02) it
widens a column or row for any node larger than a cell, so nodes inside their
own rectangle no longer overlap. It still places only top-level nodes and sizes
tracks from their own box, so a descendant sticking out of its parent can land
on a neighbour. 2.x also silently moved the `grid_size` default from 240 to 80.

It also applies no `strategy`, no layer bands, no lane wrapping, no barycenter
alignment and no ArchiMate lane order.
<!-- SECTION:CONTEXT:END -->
## Decision
<!-- SECTION:DECISION:BEGIN -->
**`internal` is the default everywhere, on visual-quality grounds** — confirmed by
human side-by-side review of rendered output on 2026-07-26, not merely because it
came first. Omitting `layout_engine` is bit-for-bit backward compatible. Upstream
gaining collision handling in 2.x does not change this: the review was about
lanes, bands and alignment, which upstream still lacks.

`pyarchimate` remains supported and must keep working, but:

- do not promote it to the default;
- do not recommend it as an improvement;
- do not cite the speed table as a reason to switch without stating that it loses
  end to end below the dense-routing gate.

The MCP owns the upstream grid size: `layout.PYARCHIMATE_GRID_SIZE = 160`, passed
to `auto_layout` through `pyarchimate_layout_config()`, never inherited from the
dataclass default. 160 was chosen over 240 (taller canvas) and 200 (40px between
default nodes, less than two 25px routing clearances); it relies on 2.x track
widening and would overlap on 1.12.

The MCP owns `crossing_ordering` the same way (`layout.PYARCHIMATE_CROSSING_ORDERING
= True`, ARC-070): pyArchimate 2.6 added it, on by default, to reorder nodes
inside each upstream layer bucket. On the 8- and 20-stack fixtures it cut
crossings 111 → 96 and 671 → 486 and route length 12% / 16%, for 18% / 33% more
bends and collinear overlaps 5 → 10 / 10 → 18. Adopted for the crossings. It only
permutes top-level nodes among cells, so the subtree-translation argument behind
the suitability guard below still holds. None of this changes the ranking:
`internal` remains the better diagram and the default.

`_require_pyarchimate_layout_is_safe` refuses, **before any placement write**,
any view where a top-level node's *subtree* sticks out of the node's own
rectangle (`error.details.protruding_nodes`) — the one case 2.x still overlaps.
The pre-flight check is exact because placement translates each subtree as a
whole.
<!-- SECTION:DECISION:END -->
## Consequences
<!-- SECTION:CONSEQUENCES:BEGIN -->
- Two placement paths to maintain, sharing a prologue (band removal, junction
  clamp, group nesting and duplicate healing, note-position capture, group
  sizing, label and containment policy) and an epilogue (note restore, routing).
  Only the placement block between them branches.
- The prologue split is load-bearing: it is repair, not aesthetics. Branching
  `nest_grouped_nodes` away would stop healing legacy duplicates and look like the
  ARC-017 bug returned. Because it grows every Grouping around its members, only
  imported content (children of non-Grouping parents, nested notes) can trip the
  guard.
- `remove_layer_bands` must run **before** upstream placement — bands are
  top-level containers far wider than a grid cell.
- Layer bands are never re-added under `pyarchimate`: upstream's 4-bucket
  substring layer classifier disagrees with this repo's 6-row band labels, so
  members come out non-contiguous and the rectangles interleave.
- Upstream swallows every exception into `LayoutResult(success=False)` and never
  raises, so always check `result.success`.
- Never run upstream `auto_layout` **after** a routing pass: it preserves
  waypoints byte-for-byte, stranding every bendpoint in empty canvas.
- `ensure_all_relationships_in_views` rejects any engine but `internal` — its
  coverage layout is a fixed source/target pair grid that cannot honour an
  engine choice.
- Every pyArchimate minor bump re-runs the overlap measurement, not only the
  tests: 2.x changed collision behaviour and the grid default with no API change.

**Enforced by:** `layout.py`, `_require_pyarchimate_layout_is_safe`, the control
test `test_pyarchimate_guard_is_load_bearing_for_a_protruding_child`, and the
measurements in `docs/LAYOUT_IMPROVEMENT_PLAN.md`.
<!-- SECTION:CONSEQUENCES:END -->
