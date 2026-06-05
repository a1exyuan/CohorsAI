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
    debug: bool = False
    log_level: str = "INFO"


settings = Settings()
