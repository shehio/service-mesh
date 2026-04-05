"""Async Elasticsearch client factory.

Copied verbatim from services/matchmaker/src/es/client.py so the api service
talks to the same ES cluster with the same client pattern. Pinned to ES 8.x
client per CLAUDE.md (ES 9 client is incompatible with ES 8 server).
"""

from elasticsearch import AsyncElasticsearch


def create_es_client(url: str) -> AsyncElasticsearch:
    """Create an async Elasticsearch client."""
    return AsyncElasticsearch(url)
