"""API elasticsearch package — re-exports client factory and query builders."""
from src.es.client import create_es_client
from src.es.queries import build_games_query

__all__ = ["create_es_client", "build_games_query"]
