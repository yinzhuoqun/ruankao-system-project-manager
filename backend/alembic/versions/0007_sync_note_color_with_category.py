"""sync note color with category

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-28 23:05:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0007'
down_revision: Union[str, Sequence[str], None] = '0006'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# 分类 → 标记颜色
CATEGORY_COLORS = {
    '重点': 'yellow',
    '易错': 'pink',
    '疑问': 'blue',
    '待复习': 'purple',
    '其他': 'green',
}


def upgrade() -> None:
    """Upgrade schema."""
    notes = sa.table('user_notes', sa.column('category'), sa.column('color'))
    for category, color in CATEGORY_COLORS.items():
        op.execute(notes.update().where(notes.c.category == category).values(color=color))


def downgrade() -> None:
    """Downgrade schema."""
    # 颜色由分类派生，无需回滚旧颜色
    pass
