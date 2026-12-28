"""games.es_synced_at

Revision ID: 0005_es_synced_at
Revises: 0004_engine_ratings
Create Date: 2026-12-28

Tracks which games the Elasticsearch backfill has indexed. Existing games start
as NULL, so the first run re-indexes all of them with their ECO codes.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0005_es_synced_at"
down_revision: Union[str, None] = "0004_engine_ratings"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "games",
        sa.Column("es_synced_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_games_es_synced_at_null",
        "games",
        ["completed_at"],
        postgresql_where=sa.text("es_synced_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_games_es_synced_at_null", table_name="games")
    op.drop_column("games", "es_synced_at")
