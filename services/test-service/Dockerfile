# syntax=docker/dockerfile:1
# Stage 1: Builder - install dependencies with uv
FROM python:3.13-slim-bookworm AS builder

RUN pip install uv

WORKDIR /app
COPY pyproject.toml ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv pip install --system --no-cache-dir -r pyproject.toml

# Stage 2: Runtime - minimal image with non-root user
FROM python:3.13-slim-bookworm AS runtime

RUN groupadd -r app && useradd -r -g app app

COPY --from=builder /usr/local/lib/python3.13/site-packages /usr/local/lib/python3.13/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

WORKDIR /app
COPY src/ ./src/

USER app
EXPOSE 8000

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
