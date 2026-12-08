---
id: ARC-070
title: Upgrade to pyArchimate 2.6.x
status: Done
assignee:
  - '@claude'
created_date: '2026-12-08T19:47:38Z'
updated_date: '2026-12-08T19:51:39Z'
labels: []
dependencies: []
priority: high
type: task
ordinal: 59000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
pyArchimate 2.6.0 is out and the pin `~=2.5.0` blocks it. Decision-006 requires every minor bump to get an evaluation, because layout.py imports the internal `pyArchimate.view.layout` surface.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 pyproject.toml pins pyArchimate~=2.6.0 (three-part, per decision-006) and uv.lock resolves 2.6.x
- [x] #2 Full suite and ruff check/format pass on 2.6 on Python 3.11-3.13, also with DeprecationWarnings as errors
- [x] #3 Placement and routing output is verified unchanged from 2.5 for both layout engines, or the differences are documented
- [x] #4 CLAUDE.md, docs/USER_GUIDE.md, docs/TECHNICAL_ARCHITECTURE.md, docs/LAYOUT_IMPROVEMENT_PLAN.md, CHANGELOG.md and decision-006 name 2.6.x and record the evaluation
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Bump pin to ~=2.6.0, relock/sync.
2. Diff 2.5.1 vs 2.6.0 wheels; ruff + suite with -W error::DeprecationWarning on 3.11-3.13.
3. Compare node geometry/bendpoints and route metrics on the large fixture (3/8/20 stacks) across 2.5.0 and 2.6.0, both engines, crossing_ordering on/off.
4. Own crossing_ordering explicitly in pyarchimate_layout_config, pin with a test.
5. Docs: CLAUDE.md, USER_GUIDE, TECHNICAL_ARCHITECTURE, LAYOUT_IMPROVEMENT_PLAN, CHANGELOG, decision-003, decision-006.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Verified 2026-12-08 on pyArchimate 2.6.0 (uv.lock 2.5.0 -> 2.6.0; nothing else moved). No imported symbol moved.
Upstream diff (feature 022): new view.layout.ordering (crossing-aware ordering, LayoutConfig.crossing_ordering default True, ordering_passes 8); new routing stage separate_overlapping_ends at the end of auto_route; route_length/route_bends moved to routing.route_metrics (re-exported); CrossingSummary gains bends/length/overlaps; bridge protocol gains crossing_ordering.
Large fixture, scored with 2.6 crossing_summary on native exports: internal placement hash-identical; internal routes differ at 8/20 stacks, crossings and bends equal, overlaps 8->3 / 102->92. pyarchimate with ordering off: byte-identical to 2.5.0. pyarchimate with ordering on: crossings 111->96 / 671->486, length -12%/-16%, bends +18%/+33%, overlaps 5->10 / 10->18, 20-stack time 863->599 ms.
Chose to own crossing_ordering=True explicitly (PYARCHIMATE_CROSSING_ORDERING), same rule as grid size. New test test_pyarchimate_engine_owns_crossing_ordering_and_it_cuts_crossings passes on 2.6, fails on 2.5.0 (TypeError: unexpected kwarg crossing_ordering).
ruff check + format clean. Suite 238/238 on 3.11, 3.12, 3.13 with -W error::DeprecationWarning. Built wheel stdio smoke test passes (46 tools). decision-006 retitled via CLI.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Upgraded to pyArchimate 2.6.x: pin ~=2.6.0, uv.lock regenerated. Upstream feature 022 changes output: a new final routing stage cuts collinear route overlaps on larger views (both engines; internal placement unchanged), and new crossing-aware ordering changes pyarchimate-engine placement. The MCP now owns that flag explicitly (PYARCHIMATE_CROSSING_ORDERING = True, alongside the grid size): fewer crossings and shorter routes, more bends. New test pins it. Docs: CLAUDE.md, USER_GUIDE, TECHNICAL_ARCHITECTURE, LAYOUT_IMPROVEMENT_PLAN (2.6 status + table), CHANGELOG Unreleased, decision-003, decision-006 (retitled 2.6.x). Verified: ruff clean; 238/238 on Python 3.11-3.13 with DeprecationWarnings as errors; wheel stdio smoke test. Not committed.
<!-- SECTION:FINAL_SUMMARY:END -->
