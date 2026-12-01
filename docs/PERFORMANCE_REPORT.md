# Performance validation

No production load benchmark has been completed. The existing in-memory API is unsuitable for validating persistence, concurrency, recovery or database latency targets.

Unvalidated targets: 225 sources, 5,000 raw reports/day, 500 events/day, 200 articles/day and 100 concurrent readers. No inference about 24/7 reliability follows from a short local run.

Required next workload: controlled feed server, actual PostgreSQL + Redis + Celery, unique fixture identifiers, duplicate deliveries, worker interruptions and public read traffic. Record CPU/RAM, database size, p50/p95/p99, error counts, duplicate counts and committed-report reconciliation. Do not use third-party news servers as load targets.

The INR 1,500–3,500 monthly figure remains a planning target; no hosting or AI bill has been measured.
