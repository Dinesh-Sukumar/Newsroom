# Source validation report

Validation performed on 2026-11-30:

- Alembic migration `d2a4f2b1c8aa` applied successfully.
- `alembic check` reports no pending schema operations.
- The PDF registry JSON contains 54 records.
- PostgreSQL contains 54 distinct `registry_source_id` values; no IDs are missing.
- Four records have no URL because the source catalogue itself leaves those endpoints to be created or agreed later.
- The PDF's first two pages were rendered with Poppler and visually checked against the extracted source-ID/owner table.
- Existing backend tests: 40 passed; Ruff passed.

URL reachability, RSS discovery, robots rules, freshness and permission checks are deliberately not inferred from the PDF. They must be performed per source before activation. The existing operational dashboard exposes source health and collection history for that follow-up validation.
