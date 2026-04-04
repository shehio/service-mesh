"""Async SQLAlchemy engine and session factory creation."""

from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine


def create_db_engine(
    database_url: str,
    pool_size: int = 5,
    max_overflow: int = 10,
) -> AsyncEngine:
    """Create async SQLAlchemy engine.

    URL MUST use postgresql+asyncpg:// prefix (Pitfall 1 from Research).
    """
    return create_async_engine(
        database_url,
        pool_size=pool_size,
        max_overflow=max_overflow,
        echo=False,
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker:
    """Create async session factory.

    expire_on_commit=False prevents MissingGreenlet/DetachedInstanceError
    when accessing game attributes after commit (Pitfall 3 from Research).
    """
    return async_sessionmaker(engine, expire_on_commit=False)
