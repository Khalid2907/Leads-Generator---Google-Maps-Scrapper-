# ADR 0002 — Adaptive quadtree acquisition with a durable cell queue

- **Status:** Accepted
- **Date:** 2026-11-26

## Context
Places API (New) Text Search returns at most 60 results per query (3 pages × 20) and Nearby Search at most 20.
A single request over a 10 km radius therefore cannot return "all dentists". Searches can take minutes, must
survive worker restarts, and must report truthful progress and cost.

## Decision
- The search area (circle/polygon) is covered by an initial square grid; each cell is a rectangle-restricted
  Text Search (`locationRestriction.rectangle`, `includedType` + `strictTypeFiltering` when a type is known).
- A cell that returns the provider maximum (saturated) is split into four children, down to a minimum cell size
  (default 250 m). Cells still saturated at minimum size are recorded as coverage warnings.
- Cells are persisted in `search_cells` (Postgres) and claimed with `FOR UPDATE SKIP LOCKED`; Redis/arq only
  dispatches work. Resuming = re-claiming `pending`/`failed` cells. Upserts are idempotent on
  `(workspace_id, provider, external_id)`.
- Progress is `cells_done / cells_total` (total grows as cells split) plus real request/result/cost counters.
- A pre-flight estimate (min/expected/max requests and cost) is shown and a budget cap is enforced.

## Consequences
- Recall is bounded by provider coverage, which the UI states explicitly.
- Cost scales with density; the estimate + budget cap protect the user.
