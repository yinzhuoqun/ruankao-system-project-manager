"""add quiz question bank

Revision ID: 0020
Revises: 0019
Create Date: 2026-12-30 19:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql


# revision identifiers, used by Alembic.
revision: str = '0020'
down_revision: Union[str, Sequence[str], None] = '0019'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'quiz_questions',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('uid', sa.String(length=40), nullable=False),
        sa.Column('source', sa.String(length=16), nullable=False, server_default='digest'),
        sa.Column('document_id', sa.Integer(), nullable=False),
        sa.Column('section_id', sa.Integer(), nullable=False),
        sa.Column('chapter_id', sa.Integer(), nullable=True),
        sa.Column('number', sa.Integer(), nullable=True),
        sa.Column('stem', mysql.MEDIUMTEXT(), nullable=False),
        sa.Column('options', sa.JSON(), nullable=False),
        sa.Column('answer', sa.String(length=8), nullable=False),
        sa.Column('analysis', mysql.MEDIUMTEXT(), nullable=False),
        sa.Column('content_hash', sa.String(length=40), nullable=False),
        sa.Column('model', sa.String(length=64), nullable=True),
        sa.Column('created_by', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['document_id'], ['documents.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['section_id'], ['sections.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('uid'),
    )
    op.create_index(
        op.f('ix_quiz_questions_document_id'), 'quiz_questions', ['document_id'], unique=False
    )
    op.create_index(
        op.f('ix_quiz_questions_section_id'), 'quiz_questions', ['section_id'], unique=False
    )
    op.create_index(
        op.f('ix_quiz_questions_chapter_id'), 'quiz_questions', ['chapter_id'], unique=False
    )
    op.create_index(
        op.f('ix_quiz_questions_content_hash'), 'quiz_questions', ['content_hash'], unique=False
    )
    op.create_index(
        'ix_quiz_questions_chapter_source',
        'quiz_questions',
        ['chapter_id', 'source'],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_quiz_questions_chapter_source', table_name='quiz_questions')
    op.drop_index(op.f('ix_quiz_questions_content_hash'), table_name='quiz_questions')
    op.drop_index(op.f('ix_quiz_questions_chapter_id'), table_name='quiz_questions')
    op.drop_index(op.f('ix_quiz_questions_section_id'), table_name='quiz_questions')
    op.drop_index(op.f('ix_quiz_questions_document_id'), table_name='quiz_questions')
    op.drop_table('quiz_questions')
