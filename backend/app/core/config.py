from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AI-First CRM HCP Module"
    app_env: str = "development"
    app_debug: bool = True
    api_prefix: str = "/api"

    cors_origins: str = Field(default="http://localhost:5173", alias="CORS_ORIGINS")

    groq_api_key: str = Field(default="", alias="GROQ_API_KEY")
    groq_primary_model: str = Field(default="gemma2-9b-it", alias="GROQ_PRIMARY_MODEL")
    groq_context_model: str = Field(default="llama-3.3-70b-versatile", alias="GROQ_CONTEXT_MODEL")
    groq_temperature: float = Field(default=0.1, alias="GROQ_TEMPERATURE")

    mysql_user: str = Field(default="root", alias="MYSQL_USER")
    mysql_password: str = Field(default="root", alias="MYSQL_PASSWORD")
    mysql_host: str = Field(default="127.0.0.1", alias="MYSQL_HOST")
    mysql_port: int = Field(default=3306, alias="MYSQL_PORT")
    mysql_db: str = Field(default="ai_crm_hcp", alias="MYSQL_DB")

    session_ttl_minutes: int = Field(default=180, alias="SESSION_TTL_MINUTES")

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        populate_by_name=True,
        case_sensitive=False,
    )

    @property
    def sqlalchemy_database_uri(self) -> str:
        return (
            "mysql+pymysql://"
            f"{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_db}"
        )

    @property
    def cors_origins_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
