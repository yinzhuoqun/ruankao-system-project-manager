from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    app_name: str = "软考高项知识库"

    database_url: str = (
        "mysql+pymysql://root:password@127.0.0.1:3306/ruankao_spm?charset=utf8mb4"
    )
    jwt_secret: str = "dev-secret-change-me"
    jwt_expire_minutes: int = 60 * 24 * 7

    content_root: Path = REPO_ROOT / ".trae" / "skills" / "ruankao-gaoxiang"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    llm_temperature: float = 0.3
    llm_max_tokens: int = 1500

    # local: fastembed 本地向量；openai: OpenAI 兼容 /embeddings 接口
    embedding_provider: str = "local"
    embedding_model: str = "BAAI/bge-small-zh-v1.5"
    embedding_base_url: str = ""
    embedding_api_key: str = ""
    embedding_batch_size: int = 32

    rag_top_k: int = 6
    rag_max_context_chars: int = 700
    # 搜索页语义召回的最低余弦相似度：低于该值的向量命中视为不相关
    semantic_min_score: float = 0.48

    # 模考题库 AI 扩充
    quiz_ai_batch_size: int = 10           # 每次生成的题目数
    quiz_ai_sample_ratio: float = 0.3      # 组卷时 AI 题目目标占比（有 AI 题时）
    quiz_ai_daily_limit: int = 20          # 单个用户 24 小时内手动扩充的题目上限
    quiz_ai_min_pool: int = 50             # 章节题量低于该值时，开考后自动补齐
    quiz_ai_auto_cooldown_minutes: int = 120  # 同一章节两次自动补齐的最小间隔
    quiz_ai_auto_daily_limit: int = 30     # 全站 24 小时内自动补齐的题目上限

    # 注册限流：0 表示不限制
    register_daily_limit: int = 50        # 每天全站注册名额
    register_ip_daily_limit: int = 1      # 同一 IP 每天可注册数
    register_tz_offset_hours: int = 8     # 「每天」按哪个时区切分（东八区）

    # SMTP 邮件：发送邮箱验证码（注册 / 补填邮箱 / 重置密码）；留空则无法发送验证码
    smtp_host: str = ""
    smtp_port: int = 465
    smtp_ssl: bool = True                 # 465 端口用 SSL；587 用 SSL=False + STARTTLS=True
    smtp_starttls: bool = False
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = ""                   # 发件地址，留空则用 smtp_username
    smtp_from_name: str = "软考高项知识库"
    smtp_timeout_seconds: float = 10

    # 邮箱验证码（注册 / 补填邮箱 / 重置密码）
    email_code_ttl_minutes: int = 10
    email_code_cooldown_seconds: int = 60   # 同一邮箱两次发送的最小间隔
    email_code_max_attempts: int = 5        # 单个验证码最多尝试次数
    email_code_daily_limit: int = 10        # 同一邮箱每天最多发送次数
    email_code_ip_daily_limit: int = 20     # 同一 IP 每天最多发送次数

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def llm_ready(self) -> bool:
        return bool(self.llm_base_url and self.llm_api_key and self.llm_model)

    @property
    def smtp_ready(self) -> bool:
        return bool(self.smtp_host and self.smtp_username and self.smtp_password)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
