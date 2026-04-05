"""engine_ratings and games.processed_at

Revision ID: 0004_engine_ratings_and_processed_at
Revises: 608bf961ceee
Create Date: 2026-04-04

Phase 4 schema deltas per CONTEXT.md D-07 (engine_ratings table) and D-04
(games.processed_at column for analyzer backfill tracking).
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
# NOTE: must fit alembic_version.version_num VARCHAR(32) — full name was 38 chars.
revision: str = "0004_engine_ratings"
down_revision: Union[str, None] = "608bf961ceee"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Phase 4 D-07: engine_ratings table (one row per engine, current rating only)
    op.create_table(
        "engine_ratings",
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("games_played", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("wins", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("draws", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("losses", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("name"),
    )

    # Phase 4 D-04: games.processed_at for analyzer backfill tracking
    op.add_column(
        "games",
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
    )

    # Partial index aids the backfill query:
    #   SELECT id FROM games WHERE processed_at IS NULL ORDER BY completed_at ASC
    # Partial index stays empty once backlog clears (tiny on-disk footprint).
    op.create_index(
        "ix_games_processed_at_null",
        "games",
        ["completed_at"],
        postgresql_where=sa.text("processed_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_games_processed_at_null", table_name="games")
    op.drop_column("games", "processed_at")
    op.drop_table("engine_ratings")
