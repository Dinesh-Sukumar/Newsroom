# Local validation and incident runbook

Run from the repository root on Windows:
1. .venv\Scripts\python.exe -m pytest backend/tests -q
2. .venv\Scripts\python.exe -m pip check
3. .venv\Scripts\python.exe -m bandit -r backend/app -q
4. .venv\Scripts\python.exe -m pip_audit --local --progress-spinner off

Docker recovery: start Docker Desktop, wait for its Linux engine to become healthy, then run docker version and docker info. Resolve Docker/WSL startup errors before attempting database validation. A functioning Docker CLI alone does not establish a functioning engine.

Do not execute production deployment: persistent API storage, authentication, migration revisions, task processing and recovery are incomplete. The existing Compose file is development groundwork and has no validated release path.

If credentials are exposed, revoke them at the provider first, rotate local configuration, inspect logs/access and document the incident. Never log secrets or full citizen contact data.

No backup or restore procedure has been certified. Production rollout requires encrypted off-site configuration and a verified restore into a separate database, with measured recovery times.
