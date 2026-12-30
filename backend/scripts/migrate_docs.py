"""文档迁移入口：解析 Markdown 知识库并入库 MySQL（含补算向量）。

用法（在 backend 目录下）：

Windows（PowerShell / cmd）：
    .venv\\Scripts\\python.exe scripts\\migrate_docs.py                # 增量入库
    .venv\\Scripts\\python.exe scripts\\migrate_docs.py --rebuild      # 清空文档数据后全量重建
    .venv\\Scripts\\python.exe scripts\\migrate_docs.py --only 第8章   # 只处理匹配的文档
    .venv\\Scripts\\python.exe scripts\\migrate_docs.py --embed-only   # 只补算缺失向量

Linux（部署服务器，需指定模型缓存目录）：
    FASTEMBED_CACHE_PATH=/opt/ruankao/models/fastembed .venv/bin/python scripts/migrate_docs.py

等价于 `python -m app.etl.ingest`，参数完全一致；首次运行会自动建表。
"""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.etl.ingest import main

if __name__ == "__main__":
    main()
