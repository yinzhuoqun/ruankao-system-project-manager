"""Alembic 迁移封装：脚本与 ETL 共用同一套表结构升级逻辑。"""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from app.db.base import engine

BACKEND_DIR = Path(__file__).resolve().parents[2]


def alembic_config() -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    return cfg


def ensure_schema() -> None:
    """把表结构升级到 head；此前由 create_all 建立的旧库先登记版本，不动数据。"""
    cfg = alembic_config()
    tables = set(inspect(engine).get_table_names())
    if "alembic_version" not in tables and "chunks" in tables:
        command.stamp(cfg, "head")
        print("检测到旧版表结构（此前由 create_all 建立），已登记为当前迁移版本")
    command.upgrade(cfg, "head")
