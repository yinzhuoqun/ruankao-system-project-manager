# 软考高项知识库 · 后端服务

基于 FastAPI + MySQL 8.0+ 的知识库后端：把 `.trae/skills/ruankao-gaoxiang/` 下的 Markdown 备考资料解析入库，提供章节浏览、全文 + 向量混合检索、速记点查询，以及基于知识库的 RAG 流式问答（OpenAI 兼容大模型接口）。

## 技术栈

| 组件 | 选型 |
| :--- | :--- |
| Web 框架 | FastAPI + Uvicorn |
| ORM / 数据库 | SQLAlchemy 2.x + PyMySQL，MySQL 8.0+（`utf8mb4`） |
| 认证 | JWT（PyJWT）+ PBKDF2 密码哈希 |
| 向量 | 本地 `fastembed`（`BAAI/bge-small-zh-v1.5`，512 维）或 OpenAI 兼容 `/embeddings` 接口 |
| 大模型 | OpenAI 兼容接口（硅基流动 / DeepSeek / Kimi / 智谱 / Ollama 等） |
| 检索 | MySQL InnoDB FULLTEXT（ngram 分词）+ 进程内 numpy 向量余弦 + RRF 融合 |

## 目录结构

```
backend/
├── app/
│   ├── main.py                 # FastAPI 入口与路由注册
│   ├── core/
│   │   ├── config.py           # 环境变量配置（.env）
│   │   └── security.py         # 密码哈希与 JWT
│   ├── db/
│   │   ├── base.py             # engine / SessionLocal / Base
│   │   └── models.py           # 数据表模型
│   ├── schemas/                # Pydantic 请求/响应模型
│   ├── api/                    # 路由：auth / chapters / documents / search / highlights / qa / meta
│   ├── services/
│   │   ├── embedding.py        # 向量模型适配（local / openai）
│   │   ├── index.py            # 进程内向量索引
│   │   ├── retrieval.py        # 关键词 / 语义 / 混合检索
│   │   ├── llm.py              # 大模型流式调用
│   │   └── rag.py              # 提示词、上下文与引用拼装
│   └── etl/
│       ├── parser.py           # Markdown 标题树与速记点解析
│       ├── chunker.py          # 分块（表格不拆、mermaid 不入向量）
│       └── ingest.py           # 入库 CLI（增量 / 重建 / 补向量）
├── scripts/init_db.sql         # 建库脚本
├── requirements.txt
├── .env.example                # 配置模板
└── README.md
```

## 环境要求

- Python 3.12+
- MySQL 8.0+（需启用 InnoDB，`ngram_token_size` 保持默认 2 即可）
- 可访问 PyPI / HuggingFace（首次下载本地向量模型需要；离线或受限时可切换为 API 向量或设置 `HF_ENDPOINT`）

## 快速开始

以下命令均在 `backend/` 目录执行（Windows PowerShell）。

### 1. 创建虚拟环境并安装依赖

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -U pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. 初始化 / 迁移数据库

表结构由 Alembic 管理（类似 Django 的 `migrate`），一个命令完成建库、建表或升级：

```powershell
# 建库（一次性；当前 DATABASE_URL 的账号有建库权限时，下面 init_db.py 会自动完成）
mysql -h 127.0.0.1 -P 3306 -u root -p < scripts\init_db.sql

# 执行迁移并打印各表行数（幂等，可重复执行）
.venv\Scripts\python.exe scripts\init_db.py
```

迁移脚本在 `alembic/versions/`，当前只有 `0001_init_schema.py`（9 张表 + ngram 全文索引）。首次用 `init_db.py` 跑之前由 `create_all` 建立的旧库会自动 `stamp` 到当前版本，不改动已有数据。

修改 `app/db/models.py` 后生成新迁移：

```powershell
.venv\Scripts\alembic.exe revision --autogenerate -m "add xxx"
.venv\Scripts\python.exe scripts\init_db.py
```

> 数据库地址统一从 `.env` 的 `DATABASE_URL` 读取（`alembic.ini` 里不写连接串），改模型、升级库都无需手工敲 SQL。

### 3. 配置环境变量

复制 `.env.example` 为 `.env` 并按需修改。`.env` 已加入 `.gitignore`，不要提交到仓库。

```powershell
Copy-Item .env.example .env
```

| 变量 | 说明 | 示例 |
| :--- | :--- | :--- |
| `DATABASE_URL` | SQLAlchemy 连接串（密码中 `@` 等特殊字符需 URL 编码） | `mysql+pymysql://root:password@127.0.0.1:3306/ruankao_spm?charset=utf8mb4` |
| `JWT_SECRET` | JWT 签名密钥，生产环境务必替换为随机长串 | `please-change-this-secret` |
| `JWT_EXPIRE_MINUTES` | 登录态有效期（分钟） | `10080` |
| `CONTENT_ROOT` | Markdown 内容源目录，默认自动定位到仓库根目录的 `.trae/skills/ruankao-gaoxiang` | 可留空 |
| `CORS_ORIGINS` | 允许跨域的前端来源，逗号分隔 | `http://localhost:5173,http://127.0.0.1:5173` |
| `LLM_BASE_URL` | OpenAI 兼容接口地址 | `https://api.siliconflow.cn/v1` |
| `LLM_API_KEY` | 大模型 API Key | `sk-...` |
| `LLM_MODEL` | 模型名 | `deepseek-ai/DeepSeek-V4.1-Flash` |
| `LLM_TEMPERATURE` | 采样温度 | `0.3` |
| `LLM_MAX_TOKENS` | 单次回答最大 token 数 | `1500` |
| `EMBEDDING_PROVIDER` | 向量来源：`local`（本地 fastembed）或 `openai`（兼容 `/embeddings` 接口） | `local` |
| `EMBEDDING_MODEL` | 向量模型名；本地默认 `BAAI/bge-small-zh-v1.5`（512 维） | `BAAI/bge-small-zh-v1.5` |
| `EMBEDDING_BASE_URL` / `EMBEDDING_API_KEY` | `openai` 向量模式专用；留空时复用 `LLM_BASE_URL` / `LLM_API_KEY` | 可留空 |
| `EMBEDDING_BATCH_SIZE` | 向量请求批大小 | `32` |
| `RAG_TOP_K` | 问答召回分段数 | `6` |
| `RAG_MAX_CONTEXT_CHARS` | 单个分段拼入上下文的字符上限 | `700` |
| `SMTP_HOST` / `SMTP_PORT` | 发送邮箱验证码的 SMTP 服务器；留空则无法发送验证码 | `smtp.qq.com` / `465` |
| `SMTP_SSL` / `SMTP_STARTTLS` | 465 端口用 `true`/`false`；587 端口用 `false`/`true` | `true` / `false` |
| `SMTP_USERNAME` / `SMTP_PASSWORD` | 发件邮箱与 SMTP 授权码（QQ/163 邮箱填授权码） | `noreply@qq.com` / `授权码` |
| `SMTP_FROM` / `SMTP_FROM_NAME` | 发件地址（留空用 `SMTP_USERNAME`）与显示名 | 可留空 |
| `SMTP_TIMEOUT_SECONDS` | 发送邮件超时（秒） | `10` |
| `EMAIL_CODE_TTL_MINUTES` | 邮箱验证码有效期（分钟） | `10` |
| `EMAIL_CODE_COOLDOWN_SECONDS` | 同一邮箱两次发送验证码的最小间隔（秒） | `60` |
| `EMAIL_CODE_MAX_ATTEMPTS` | 单个验证码最多尝试次数 | `5` |
| `EMAIL_CODE_DAILY_LIMIT` | 同一邮箱每天最多发送次数 | `10` |
| `EMAIL_CODE_IP_DAILY_LIMIT` | 同一 IP 每天最多发送次数 | `20` |

### 4. 解析 Markdown 并入库

在 `backend` 目录下执行。首次运行会自动建表、写入 24 章目录、解析 `learning-contents / references / knowledge-comparisons / study-plan` 下全部文档，并计算向量（本地模型首次会下载到 HuggingFace 缓存目录）。

**Windows（PowerShell / cmd）**

```bat
.venv\Scripts\python.exe scripts\migrate_docs.py
```

**Linux（部署服务器）**

```bash
# 先指定模型缓存目录，否则 fastembed 会去 /tmp/fastembed_cache 找模型并联网失败
FASTEMBED_CACHE_PATH=/opt/ruankao/models/fastembed \
  .venv/bin/python scripts/migrate_docs.py
```

等价于 `python -m app.etl.ingest`，参数完全一致，两平台通用。

常用参数：

| 参数 | 作用 |
| :--- | :--- |
| （无参数） | 增量入库：仅处理内容有变化的文档，已入库且未变化的直接跳过；向量按 `content_hash + model` 缓存复用 |
| `--only 第8章` | 只处理路径或文件名包含关键字的文档（如 `第8章`、`day10`） |
| `--rebuild` | 清空文档 / 小节 / 分段 / 速记点后全量重建（向量缓存保留，可复用） |
| `--embed-only` | 不重新解析文档，只给缺少向量的分段补算向量 |

> 修改知识库 Markdown 后，重新执行增量入库即可同步到网站。切换 `EMBEDDING_MODEL` 或维度变化时，需执行 `--rebuild` 重新生成向量。

### 5. 启动服务

```powershell
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

开发时可加 `--reload`。接口文档：<http://127.0.0.1:8000/docs>。前端（`../frontend`，默认 5173 端口）通过 Vite 代理访问 `/api`，生产环境需让网关把 `/api` 转发到本服务。

## 数据模型

| 表 | 说明 |
| :--- | :--- |
| `users` | 用户账号（用户名、邮箱、PBKDF2 密码哈希、学习目标 / 鼓励语 `goal`） |
| `email_verifications` | 邮箱验证码（注册 / 补填邮箱 / 重置密码）：只存哈希、有效期、尝试次数 |
| `chapters` | 24 章目录：所属部分、重要度星级、Day 范围、高频考点速记 `summary_md` |
| `documents` | 文档：来源路径、分类（`learning / special / reference / comparison / plan`）、Day、章节、内容哈希 |
| `sections` | 文档内标题树（`##` / `###` / `####`），保存 `breadcrumb` 与小节 Markdown 原文 |
| `chunks` | 检索分段：内容、标签（口诀/考点等）、`content_hash`、向量 `embedding`（float32 字节，`VARBINARY`），`content` 建有 ngram 全文索引 |
| `highlights` | 结构化速记点：类型（口诀 / 考点 / 易错 / 辨析 / 公式）、内容、所属小节 |
| `user_notes` | 用户笔记：按账号保存选中的文字、起止偏移、分类（考点-黄 / 必备-橙 / 易错-红 / 疑问-蓝 / 待复习-紫 / 其他-灰，颜色由分类自动派生）与笔记内容 |
| `study_logs` | 学习时长：按用户 + 文档 + 日期（东八区）累计秒数，用于个人统计与学习排行榜 |
| `embedding_cache` | 向量缓存：`content_hash + model` → 向量，增量入库时复用 |
| `conversations` / `messages` | 会话与消息（按用户隔离，助手消息保存引用 `citations` JSON 与模型名） |

## API 一览

除 `/api/health`、`/api/auth/login`、`/api/auth/register`、`/api/auth/email-code`（`bind_email` 用途除外）、`/api/auth/reset-password` 外，其余接口均需请求头 `Authorization: Bearer <token>`。

| 方法 | 路径 | 说明 |
| :--- | :--- | :--- |
| GET | `/api/health` | 健康检查 |
| POST | `/api/auth/email-code` | 发送邮箱验证码 `{email, purpose}`，`purpose` 为 `register` / `bind_email`（需登录）/ `reset_password`；6 位数字，10 分钟有效，有冷却与每日上限 |
| POST | `/api/auth/register` | 注册：`{username, email, code, password}`（用户名 3–32 位字母/数字/下划线、邮箱验证码、密码 ≥ 6 位），返回 token；邮箱仅用于验证，邮件里不会发送密码 |
| POST | `/api/auth/login` | 登录，返回 token |
| GET | `/api/auth/me` | 当前用户信息 |
| POST | `/api/auth/change-password` | 修改密码：`{old_password, new_password}`（新密码 ≥ 6 位且不能与旧密码相同） |
| POST | `/api/auth/goal` | 设置学习目标 / 鼓励语：`{goal}`（最多 60 字，可传空字符串清空），返回最新用户信息 |
| POST | `/api/auth/goal/suggestions` | AI 生成 4 句学习目标 / 鼓励语候选（未配置大模型或调用失败时返回内置文案 `source=fallback`） |
| POST | `/api/auth/email` | 老用户补填邮箱：`{email, code}`，仅当前账号无邮箱时可用，`code` 为 `bind_email` 验证码 |
| POST | `/api/auth/reset-password` | 忘记密码：`{email, code, new_password}`，用 `reset_password` 验证码重置密码 |
| GET | `/api/chapters` | 按部分分组的章节卡片（含小节数、Day 范围） |
| GET | `/api/chapters/{code}` | 章节详情：高频考点速记 + 学习内容文档列表，如 `/api/chapters/第8章` |
| GET | `/api/documents?category=` | 文档列表，可按分类过滤 |
| GET | `/api/documents/{id}` | 文档详情：小节内容、速记点、上一篇/下一篇 |
| GET | `/api/documents/{id}/notes` | 当前用户在本文档的笔记列表 |
| POST | `/api/documents/{id}/notes` | 新建笔记：`{section_id?, start_offset, end_offset, quote, note?, category?}`，`section_id` 为空表示导语，`category` 默认"考点"，颜色按分类自动生成 |
| PATCH | `/api/notes/{note_id}` | 修改自己的笔记：`{note?, category?}`，修改分类会同步更新颜色 |
| DELETE | `/api/notes/{note_id}` | 删除自己的笔记 |
| POST | `/api/study/heartbeat` | 上报学习时长增量：`{document_id, seconds}`（1–600 秒），按东八区日期累计并返回统计 |
| GET | `/api/study/summary?document_id=` | 当前用户学习统计：今日、当前文档今日/累计、历史累计秒数 |
| GET | `/api/study/leaderboard?period=today\|week\|month\|all&limit=` | 学习排行榜：按周期返回用户名、学习目标、时长、学习天数、已学文档数、笔记数及个人名次/连续学习天数 |
| GET | `/api/search` | 检索：`q` 必填；`mode=hybrid\|keyword\|semantic`；`chapter` 章节过滤；`limit` 默认 10 |
| GET | `/api/highlights` | 速记点：`type`、`chapter`、`limit`、`offset` |
| GET | `/api/conversations` | 当前用户的会话列表 |
| GET | `/api/conversations/{id}` | 会话详情与消息记录 |
| DELETE | `/api/conversations/{id}` | 删除会话 |
| GET | `/api/qa/suggestions` | 问答页默认推荐问题：每小时 AI 生成 4 条并按小时缓存，仅在有用户请求时生成（大模型不可用时内置问题按小时轮换） |
| POST | `/api/qa/stream` | RAG 流式问答（SSE）：`{question, conversation_id?, chapter_code?}` |
| GET | `/api/meta` | 统计信息（文档/小节/分段/速记点数量、向量覆盖、模型配置） |

### SSE 事件约定（`POST /api/qa/stream`）

| event | data | 说明 |
| :--- | :--- | :--- |
| `citations` | `{citations: [...], conversation_id}` | 检索完成后先下发引用来源（`index / section_id / document_id / breadcrumb / snippet` 等），前端用于渲染引用卡片 |
| `token` | `{t: "增量文本"}` | 大模型流式输出片段 |
| `done` | `{conversation_id, message_id?}` | 回答结束并已落库 |
| `error` | `{message, conversation_id?}` | 出错（如未配置 LLM、上游调用失败） |

## 检索与 RAG 流程

1. **关键词召回**：`MATCH(content) AGAINST(:q IN NATURAL LANGUAGE MODE)`（ngram 全文索引），无命中或短词时用 `LIKE` 兜底。
2. **语义召回**：查询向量与内存中全量分段向量做余弦相似度 Top-K（可按章节过滤）。
3. **混合排序**：两路结果用 RRF（k=60）融合，按小节去重后取 `RAG_TOP_K` 个分段。
4. **生成回答**：把分段拼成带编号 `[1][2]` 的参考资料，系统提示词要求只依据资料作答、标注引用编号、资料未覆盖时明确说明；通过 OpenAI 兼容接口流式输出，结束后保存消息与引用。

## 常见问题

- **AI 问答提示“尚未配置大模型”**：检查 `.env` 中 `LLM_BASE_URL / LLM_API_KEY / LLM_MODEL` 是否填写完整，修改后需重启服务。
- **语义检索不可用 / 向量缺失**：确认已安装 `fastembed` 且本地模型已下载；如网络受限，可设置 `HF_ENDPOINT=https://hf-mirror.com` 后重试，或改用 `EMBEDDING_PROVIDER=openai` 并执行 `--embed-only`。
- **关键词检索结果异常**：确认 `chunks` 表的 `ft_chunks_content` 是 `FULLTEXT ... WITH PARSER ngram` 索引（由建表自动生成）；单字查询会走 `LIKE` 兜底。
- **数据库连接报错**：检查 `DATABASE_URL` 中的密码是否需要 URL 编码（例如 `@` 写成 `%40`），以及 MySQL 账号是否有 `ruankao_spm` 库权限。
- **登录状态失效**：修改 `JWT_SECRET` 后旧 token 会全部失效，重新登录即可。
