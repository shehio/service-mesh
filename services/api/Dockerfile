# syntax=docker/dockerfile:1
# Stage 1: Builder - install dependencies with uv
FROM python:3.13-slim-bookworm AS builder

RUN pip install uv

WORKDIR /app
COPY pyproject.toml ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv pip install --system --no-cache-dir -r pyproject.toml

# Stage 2: Runtime - minimal image with tini and non-root user
FROM python:3.13-slim-bookworm AS runtime

RUN apt-get update && apt-get install -y --no-install-recommends tini && rm -rf /var/lib/apt/lists/*
RUN groupadd -r -g 1001 app && useradd -r -u 1001 -g app app

COPY --from=builder /usr/local/lib/python3.13/site-packages /usr/local/lib/python3.13/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

WORKDIR /app
COPY src/ ./src/
# Migrations live in matchmaker only (single chain per D-07 and RESEARCH.md Pitfall 2 — api image must contain zero migration tooling)

USER 1001
EXPOSE 8080

ENTRYPOINT ["tini", "--"]
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8080"]
