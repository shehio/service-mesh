"""correct the move_number of stored Black moves

Revision ID: 0006_black_move_numbers
Revises: 0005_es_synced_at
Create Date: 2026-12-28

move_number used to be read after the move was played, which made it one too high
for Black. The last field of fen_after is that same wrong number, so rows that are
already right don't match and are left alone.
"""

from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "0006_black_move_numbers"
down_revision: Union[str, None] = "0005_es_synced_at"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "UPDATE moves SET move_number = move_number - 1 "
        "WHERE color = 'black' AND CAST(move_number AS text) = split_part(fen_after, ' ', 6)"
    )


def downgrade() -> None:
    """Nothing to undo: the old numbers were wrong."""
