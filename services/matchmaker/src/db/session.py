"""FastAPI dependency for getting async database sessions."""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

# Session factory set at application startup
_session_factory: async_sessionmaker | None = None


def set_session_factory(factory: async_sessionmaker) -> None:
    """Set the global async session factory (called at app startup)."""
    global _session_factory
    _session_factory = factory


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session. For use as a FastAPI dependency."""
    if _session_factory is None:
        raise RuntimeError("Session factory not initialized -- call set_session_factory() at startup")
    async with _session_factory() as session:
        yield session
