"""Async session Depends() helper for FastAPI routes."""
from __future__ import annotations

from typing import AsyncGenerator

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession


async def get_session(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """Yield an AsyncSession per request from the lifespan-owned factory."""
    session_factory = request.app.state.session_factory
    async with session_factory() as session:
        yield session
