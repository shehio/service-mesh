"""Analyzer service configuration via Pydantic BaseSettings.

Mirrors the matchmaker Settings pattern from services/matchmaker/src/config.py.
All config is driven by environment variables.
"""
from __future__ import annotations

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Analyzer configuration loaded from environment variables."""

    # Database (same CloudNativePG secret as matchmaker)
    database_url: str = "postgresql+asyncpg://app:app@chess-db-rw.chess-infra.svc.cluster.local:5432/app"

    # Engine list for pre-seeding engine_ratings (RESEARCH.md Pitfall 2)
    # Same format as matchmaker: "name1=url1,name2=url2,..."
    # We only use the NAMES on the analyzer side.
    engine_list: str = ""

    # Backfill loop
    backfill_interval_s: int = 60
    backfill_batch_size: int = 50

    # Service identity (for logs + /status)
    service_name: str = "analyzer"

    model_config = {"env_prefix": "", "case_sensitive": False}

    @property
    def async_database_url(self) -> str:
        """Transform postgresql:// to postgresql+asyncpg:// for asyncpg driver.

        CloudNativePG secret provides postgresql:// but asyncpg requires
        postgresql+asyncpg:// prefix. Mirrors matchmaker/src/config.py.
        """
        url = self.database_url
        if url.startswith("postgresql://") and not url.startswith("postgresql+"):
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
        return url

    def parse_engine_names(self) -> list[str]:
        """Parse engine_list into a list of engine names (ignoring URLs).

        Format: "name1=url1,name2=url2,..." -> ["name1", "name2", ...]
        Empty engine_list returns [].
        """
        names: list[str] = []
        if not self.engine_list.strip():
            return names
        for entry in self.engine_list.split(","):
            entry = entry.strip()
            if "=" not in entry:
                continue
            name, _url = entry.split("=", 1)
            names.append(name.strip())
        return names
