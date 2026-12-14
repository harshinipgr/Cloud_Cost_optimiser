FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
# Bring schemas to head, then serve. Fine for one dev/single-replica container; with several
# replicas, run migrations as a separate one-off job instead (see docs/interview-notebook.md).
CMD ["sh", "-c", "alembic upgrade head && python -m app.db.mongo_init && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
