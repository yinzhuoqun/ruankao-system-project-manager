"""add user document progress

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-30 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0016'
down_revision: Union[str, Sequence[str], None] = '0015'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'user_document_progress',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('document_id', sa.Integer(), nullable=False),
        sa.Column('section_id', sa.Integer(), nullable=True),
        sa.Column('section_ratio', sa.Float(), nullable=False, server_default='0'),
        sa.Column('document_ratio', sa.Float(), nullable=False, server_default='0'),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['document_id'], ['documents.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['section_id'], ['sections.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'document_id', name='uq_user_document_progress_user_doc'),
    )
    op.create_index(
        op.f('ix_user_document_progress_user_id'),
        'user_document_progress',
        ['user_id'],
        unique=False,
    )
    op.create_index(
        op.f('ix_user_document_progress_document_id'),
        'user_document_progress',
        ['document_id'],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_user_document_progress_document_id'), table_name='user_document_progress')
    op.drop_index(op.f('ix_user_document_progress_user_id'), table_name='user_document_progress')
    op.drop_table('user_document_progress')
