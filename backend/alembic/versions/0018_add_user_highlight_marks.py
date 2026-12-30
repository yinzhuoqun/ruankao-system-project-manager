"""add user highlight marks

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-30 15:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0018'
down_revision: Union[str, Sequence[str], None] = '0017'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'user_highlight_marks',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('highlight_id', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['highlight_id'], ['highlights.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint(
            'user_id', 'highlight_id', name='uq_user_highlight_marks_user_highlight'
        ),
    )
    op.create_index(
        op.f('ix_user_highlight_marks_user_id'),
        'user_highlight_marks',
        ['user_id'],
        unique=False,
    )
    op.create_index(
        op.f('ix_user_highlight_marks_highlight_id'),
        'user_highlight_marks',
        ['highlight_id'],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        op.f('ix_user_highlight_marks_highlight_id'), table_name='user_highlight_marks'
    )
    op.drop_index(
        op.f('ix_user_highlight_marks_user_id'), table_name='user_highlight_marks'
    )
    op.drop_table('user_highlight_marks')
