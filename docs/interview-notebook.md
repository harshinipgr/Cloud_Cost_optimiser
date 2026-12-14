# Engineering interview notebook

Grows with each phase. Each entry: why this choice, alternatives, trade-offs, failure modes.

## Phase 2: Setup

**Why pydantic-settings for config?** Typed, validated env vars; the app fails fast at startup if `JWT_SECRET_KEY` is missing or too short. Alternative: raw `os.environ` (no validation).

**Why an app factory (`create_app`)?** Tests build a fresh app with test settings; avoids import-time global state.

**Why a Docker healthcheck on every service?** `depends_on: condition: service_healthy` removes startup races (API booting before Postgres accepts connections).

**Why Postgres as source of truth and Mongo referenced by ID only?** No cross-database transactions exist, so duplicating data across them creates inconsistency. Mongo holds high-volume telemetry; Postgres holds anything relational or auditable.

**Likely questions**
- Why not just Postgres for metrics (TimescaleDB)? When would you switch?
- BackgroundTasks vs arq vs Celery: what happens to a job if the container restarts?
- Why a non-root user in the Dockerfile?

## Phase 3: Data layer

**Why enforce finding rules with CHECK constraints, not only in Python?** The database is the last line of defence. A recommendation without a priced estimate, or a confidence of 1.2, cannot be stored whatever code path (worker, script, future API) writes it. Cost: constraint changes need a migration.

**Why VARCHAR + CHECK instead of native PostgreSQL ENUM?** Adding a value to a native enum needs `ALTER TYPE ... ADD VALUE`, which historically could not run inside a transaction and cannot be removed. A CHECK constraint is changed by an ordinary transactional migration.

**Why a time series collection for metrics?** MongoDB buckets samples per `meta` (resource + metric) internally, which gives good compression and cheap range scans. TTL (`expireAfterSeconds`) handles retention without a cleanup job. Trade-off: time series collections restrict updates and deletes, which suits append-only telemetry.

**Why are migrations run at container start?** Simple and correct for one replica. With N replicas they would race (Alembic has no lock by default), so in production run `alembic upgrade head` as a one-off job or init container before rolling out the app.

**Why separate liveness (`/health`) and readiness (`/health/ready`)?** If liveness checked Postgres, a database blip would make the orchestrator restart every healthy API container, turning a partial outage into a total one. Readiness only takes the instance out of the load balancer.

**Why does readiness check the Alembic revision?** A reachable but unmigrated database would accept connections and then fail at the first query. `migrations_pending` makes a forgotten migration visible.

**Why do probes report status only, never error text?** Driver errors can include hostnames, usernames or DSNs. The endpoint is unauthenticated, so it returns `ok/unavailable/timeout` and logs only the exception type.

**Why PyMongo's async client instead of Motor?** Motor was deprecated in favour of `pymongo.AsyncMongoClient` (native asyncio, no thread pool), and Motor reached end of life in May 2026.

**Why sync SQLAlchemy in an async app?** Simpler code and mature tooling; sync endpoints run in FastAPI's thread pool. Async probes call the sync engine through `run_in_threadpool`. Switch to `AsyncSession` if thread pool saturation shows up under load.

**How is model/migration drift prevented?** `tests/test_migrations.py` upgrades an empty DB to head and runs Alembic's `compare_metadata` against the models (SQLite locally, real Postgres in CI). It also renders the Postgres SQL offline, so dialect bugs (e.g. a SQLite-only default) are caught without a database.

**Likely questions**
- Findings reference resources with ON DELETE CASCADE: should findings survive resource deletion for audit? (Soft-delete resources instead?)
- How would you partition `findings` when it reaches hundreds of millions of rows?
- What happens to readiness if Mongo is slow but up? (Timeout per probe, all probes concurrent.)
