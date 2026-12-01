# Bengaluru source directory import report

The supplied Word document was extracted with `python-docx`. It contains 175 numbered URL entries and 50 prospective partner slots. The imported directory manifest is `backend/app/database/data/bengaluru_source_directory.json`.

PostgreSQL has 175 traceable directory entries, all mapped to a source, and six prospective partner categories totaling 50 slots. The source registry has 182 distinct records, including earlier records. Only one source is enabled. Repeating the import added zero new sources. The current migration is `c83d2f417a19`.

URL syntax was checked during import; this is not proof of reachability, ownership, RSS support or collection permission. The 50 Google News locality feeds are recorded as robots blocked. All imported candidates remain disabled and require robots, endpoint and rights review. The existing GDELT discovery source last returned HTTP 429; the actual database had zero fetched reports when checked.

The importer records category, suggested adapter, language, editorial coverage, priority and polling interval. Those values are configuration defaults, not proof that an adapter is implemented. The requested website extraction, social/API collection, Celery scheduling, event/evidence/drafting and publishing workflows remain incomplete.

Validation on 2026-11-26: migration upgrade and schema check passed; 40 backend tests passed; dashboard production build passed; two Playwright tests passed against isolated PostgreSQL fixture data. These checks do not establish production readiness or validate every live source.
