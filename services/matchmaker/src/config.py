"""Matchmaker service configuration via Pydantic BaseSettings.

All configuration is driven by environment variables. Pydantic BaseSettings
automatically reads from env vars (case-insensitive) and validates types.
"""

from __future__ import annotations

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Matchmaker configuration loaded from environment variables."""

    # Engine configuration
    engine_list: str = ""  # "name1=url1,name2=url2,..."

    # Time control
    default_movetime: int = 1000  # ms

    # Adjudication thresholds (same env vars as game-manager)
    draw_score_threshold: int = 10
    draw_move_count: int = 10
    draw_min_move: int = 40
    resign_score_threshold: int = -500
    resign_move_count: int = 5
    resign_min_move: int = 40

    # Database
    database_url: str = "postgresql+asyncpg://app:app@chess-db-rw.chess-infra.svc.cluster.local:5432/app"

    # Elasticsearch
    elasticsearch_url: str = "http://chess-es-es-http.chess-infra.svc.cluster.local:9200"
    es_index_name: str = "chess-games"
    es_backfill_interval_s: int = 60
    es_backfill_batch_size: int = 50

    # Analyzer service (Phase 4) — empty string disables push
    analyzer_url: str = "http://analyzer.chess-services.svc.cluster.local:8000"

    # Opening book
    opening_book_path: str = ""  # empty = disabled, path to .bin file
    opening_book_min_depth: int = 4
    opening_book_max_depth: int = 8

    # Concurrency
    game_delay_seconds: float = 1.0  # delay between scheduling rounds

    model_config = {"env_prefix": "", "case_sensitive": False}

    @property
    def async_database_url(self) -> str:
        """Transform postgresql:// to postgresql+asyncpg:// for asyncpg driver.

        CloudNativePG secret provides postgresql:// but asyncpg requires
        postgresql+asyncpg:// prefix. This property handles the transformation
        so main.py can use settings.async_database_url unconditionally.
        """
        url = self.database_url
        if url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
        return url
