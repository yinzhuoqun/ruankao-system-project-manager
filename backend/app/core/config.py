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

    # 注册限流：0 表示不限制
    register_daily_limit: int = 50        # 每天全站注册名额
    register_ip_daily_limit: int = 1      # 同一 IP 每天可注册数
    register_tz_offset_hours: int = 8     # 「每天」按哪个时区切分（东八区）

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


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
