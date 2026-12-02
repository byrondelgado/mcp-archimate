---
updated_date: '2026-12-02T15:00:01Z'
date: '2026-07-27T21:38:00Z'
id: decision-008
title: 'Recognize the coverage view by marker property, never by name'
status: accepted
---
## Context
<!-- SECTION:CONTEXT:BEGIN -->

`ensure_all_relationships_in_views` generates a scaffolding view holding every
relationship, and several passes must treat that generated view differently from
a view a human authored: it skips `add_layer_bands`, its redundant
group-containment connectors are relocated, and it is laid out as a fixed
source/target pair grid rather than by the normal engine.

Recognition originally included a convenience fallback: `"coverage" in
name.lower()`. It silently captured authored views. A view called **"Data
Coverage Analysis"** — an entirely reasonable name for real architecture work —
was treated as generated scaffolding: it lost its layer bands, kept its redundant
containment connectors because
`_relocate_group_containment_connections_to_coverage` skipped it, and was laid out
as a pair grid. None of that was reported to the caller. The view simply came
back wrong.

<!-- SECTION:CONTEXT:END -->
## Decision
<!-- SECTION:DECISION:BEGIN -->

**Recognise the coverage view by explicit marker, never by name substring.**

`layout.is_coverage_view` accepts a view only if:

1. it carries the `COVERAGE_VIEW_PROPERTY_KEY` marker
   (`"mcp:relationship_coverage_view"`, `layout.py:112`), written by
   `_mark_coverage_view` on every view the MCP creates or adopts; or
2. its name is an **exact** match against the caller's `coverage_view_name`.

**There is deliberately no substring fallback.** Do not reintroduce it — three
tests fail if you do.

<!-- SECTION:DECISION:END -->
## Consequences
<!-- SECTION:CONSEQUENCES:BEGIN -->
- A user may name a view anything containing "coverage" without it being hijacked.
- The marker is a view property, so it survives a round trip through **both**
  formats: native `archi`, and exchange `archimate` since the pyArchimate 2.3
  pin (ARC-065.04). Up to 1.12 the exchange writer left view properties
  undeclared, `_strip_dangling_view_properties` dropped them, and the marker was
  lost on an exchange round trip — the price of not guessing from names. That
  repair is gone; `test_exchange_round_trip_keeps_view_properties_and_the_coverage_marker`
  pins the new behaviour.
- A file exported by a 1.12-pinned release has already lost the marker. For such
  a file, pass `coverage_view_name` once to have the view re-adopted and
  re-marked; after that the marker travels with it.
- Any new pass that needs to distinguish generated from authored views must use
  `is_coverage_view` rather than inventing its own name check.

**Enforced by:** `layout.is_coverage_view`, `_mark_coverage_view`,
`COVERAGE_VIEW_PROPERTY_KEY`, and the three tests that fail on a substring
fallback. Fixed in ARC-037.
<!-- SECTION:CONSEQUENCES:END -->
