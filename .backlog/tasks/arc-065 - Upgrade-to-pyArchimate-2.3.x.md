---
id: ARC-065
title: Upgrade to pyArchimate 2.3.x
status: Done
assignee:
  - '@claude'
created_date: '2026-12-02T13:57:56Z'
updated_date: '2026-12-03T16:48:47Z'
labels: []
dependencies: []
priority: high
type: task
ordinal: 46000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
pyArchimate 2.3.0 is on PyPI (2.0.0 through 2.3.0 shipped since our 1.12.x pin). The pin is a three-part `~=1.12.0` on purpose (decision-006): `layout.py` imports pyArchimate's internal layout surface, so every upgrade gets an evaluation first. This task tracks that evaluation's outcome and the migration, on branch `pyArchimate2.3.x`.

Compatibility check run on 2026-12-02 (throwaway venvs, Python 3.12, same tests): 1.12.4 → 222 passed; 2.3.0 → 206 passed, 16 failed. No imported symbol was removed or renamed; the upstream API change is additive. The failures come from two behaviour changes only:

- `LayoutConfig.grid_size` default 240 → 80, and `assign_grid_cells` now widens a column/row for nodes larger than a cell (upstream "feature 018"). 14 failures.
- `displace_collinear_segments` gained `obstacles` and `can_move_endpoint`; by default it no longer moves a connection's first/last segment. 2 failures.

Other findings: 2.x requires Python >=3.11 (uses `enum.StrEnum`); the exchange writer now declares view property definitions (our `_strip_dangling_view_properties` workaround is now destructive); `auto_route` now routes (the reason in decision-011 no longer holds). The note-line exchange rewrite is still needed. Upstream license is unchanged (GPL-3.0-only in both versions).

The subtasks below split the work; this parent is done when the branch passes the whole suite on 2.3.x and ships.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 pyproject.toml pins pyArchimate to the 2.3.x series and uv.lock resolves 2.3.x
- [x] #2 uv run pytest and uv run ruff check pass on the branch against pyArchimate 2.3.x
- [x] #3 CI is green on every Python version the project declares
- [x] #4 CHANGELOG.md records the upgrade, the new Python floor, and any user-visible layout or export change
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
CHANGELOG [Unreleased] now records the pin, the Python 3.11 floor, the pyarchimate engine change (grid 160, wide nodes accepted, refusal details key oversized_nodes -> protruding_nodes, remedy "internal"), exchange exports keeping view properties, auto_route_view and the routing switch. Stale import lists fixed in pyproject.toml comment and decisions 006/013.
CI replicated locally before push: ruff check/format, pytest on 3.11/3.12/3.13 (236 each), uv build --no-sources, sdist hygiene clean, wheel installs, stdio smoke test 46 tools. ARC-065.03 work was superseded by ARC-065.07 (router removed). ARC-065.08 remains open as follow-up.

AC #3 blocked on access: origin is byrondelgado/mcp-archimate, where the xmayeur account has READ permission only, no fork exists, and ci.yml runs only on pull_request or pushes to dev/main. Branch pyArchimate2.3.x is committed locally (HEAD 316be17), not pushed.

Forked to xmayeur/mcp-archimate, pushed pyArchimate2.3.x, opened PR byrondelgado/mcp-archimate#8 against dev (CONTRIBUTING branch model). CI run 46915726296 is "action_required": GitHub holds workflows from a first-time fork contributor until a maintainer approves them. AC #3 waits on that approval.

Repo moved 2026-12-03: xmayeur/mcp-archimate transferred to pyArchimate/mcp-archimate (origin; byrondelgado now `upstream`). PR byrondelgado/mcp-archimate#8 closed as superseded by pyArchimate/mcp-archimate#1 against dev; CI runs there without approval, so AC #3 now waits on that run.

AC #3 verified: CI green on pyArchimate/mcp-archimate#1 for 9284c98 and HEAD 4ba53d2: Tests on Python 3.11, 3.12 and 3.13, Lint and format, Build and sdist hygiene all success.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Upgraded pyArchimate from ~=1.12.0 to ~=2.3.0 and switched connection routing to pyArchimate's own auto_route.

- Pin and floor: pyArchimate~=2.3.0, Python 3.11+ (StrEnum); requires-python, ruff target and the CI matrix follow (ARC-065.01).
- pyarchimate layout engine: grid owned by the server at 160px (upstream default moved 240 -> 80); wide nodes and Groupings accepted; refusal details key renamed oversized_nodes -> protruding_nodes with remedy "internal" (ARC-065.02). Breaking.
- Exchange exports keep view properties, so the coverage-view marker survives an exchange round trip (ARC-065.04).
- New tool auto_route_view, 46 tools (ARC-065.06). auto_layout_view routes through the same wrapper; the MCP router is removed and a routing failure is reported as routing.error, not raised (ARC-065.05/.07, decision-011). ARC-065.03 work was superseded by .07.
- CHANGELOG [Unreleased] records all user-visible changes; no version bump.

Verification: ruff check/format, pytest on 3.11/3.12/3.13 (236 each), uv build, sdist hygiene, wheel install, stdio smoke test (46 tools), all locally; CI green on 3.11-3.13 on pyArchimate/mcp-archimate#1 (against dev).

Risks and follow-ups: routing time grows superlinearly (~10 s at 200 nodes); ARC-065.08 stays open for it. Routes assume Archi's orthogonal anchor. Test suite runtime ~2.4 s -> ~10 s. PR #1 still awaits review and merge.
<!-- SECTION:FINAL_SUMMARY:END -->
