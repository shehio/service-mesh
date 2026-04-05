"""Async SQLAlchemy engine and session factory creation.

Copied verbatim from services/matchmaker/src/db/engine.py — matchmaker owns the
canonical schema (Phase 4 D-07), and the api service reads from the same
database using the same Base.metadata layout. The api service keeps a
duplicate copy of the ORM (see src/db/models.py drift-warning docstring), so it
uses identical engine construction.
"""

from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine


def create_db_engine(
    database_url: str,
    pool_size: int = 5,
    max_overflow: int = 10,
) -> AsyncEngine:
    """Create async SQLAlchemy engine.

    URL MUST use postgresql+asyncpg:// prefix (Pitfall 1 from Phase 3 Research).
    """
    return create_async_engine(
        database_url,
        pool_size=pool_size,
        max_overflow=max_overflow,
        echo=False,
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker:
    """Create async session factory.

    expire_on_commit=False prevents DetachedInstanceError when accessing
    attributes after commit — harmless for the read-only api service but kept
    for symmetry with matchmaker/analyzer (Phase 3 Pitfall 3).
    """
    return async_sessionmaker(engine, expire_on_commit=False)
