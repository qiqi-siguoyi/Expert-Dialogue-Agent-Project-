from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "XIAOWEI"
    environment: str = "development"
    database_url: str = (
        "mysql+aiomysql://agent:agent_password@localhost:3306/agent"
    )
    redis_url: str = "redis://localhost:6379/0"
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "agent"
    minio_secret_key: str = "agent_password"
    minio_bucket: str = "agent-files"
    minio_secure: bool = False
    session_secret: str = Field(
        default="development-only-session-secret-change-me",
        min_length=32,
    )
    session_cookie_name: str = "xiaowei_session"
    session_ttl_seconds: int = 60 * 60 * 24 * 7
    auth_rate_limit_per_minute: int = 10
    cookie_secure: bool = False
    cors_origins: str = "http://localhost:5173"
    bootstrap_admin_email: str = ""
    bootstrap_admin_password: str = ""
    bootstrap_admin_display_name: str = "Administrator"
    secret_encryption_key: str = Field(
        default="development-only-secret-encryption-key-change-me",
        min_length=32,
    )
    max_upload_mb: int = 20
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_mock: bool = False
    multimodal_enabled: bool = True
    vision_max_images_per_message: int = 6
    vision_max_dimension: int = 2048
    vision_jpeg_quality: int = 85
    vision_detail: str = "auto"
    vision_pdf_max_pages: int = 6
    vision_pdf_dpi: int = 160
    mcp_allow_private_targets: bool = False
    auto_create_tables: bool = False

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
