---
id: ARC-067
title: Upgrade to pyArchimate 2.5.x
status: Done
assignee:
  - '@claude'
created_date: '2026-12-07T16:31:29Z'
updated_date: '2026-12-07T16:34:29Z'
labels: []
dependencies: []
priority: high
type: task
ordinal: 56000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
pyArchimate 2.5.0 is out and the pin `~=2.4.0` blocks it. Decision-006 requires every minor bump to get an evaluation, because layout.py imports the internal `pyArchimate.view.layout` surface. 2.5 adds a jArchi bridge (`pyArchimate.bridge`, feature 021), moves Archi bendpoint encode/decode into `helpers.diagram` (shared by reader, writer and bridge), and its SVG exporter now draws `Container` nodes (Archi visual groups, i.e. the MCP layer bands) as group frames. 2.4.1 (in between) is a refactor-only patch with identical routes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 pyproject.toml pins pyArchimate~=2.5.0 (three-part, per decision-006) and uv.lock resolves 2.5.x
- [x] #2 Full suite and ruff check/format pass on 2.5 on Python 3.11-3.13, also with DeprecationWarnings as errors
- [x] #3 Placement and routing output is verified unchanged from 2.4.0 for both layout engines, or the differences are documented
- [x] #4 The SVG rendering change for layer bands is pinned by a test that fails on 2.4
- [x] #5 CLAUDE.md, docs/USER_GUIDE.md, docs/TECHNICAL_ARCHITECTURE.md, docs/LAYOUT_IMPROVEMENT_PLAN.md, CHANGELOG.md and decision-006 name 2.5.x and record the evaluation
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Bump pin to ~=2.5.0, relock/sync.
2. Diff installed 2.4.0 vs 2.5.0 source; ruff + full suite with -W error::DeprecationWarning on 3.11-3.13.
3. Compare id-free geometry/bendpoints on the large fixture across 2.4.0, 2.4.1, 2.5.0 for both engines.
4. Pin the SVG Container rendering change with a test.
5. Docs: CLAUDE.md, USER_GUIDE, TECHNICAL_ARCHITECTURE, LAYOUT_IMPROVEMENT_PLAN, CHANGELOG, decision-006.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Verified 2026-12-07 on pyArchimate 2.5.0 (uv.lock 2.4.0 -> 2.5.0; no other dependency moved). No imported symbol moved; no existing test or code change needed.
Upstream diff 2.4.0 -> 2.5.0: new pyArchimate.bridge (jArchi, unused here); bendpoint encode/decode moved to helpers.diagram (reader/writer keep private aliases); routing modules refactored (2.4.1 SonarCloud work, release notes say routes identical); svg_export draws cat=="Container" as a group.
ruff check + format clean. Suite 237/237 on 3.11, 3.12, 3.13 with -W error::DeprecationWarning. stdio smoke test passes (46 tools).
Routes: _build_large_fixture_model at 3/8/20 stacks, both engines: node geometry and bendpoints hash-identical on 2.4.0, 2.4.1 and 2.5.0, deterministic across runs; timings equal (20 stacks: 2.6 s internal, 0.9 s pyarchimate).
SVG: on 2.4 each layer band fell through to the element renderer (#808080 fill + BusinessActor icon path); 2.5 draws a #d9d9d9 group frame. New test test_rendered_svg_draws_layer_bands_as_plain_group_frames passes on 2.5 and fails on 2.4.0 with "band drawn with a notation icon".
README names no pyArchimate version, so nothing to change there.

Committed 6ed3ebc on branch pyArchimate2.5.x; PR #3 (base main).

Upstream: opened byrondelgado/mcp-archimate#10 (base dev), stacked on #9 and #8 (merge those first); same branch as PR #3, also carries the fork's Release 0.9.0 commit, called out in the PR body.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Upgraded to pyArchimate 2.5.x: pin ~=2.5.0 (three-part per decision-006), uv.lock regenerated. No code change needed; placement and routes are byte-identical to 2.4.0 for both layout engines. One user-visible gain: render_view_to_svg_file now draws layer bands as plain group frames instead of dark boxes with a stray actor icon, pinned by a new test that fails on 2.4. Docs: CLAUDE.md, USER_GUIDE, TECHNICAL_ARCHITECTURE, LAYOUT_IMPROVEMENT_PLAN (2.5 status note), CHANGELOG Unreleased, decision-006 (retitled to 2.5.x, records the evaluation). Verified: ruff clean; 237/237 on Python 3.11-3.13 with DeprecationWarnings as errors; stdio smoke test. Not committed. ARC-065.08 (large-view routing speed) unaffected.
<!-- SECTION:FINAL_SUMMARY:END -->
