"""SQLAlchemy ORM models for games and moves tables (per D-05 schema)."""

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import JSON


class Base(DeclarativeBase):
    """Base class for all ORM models."""

    pass


class GameModel(Base):
    """A completed chess game record (per D-05 games table schema)."""

    __tablename__ = "games"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    white: Mapped[str] = mapped_column(String(100))
    black: Mapped[str] = mapped_column(String(100))
    result: Mapped[str] = mapped_column(String(10))
    termination: Mapped[str] = mapped_column(String(50))
    pgn: Mapped[str] = mapped_column(Text)
    move_count: Mapped[int] = mapped_column(Integer)
    opening_eco: Mapped[str | None] = mapped_column(String(10), nullable=True)
    time_control: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    es_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    moves: Mapped[list["MoveModel"]] = relationship(
        back_populates="game", cascade="all, delete-orphan"
    )


class MoveModel(Base):
    """A single move within a game, with engine evaluation data (per D-05 moves table schema)."""

    __tablename__ = "moves"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("games.id"), index=True)
    move_number: Mapped[int] = mapped_column(Integer)
    color: Mapped[str] = mapped_column(String(5))
    move_uci: Mapped[str] = mapped_column(String(10))
    move_san: Mapped[str] = mapped_column(String(10))
    fen_after: Mapped[str] = mapped_column(Text)
    eval_cp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    depth: Mapped[int] = mapped_column(Integer, default=0)
    pv: Mapped[str] = mapped_column(Text, default="")
    nodes: Mapped[int] = mapped_column(BigInteger, default=0)
    nps: Mapped[int] = mapped_column(BigInteger, default=0)
    time_ms: Mapped[int] = mapped_column(Integer, default=0)

    game: Mapped["GameModel"] = relationship(back_populates="moves")


class EngineRatingModel(Base):
    """Per-engine Elo rating row (per Phase 4 D-07).

    One row per engine. Created lazily by the analyzer on first game for a new engine,
    or pre-seeded at analyzer startup from ENGINE_LIST env var (see Phase 4 Plan 04-04).
    Matchmaker does NOT read or write this table — it exists here only so Alembic
    autogenerate can see it via Base.metadata (per Phase 4 RESEARCH.md Pitfall 3).
    """

    __tablename__ = "engine_ratings"

    name: Mapped[str] = mapped_column(String(100), primary_key=True)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    games_played: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    wins: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    draws: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    losses: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
