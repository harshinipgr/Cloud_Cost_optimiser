# Cloud Cost Optimizer

Analyzes cloud infrastructure (EC2, EBS, S3), identifies underutilized or inefficiently configured resources, and produces explainable optimization recommendations with **estimated** monthly savings.

> Status: under active development (Phase 3 of 14: data layer). Nothing here is deployed yet.

## Key ideas
- **Two modes:** Simulation (default, deterministic data, no AWS account needed) and AWS (read-only, STS AssumeRole, no stored secret keys).
- **Rule engine:** every finding is traceable to the metrics and rule that produced it, with severity, confidence and observation window. No rule fires on a single metric.
- **Cost engine:** versioned, configurable pricing; savings are always labeled estimates.

## Architecture
```mermaid
flowchart LR
  UI[React + TS] -->|JWT| API[FastAPI]
  API --> SVC[Services] --> REPO[Repositories]
  REPO --> PG[(PostgreSQL)]
  REPO --> MG[(MongoDB)]
  API --> RQ[(Redis / arq)] --> WK[Worker]
  WK --> PROV{Provider}
  PROV --> SIM[Simulation]
  PROV --> AWS[AWS boto3]
  WK --> ENG[Rule engine] --> COST[Cost engine]
```

## Local setup (Windows PowerShell)
```powershell
Copy-Item .env.example .env      # then edit secrets
cd backend
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -q
cd ..
docker compose up --build        # API at http://localhost:8000/health
```

The backend container runs `alembic upgrade head` and `python -m app.db.mongo_init` before starting.

| Endpoint | Purpose |
|---|---|
| `GET /health` | Liveness: process is up (no dependency checks) |
| `GET /health/ready` | Readiness: Postgres reachable and migrated to head, MongoDB and Redis reachable. 200 or 503 |

## Data model
PostgreSQL (source of truth): `users` → `cloud_accounts` → `resources`, `analysis_runs` → `findings`.
MongoDB: `metric_samples`, a time series collection (TTL `METRICS_RETENTION_DAYS`) keyed by the
Postgres `resources.id`. Database constraints enforce the finding rules: confidence and data coverage
in [0, 1], and every `recommendation` must carry an estimated saving plus a pricing version.

## Roadmap
| Phase | Scope | Status |
|---|---|---|
| 1 | Requirements and architecture | done |
| 2 | Repo setup, Compose, CI skeleton | done (pytest + ruff verified; Compose not yet run) |
| 3 | DB models, Alembic, Mongo, readiness | done (unit-verified; integration tests run in CI) |
| 4 | Auth + ownership checks | next |
| 5-6 | Simulation provider, metrics | |
| 7-8 | Rule engine, cost engine | |
| 9-10 | Full API, arq worker | |
| 11 | React dashboard | |
| 12-14 | E2E tests, CI/CD, deployment, docs | |

## Known limitations
Early stage: only the health endpoints exist. Unit tests and lint pass locally (Python 3.13; the
image and CI use 3.12). `docker compose up` and the integration tests against real
Postgres/MongoDB/Redis have not yet been run on a dev machine; CI runs the integration tests.
