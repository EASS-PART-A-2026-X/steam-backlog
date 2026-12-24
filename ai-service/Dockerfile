# syntax=docker/dockerfile:1
FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /uvx /bin/

RUN useradd --create-home --uid 10001 appuser

WORKDIR /app

ENV UV_NO_DEV=1 \
    UV_COMPILE_BYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project

COPY app ./app
RUN chown -R appuser:appuser /app

USER appuser

EXPOSE 8001

CMD ["fastapi", "run", "app/main.py", "--host", "0.0.0.0", "--port", "8001"]
