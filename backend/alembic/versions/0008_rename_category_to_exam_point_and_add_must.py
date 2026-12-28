"""rename category to exam point and add must

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-28 23:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0008'
down_revision: Union[str, Sequence[str], None] = '0007'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# 分类 → 标记颜色
CATEGORY_COLORS = {
    '考点': 'yellow',
    '必备': 'orange',
    '易错': 'pink',
    '疑问': 'blue',
    '待复习': 'purple',
    '其他': 'green',
}


def upgrade() -> None:
    """Upgrade schema."""
    notes = sa.table('user_notes', sa.column('category'), sa.column('color'))
    op.execute(notes.update().where(notes.c.category == '重点').values(category='考点'))
    for category, color in CATEGORY_COLORS.items():
        op.execute(notes.update().where(notes.c.category == category).values(color=color))


def downgrade() -> None:
    """Downgrade schema."""
    # 分类名称变更，不自动回滚数据
    pass
