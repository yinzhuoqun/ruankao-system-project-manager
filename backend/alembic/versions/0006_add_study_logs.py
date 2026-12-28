"""add study logs

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-28 22:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0006'
down_revision: Union[str, Sequence[str], None] = '0005'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'study_logs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('document_id', sa.Integer(), nullable=False),
        sa.Column('study_date', sa.Date(), nullable=False),
        sa.Column('duration_seconds', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['document_id'], ['documents.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'document_id', 'study_date', name='uq_study_logs_user_doc_date'),
    )
    op.create_index(op.f('ix_study_logs_document_id'), 'study_logs', ['document_id'], unique=False)
    op.create_index(op.f('ix_study_logs_user_id'), 'study_logs', ['user_id'], unique=False)
    op.create_index('ix_study_logs_study_date', 'study_logs', ['study_date'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_study_logs_study_date', table_name='study_logs')
    op.drop_index(op.f('ix_study_logs_user_id'), table_name='study_logs')
    op.drop_index(op.f('ix_study_logs_document_id'), table_name='study_logs')
    op.drop_table('study_logs')
