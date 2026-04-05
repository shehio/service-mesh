"""API service configuration via Pydantic BaseSettings.

Mirrors services/matchmaker/src/config.py and services/analyzer/src/config.py
patterns. All configuration is driven by environment variables.
"""
from __future__ import annotations

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """API service configuration loaded from environment variables."""

    # Database (same CloudNativePG secret as matchmaker/analyzer)
    database_url: str = (
        "postgresql+asyncpg://app:app@chess-db-rw.chess-infra.svc.cluster.local:5432/app"
    )

    # Elasticsearch
    elasticsearch_url: str = (
        "http://chess-es-es-http.chess-infra.svc.cluster.local:9200"
    )
    es_index_name: str = "chess-games"

    # Matchmaker proxy target (used by /api/v1/live-games in plan 05-02)
    matchmaker_url: str = "http://matchmaker.chess-services.svc.cluster.local:8000"

    # Bulk PGN export hard cap (used in plan 05-02)
    max_bulk_pgn_games: int = 10_000

    model_config = {"env_prefix": "", "case_sensitive": False}

    @property
    def async_database_url(self) -> str:
        """Transform postgresql:// to postgresql+asyncpg:// for asyncpg driver.

        CloudNativePG secret provides postgresql:// but asyncpg requires
        postgresql+asyncpg:// prefix. Mirrors matchmaker/analyzer config.
        """
        url = self.database_url
        if url.startswith("postgresql://") and not url.startswith("postgresql+"):
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
        return url
