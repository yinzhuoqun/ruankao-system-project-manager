"""数据库初始化与迁移：建库 → 执行 Alembic 迁移 → 打印各表行数。

用法（在 backend 目录下）：
    .venv/bin/python scripts/init_db.py

等价于 Django 的 migrate：
- 新库：自动建库（账号有权限时）+ 按迁移建表（含 ngram 全文索引）
- 旧库（此前用 create_all 建的、没有 alembic_version 表）：自动登记为当前版本，不动数据
- 改表结构：先用 `alembic revision --autogenerate -m "说明"` 生成迁移，再跑本脚本升级
"""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.db import models  # noqa: F401  导入以注册全部 ORM 模型
from app.db.base import Base, engine
from app.db.migrate import ensure_schema


def ensure_database() -> None:
    url = make_url(settings.database_url)
    database = url.database
    if not database:
        raise RuntimeError("DATABASE_URL 中缺少数据库名")
    admin_engine = create_engine(url.set(database=None), pool_pre_ping=True)
    try:
        with admin_engine.connect() as conn:
            conn.exec_driver_sql(
                f"CREATE DATABASE IF NOT EXISTS `{database}` "
                "DEFAULT CHARACTER SET utf8mb4 DEFAULT COLLATE utf8mb4_0900_ai_ci"
            )
        print(f"数据库已就绪：{database}（{url.host}:{url.port or 3306}）")
    except SQLAlchemyError:
        print(
            f"跳过自动建库（当前账号无权限或连接失败），假定库 {database} 已存在；"
            "如不存在请先用 root 执行 scripts/init_db.sql"
        )
    finally:
        admin_engine.dispose()


def main() -> None:
    ensure_database()
    ensure_schema()
    print("表结构已就绪：")
    with engine.connect() as conn:
        for name in sorted(Base.metadata.tables):
            count = conn.execute(text(f"SELECT COUNT(*) FROM `{name}`")).scalar() or 0
            print(f"  {name:<16s} {count:>6d} 行")


if __name__ == "__main__":
    main()
