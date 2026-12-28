"""refine note category colors

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-28 23:35:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0009'
down_revision: Union[str, Sequence[str], None] = '0008'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# 调整后的分类 → 标记颜色：易错-红、其他-灰
CATEGORY_COLORS = {
    '考点': 'yellow',
    '必备': 'orange',
    '易错': 'red',
    '疑问': 'blue',
    '待复习': 'purple',
    '其他': 'gray',
}


def upgrade() -> None:
    """Upgrade schema."""
    notes = sa.table('user_notes', sa.column('category'), sa.column('color'))
    for category, color in CATEGORY_COLORS.items():
        op.execute(notes.update().where(notes.c.category == category).values(color=color))


def downgrade() -> None:
    """Downgrade schema."""
    notes = sa.table('user_notes', sa.column('category'), sa.column('color'))
    op.execute(notes.update().where(notes.c.category == '易错').values(color='pink'))
    op.execute(notes.update().where(notes.c.category == '其他').values(color='green'))
