"""add user quiz answers

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-30 13:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0017'
down_revision: Union[str, Sequence[str], None] = '0016'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'user_quiz_answers',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('question_uid', sa.String(length=40), nullable=False),
        sa.Column('document_id', sa.Integer(), nullable=False),
        sa.Column('selected', sa.String(length=8), nullable=False),
        sa.Column('is_correct', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('answered_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['document_id'], ['documents.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'question_uid', name='uq_user_quiz_answers_user_question'),
    )
    op.create_index(
        op.f('ix_user_quiz_answers_document_id'),
        'user_quiz_answers',
        ['document_id'],
        unique=False,
    )
    op.create_index(
        op.f('ix_user_quiz_answers_user_id'),
        'user_quiz_answers',
        ['user_id'],
        unique=False,
    )
    op.create_index(
        'ix_user_quiz_answers_user_correct',
        'user_quiz_answers',
        ['user_id', 'is_correct'],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_user_quiz_answers_user_correct', table_name='user_quiz_answers')
    op.drop_index(op.f('ix_user_quiz_answers_user_id'), table_name='user_quiz_answers')
    op.drop_index(op.f('ix_user_quiz_answers_document_id'), table_name='user_quiz_answers')
    op.drop_table('user_quiz_answers')
