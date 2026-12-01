# SpandanaTV source integration report

Date: 2026-11-30

The supplied `Bengaluru_SpandanaTV_Source_Registry.pdf` was reviewed as a 41-page catalogue. It contains 54 source IDs from GOV-01 through AUD-03. The source rows, official URLs, beats, geography, collection guidance, permission class, reliability tier, editor assignment and sensitivity rules are preserved in `config/sources/bengaluru_sources.json` and PostgreSQL.

Import result:

- 54 PDF registry records present in PostgreSQL.
- 35 new source rows created and 19 existing rows enriched without losing their existing source records.
- Four records intentionally have no URL because the PDF says the publisher, association, subscriber form and submission endpoints are to be entered after agreement/creation.
- Shared URLs retain separate PDF source IDs; they are not collapsed into one registry record.
- All imported PDF records are disabled pending permission review. The PDF explicitly says its access flag is not legal clearance.

The importer is idempotent: `python -m app.database.import_pdf_source_registry` can be rerun without duplicate source IDs or permissions.

The existing RSS/government collectors remain the operational collection path. Website, court, FIR, app, YouTube, analytics and community sources are registered for later source-specific integration but are not silently scraped or treated as news.
