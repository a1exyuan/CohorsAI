from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    database_url: str = Field(
        default="postgresql+asyncpg://cohors:password@localhost/cohors_dev",
        description="AsyncPG DSN",
    )
    encryption_key: str = Field(
        default="",
        description="Fernet 32 字节 base64 编码密钥",
    )
    session_secret_key: str = Field(
        default="change-me-in-production",
        description="Cookie 签名密钥",
    )
    session_max_age_seconds: int = 604800  # 7 天
    cookie_secure: bool = False  # 生产环境设为 True
    debug: bool = False
    log_level: str = "INFO"


settings = Settings()
