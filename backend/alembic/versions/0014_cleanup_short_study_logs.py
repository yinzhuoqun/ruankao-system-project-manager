"""cleanup short study logs

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-29 00:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0014'
down_revision: Union[str, Sequence[str], None] = '0013'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # 清理历史上单次学习不足 1 分钟的零碎时长记录
    op.execute(sa.text("DELETE FROM study_logs WHERE duration_seconds < 60"))


def downgrade() -> None:
    """Downgrade schema."""
    pass
