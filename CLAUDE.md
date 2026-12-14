# Cloud Cost Optimizer: guide for Claude Code

Platform that analyzes cloud resources (EC2, EBS, S3), flags underused or inefficient ones, and estimates savings. **Estimates, never guarantees.**

## Stack
Python 3.12 + FastAPI + Pydantic + SQLAlchemy 2 + Alembic + Boto3; PostgreSQL (source of truth), MongoDB (metric telemetry, referenced by ID only), Redis + arq (queue, cache); React + TypeScript + Tailwind + Recharts + Axios + React Router; Docker Compose; GitHub Actions; pytest + moto.

## Non-negotiable rules
- Layering: routes -> services -> repositories. No business logic in routes. Rule engine (`app/engine`) is pure: no I/O.
- Two modes: `simulation` (default, deterministic seeds) and `aws` (STS AssumeRole, read-only). **Never store AWS secret keys. Never terminate/modify/resize/delete AWS resources.**
- A rule must never fire on one metric alone, and needs an observation window plus >= 80% data coverage; otherwise emit an "insufficient data" finding.
- Every finding carries: resource id/type, rule id, severity, confidence, evidence, explanation, suggested action, estimated savings (with pricing version), observation period.
- No hardcoded prices in code. Pricing lives in versioned config and is labeled an estimate.
- Never fabricate test results. Run tests; report real output.
- Never commit `.env` or credentials.

## Workflow
Work phase by phase (see README roadmap). Finish and verify a phase before starting the next. Windows PowerShell is the user's shell.

```powershell
cd backend
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -q                     # unit tests; integration tests skip unless RUN_INTEGRATION=1
ruff check .; ruff format --check .
docker compose up --build   # from repo root, needs .env
```

Schema changes: edit `app/models`, then `alembic revision --autogenerate -m "..."` and review the
file by hand (autogenerate against SQLite bakes in SQLite defaults). `tests/test_migrations.py`
fails if migrations and models drift.

## Layout (backend)
`app/models` ORM models · `app/db` engine/session, Mongo setup, Alembic helpers ·
`app/services` business logic · `app/schemas` Pydantic I/O · `app/api` routes + deps ·
`migrations/` Alembic (folder is not named `alembic` to avoid shadowing the package).

## Current status
Phase 3 (models, Alembic, Mongo, readiness) done; verified locally with unit tests (SQLite + offline
PG SQL). Not yet run: `docker compose up` (Docker Desktop not installed on dev machine as of
2026-12-14) and the Postgres/Mongo/Redis integration tests (run in CI). Next: Phase 4 (auth + ownership).
