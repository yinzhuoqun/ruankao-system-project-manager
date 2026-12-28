"""add is_admin to users

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-29 11:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0013'
down_revision: Union[str, Sequence[str], None] = '0011'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'users',
        sa.Column('is_admin', sa.Boolean(), nullable=False, server_default=sa.text('0')),
    )
    # 历史数据兼容：ID 为 1 的用户初始化为管理员
    op.execute("UPDATE users SET is_admin = 1 WHERE id = 1")


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('users', 'is_admin')
