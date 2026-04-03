"""Test service for Chess Engine Arena infrastructure validation.

Validates connectivity to PostgreSQL and Elasticsearch through the Istio mesh.
This service is temporary -- removed after infrastructure pipeline is confirmed working.
"""

import os

import asyncpg
import httpx
from fastapi import FastAPI

app = FastAPI(
    title="Chess Arena Test Service",
    description="Infrastructure validation service for Chess Engine Arena",
    version="0.1.0",
)


@app.get("/")
async def root():
    """Service index with available endpoints."""
    return {
        "service": "test-service",
        "message": "Chess Engine Arena infrastructure validation",
        "endpoints": ["/healthz", "/test/pg", "/test/es"],
    }


@app.get("/healthz")
async def healthz():
    """Health check endpoint used by Kubernetes probes."""
    return {"status": "ok"}


@app.get("/test/pg")
async def test_postgres():
    """Test PostgreSQL connectivity via asyncpg.

    Connects to PostgreSQL using environment variables injected by Kubernetes:
    - PG_HOST: chess-db-rw.chess-infra.svc.cluster.local
    - PG_PORT: 5432
    - PG_DATABASE: chess_arena
    - PG_USER: chess_user
    - PG_PASSWORD: from chess-db-app secret (via secretKeyRef in Helm values)
    """
    host = os.environ.get("PG_HOST", "localhost")
    port = int(os.environ.get("PG_PORT", "5432"))
    database = os.environ.get("PG_DATABASE", "chess_arena")
    user = os.environ.get("PG_USER", "chess_user")
    password = os.environ.get("PG_PASSWORD", "")

    try:
        conn = await asyncpg.connect(
            host=host,
            port=port,
            database=database,
            user=user,
            password=password,
        )
        try:
            result = await conn.fetchval("SELECT 1")
            return {"postgres": "connected", "result": result}
        finally:
            await conn.close()
    except Exception as e:
        return {"postgres": "error", "detail": str(e)}


@app.get("/test/es")
async def test_elasticsearch():
    """Test Elasticsearch connectivity via httpx.

    Connects to Elasticsearch using environment variables:
    - ES_HOST: chess-es-es-http.chess-infra.svc.cluster.local
    - ES_PORT: 9200
    """
    host = os.environ.get("ES_HOST", "localhost")
    port = os.environ.get("ES_PORT", "9200")
    url = f"http://{host}:{port}/_cluster/health"

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url)
            data = response.json()
            return {"elasticsearch": "connected", "health": data.get("status", "unknown")}
    except Exception as e:
        return {"elasticsearch": "error", "detail": str(e)}
