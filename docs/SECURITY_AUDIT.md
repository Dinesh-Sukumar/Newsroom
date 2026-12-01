# Security audit — 2026-11-25

Release status: NOT READY. No public deployment authorised or performed.

## Remediated and regression tested
- RSS DNS rebinding: transport now connects to the validated public IP, while retaining the original TLS hostname for certificate verification.
- Redirect SSRF: every destination is resolved and checked, with a bounded redirect count.
- Response exhaustion: bounded streaming reads, request deadline and compressed-response rejection.
- Unsafe URL schemes, credentials in URLs, non-443 ports, private/link-local and mixed DNS answers are rejected.
- Canonical URLs retain query identifiers, preventing different articles from collapsing solely because their query differs.
- Editorial evidence counts of zero or less fail closed.
- Missing Feedparser runtime dependency is declared and installed.
- Known dependency advisories found in pip, PyJWT, pytest, setuptools and Starlette were remediated by upgrading; project pins updated.

## Executed checks
- 28 deterministic tests pass, including non-development startup refusal and disallowed CORS origins.
- Bandit on backend/app exits 0 with no findings. This does not imply that authentication or business rules are secure.
- pip-audit reports no known vulnerabilities for installed packages. The local project is not on PyPI and is excluded from advisory lookup.
- pip check: no broken requirements.
- FastAPI health and OpenAPI smoke checks pass after dependency updates.

## Unresolved release blockers
- API uses in-memory dictionaries and unauthenticated administrative mutations.
- No session rotation, backend RBAC, login rate limiting or audit integration.
- The unfinished API refuses non-development startup. This is a deployment guard, not an authentication implementation.
- Collector is not permission-gated by an integrated scheduler/repository.
- Published content is not tied transactionally to a specific approved version and evidence set.
- Citizen media scanning, private storage, consent lifecycle, signed partner hooks and replay protection are missing.
- No production deployment, off-site backup restoration, task interruption recovery or capacity validation.
- AI budgets and prompt-injection controls are not integrated.
- DNS lookup itself uses the operating system resolver timeout; transport deadline does not forcibly cancel a blocked resolver.
- Download limits are per fetch; fleet-level concurrency/rate enforcement remains outstanding.

Never interpret local test/scan success as clearance for a production release.
