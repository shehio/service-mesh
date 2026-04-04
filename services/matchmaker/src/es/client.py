"""Async Elasticsearch client factory."""

from elasticsearch import AsyncElasticsearch


def create_es_client(url: str) -> AsyncElasticsearch:
    """Create an async Elasticsearch client."""
    return AsyncElasticsearch(url)
