"""add user case checks

Revision ID: 0019
Revises: 0018
Create Date: 2026-12-30 17:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0019'
down_revision: Union[str, Sequence[str], None] = '0018'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'user_case_checks',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('case_uid', sa.String(length=40), nullable=False),
        sa.Column('point_index', sa.Integer(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint(
            'user_id', 'case_uid', 'point_index', name='uq_user_case_checks_user_case_point'
        ),
    )
    op.create_index(
        op.f('ix_user_case_checks_user_id'), 'user_case_checks', ['user_id'], unique=False
    )
    op.create_index(
        op.f('ix_user_case_checks_case_uid'), 'user_case_checks', ['case_uid'], unique=False
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_user_case_checks_case_uid'), table_name='user_case_checks')
    op.drop_index(op.f('ix_user_case_checks_user_id'), table_name='user_case_checks')
    op.drop_table('user_case_checks')
