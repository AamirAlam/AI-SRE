FROM ghcr.io/astral-sh/uv:0.8.3 AS uv
FROM python:3.12.11-slim-bookworm
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY src/ src/
RUN uv sync --locked --no-dev
COPY alembic.ini ./
COPY migrations/ migrations/
ENV PATH="/app/.venv/bin:$PATH"
CMD ["/bin/sh", "-ec", "alembic upgrade head && exec uvicorn ai_sre.api:create_app --factory --host 0.0.0.0 --port ${PORT:-8000}"]
