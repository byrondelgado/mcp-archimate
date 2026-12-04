---
id: ARC-066
title: Upgrade to pyArchimate 2.4.x
status: Done
assignee:
  - '@claude'
created_date: '2026-12-04T16:54:18Z'
updated_date: '2026-12-04T17:02:57Z'
labels: []
dependencies: []
priority: high
type: task
ordinal: 55000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
pyArchimate 2.4.0 (2026-12-04) is out and the pin `~=2.3.0` blocks it. Decision-006 requires every minor bump to get an evaluation, because layout.py imports the internal `pyArchimate.view.layout` surface. 2.4 changes routing: `auto_route` now runs post-routing crossing reduction by default (`RoutingConfig(reduce_crossings=True)`), adds `RoutingReport.crossings`, and deprecates `LayoutConfig.algorithm` / `routing_style` (the MCP sets neither). Routes differ from 2.3 wherever crossings could be reduced, and routing is ~1.1x slower, which matters for ARC-065.08.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 pyproject.toml pins pyArchimate~=2.4.0 (three-part, per decision-006) and uv.lock resolves 2.4.x
- [x] #2 Full suite and ruff check/format pass on 2.4, with any test changes justified by documented upstream behaviour changes
- [x] #3 The routing wrapper still holds its contract on 2.4: no node moves, rewritten connections are reported, failures restore the view
- [x] #4 The MCP emits no DeprecationWarning from pyArchimate 2.4 in the test suite
- [x] #5 CLAUDE.md, README, docs/USER_GUIDE.md, docs/TECHNICAL_ARCHITECTURE.md, CHANGELOG.md and decision-006 name 2.4.x and record the evaluation
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Bump pin to ~=2.4.0, refresh comment, uv lock/sync.
2. Run ruff + full suite (with -W error::DeprecationWarning for pyArchimate) and triage failures against the 2.4 release notes.
3. Check routing wrapper contract (node pinning, remove_all_bendpoints tracking, restore on failure) under reduce_crossings=True; keep upstream default unless a guarantee breaks.
4. Measure routing time on the existing benchmark views vs 2.3; record in LAYOUT_IMPROVEMENT_PLAN.
5. Docs: CLAUDE.md, README, USER_GUIDE, TECHNICAL_ARCHITECTURE, CHANGELOG, decision-006.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Verified 2026-12-04 on pyArchimate 2.4.0 (uv.lock 2.3.0 -> 2.4.0; lxml 6.1.1 -> 6.2.1 pulled by pyArchimate's new floor). No imported symbol moved; no test or code change needed.
ruff check + format clean. Suite 236/236 on 3.11, 3.12, 3.13; also 236/236 with -W error::DeprecationWarning (the MCP never sets the deprecated LayoutConfig.algorithm/routing_style).
Routing wrapper: upstream _reduce_crossings runs on the same conn_refs list after remove_all_bendpoints and before add_bendpoint, so change tracking stays exact; allow_node_move=False pinning and restore-on-failure tests all pass.
Kept reduce_crossings=True (upstream default): fewer excess crossings on every fixture, ~1-2% slower on large views, up to ~20% on small. Measurements in docs/LAYOUT_IMPROVEMENT_PLAN.md; does not help ARC-065.08.
README names no pyArchimate version, so nothing to change there.
Possible follow-up (not done, needs approval): surface upstream RoutingReport.crossings in ViewDetail.routing.

Committed 8c65cb2 on branch pyArchimate2.4.x; PR #2 stacked on PR #1 (base pyArchimate2.3.x), to be retargeted to main after #1 merges.

Upstream: reopened byrondelgado/mcp-archimate#8 (2.3.x, base dev) and opened byrondelgado/mcp-archimate#9 (2.4.x, base dev, contains #8's commits; merge #8 first). PR #2 on origin corrected to say retarget to dev (PR #1's base), not main.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Upgraded to pyArchimate 2.4.x: pin ~=2.4.0 (still three-part per decision-006), uv.lock regenerated. 2.4 needed no code or test change; its new default crossing reduction in auto_route is kept, measured to cut excess crossings on every fixture (chain 200: 1,645 -> 1,094) at near-equal routing time. Docs: CLAUDE.md, USER_GUIDE, TECHNICAL_ARCHITECTURE, LAYOUT_IMPROVEMENT_PLAN (new 2.4 measurement table), CHANGELOG Unreleased (pin + fewer crossings), decision-006 (retitled to 2.4.x, records the evaluation) and decision-011. Verified: ruff clean; 236/236 on Python 3.11-3.13, also with DeprecationWarnings as errors. Follow-ups: ARC-065.08 (large-view routing speed) unaffected; optionally expose RoutingReport.crossings.
<!-- SECTION:FINAL_SUMMARY:END -->
