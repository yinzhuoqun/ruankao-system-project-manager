"""add category to user notes

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-28 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0005'
down_revision: Union[str, Sequence[str], None] = '0004'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'user_notes',
        sa.Column('category', sa.String(length=16), nullable=False, server_default='重点'),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('user_notes', 'category')
