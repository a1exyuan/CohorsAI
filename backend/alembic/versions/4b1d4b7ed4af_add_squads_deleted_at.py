"""add_squads_deleted_at

Revision ID: 4b1d4b7ed4af
Revises: c8236f0ec0e5
Create Date: 2026-06-08 03:14:56.372819

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4b1d4b7ed4af'
down_revision: Union[str, Sequence[str], None] = 'c8236f0ec0e5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "squads",
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "agent_configs",
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    raise NotImplementedError("仅进不退（BACKEND_GUIDE §9.3）")
