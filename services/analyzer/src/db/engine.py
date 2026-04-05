"""Async SQLAlchemy engine and session factory creation.

Copied verbatim from services/matchmaker/src/db/engine.py — analyzer and
matchmaker share the same database and the same Base.metadata (analyzer keeps
a duplicate copy of the ORM per Plan 04-01 revision 1 drift-warning docstring),
so they use identical engine construction.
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
    attributes after commit — load-bearing for process_game() which touches
    engine_ratings rows after session.commit() for logging (Phase 3 Pitfall 3).
    """
    return async_sessionmaker(engine, expire_on_commit=False)
