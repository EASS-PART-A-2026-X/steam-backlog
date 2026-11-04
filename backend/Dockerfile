FROM ghcr.io/astral-sh/uv:0.13.1 AS uv
FROM python:3.14-slim

COPY --from=uv /uv /uvx /bin/

WORKDIR /app

# Add /app to Python import path
ENV PYTHONPATH=/app

# Install dependencies with cache mount
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --frozen --no-install-project

# Copy application source code
COPY . /app

# Sync project
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked

# Setup non-root user and persistent data folder
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/data && chown appuser /app/data

USER appuser

EXPOSE 8000

CMD ["uv", "run", "fastapi", "run", "app/main.py", "--port", "8000"]
