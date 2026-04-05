"""API elasticsearch package — re-exports client factory."""
from src.es.client import create_es_client

__all__ = ["create_es_client"]
