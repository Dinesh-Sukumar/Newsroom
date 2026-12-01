# Permanent Engineering Rules

This repository is a commercial production software project, not an MVP or proof of concept.

- Implement complete functionality, not scaffolding or placeholders.
- Never silently reduce requirements or omit features.
- Use persistent storage and real API integrations.
- Repair incomplete prerequisites instead of stopping.
- Preserve existing working functionality.
- Make routine engineering decisions independently.
- Execute commands, run tests, fix failures and retest.
- Never fabricate test results or operational data.
- Enforce security, copyright, privacy and editorial controls.
- Maintain `docs/PROJECT_STATE.md` and `docs/REQUIREMENTS_TRACEABILITY.md` across sessions.
- When approaching execution limits, save progress and exact remaining tasks, including next executable commands and validation outcomes.
- Continue independent implementation when external dependencies are blocked.
- Never declare production readiness without successful validation.

Follow this execution cycle:

Inspect → Implement → Execute → Test → Fix → Retest → Document.

At the start of each engineering session, read this file and the project state and traceability records; inspect actual code before relying on historical status claims.

## Existing platform safeguards

- Treat this repository as a production news platform; never return fabricated records from API endpoints.
- PostgreSQL is the source of truth. Do not add in-memory fallback storage.
- Unknown source permissions mean disabled collection. Discovery access does not imply republication rights.
- Keep external integrations disabled until credentials and permissions are configured.
- Protect collection against SSRF, unsafe redirects, oversized responses, timeouts, and duplicate ingestion.
- Run focused tests and report only checks that actually passed. Update `docs/PROJECT_STATE.md` after each implementation batch.
- Keep secrets in environment variables; never commit credentials.
