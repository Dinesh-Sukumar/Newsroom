# Release readiness audit

Status: NOT READY for controlled production release.

## Evidence from repository inspection (2026-11-25)

- `backend/app/main.py` uses process-local dictionaries for sources and articles.
- SQLAlchemy models are partial and are not used by API handlers.
- No tested Alembic migration chain or PostgreSQL integration is present.
- Authentication and backend RBAC are not wired into protected routes.
- Celery, Redis, Compose services, public/admin frontends, and CI release checks have not been validated end to end.
- RSS fetch/parse and deterministic duplicate/editorial helpers exist, but the collector does not persist; the policy helpers are not integrated into publishing.
- Automated test suite and benchmark evidence are absent.
- Backup restore, monitoring, and production deployment have not been exercised.

## Critical remediation backlog

1. Replace in-memory API state with PostgreSQL repositories and complete migrations.
2. Implement authentication, session revocation, RBAC, rate limits, and audit trails.
3. Enforce source permissions on collection and publication paths.
4. Implement durable ingestion, transactional outbox, Celery scheduling, idempotent workers, and recovery.
5. Connect evidence, editorial version approvals, publishing, correction, and retraction to persistent storage.
6. Build Compose services and real API-backed frontend; validate startup and builds.
7. Add deterministic unit/integration/security/concurrency tests; run migrations and tests against PostgreSQL/Redis.
8. Implement backup/restore, observability, security scans, load measurements, and operational documentation.

## Gate status

| Gate | Status | Evidence |
|---|---|---|
| Persistent storage | Failed | API contains process-local dictionaries |
| Migrations | Failed | No validated migration execution |
| Authentication/RBAC | Failed | Not connected to routes |
| Permission enforcement | Failed | Not integrated end to end |
| Durable collection/orchestration | Failed | RSS module is fetch/parse only |
| Editorial/publishing integrity | Failed | Rules are standalone, API remains in-memory |
| Automated tests | Failed | No meaningful tests executed |
| Production build/deployment | Unvalidated | No Compose startup or frontend build evidence |
| Backups/restoration | Unvalidated | No restore run |
| Performance/security | Unvalidated | No measured benchmark or audit scan |

No live source permissions, provider credentials, performance results, or production readiness are asserted.
