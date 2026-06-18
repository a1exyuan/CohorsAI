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

    # 模型网关
    model_gateway_base_url: str = Field(default="", description="OpenAI 协议网关地址")
    model_gateway_api_key: str = Field(default="", description="网关 API Key")
    host_model: str = Field(default="deepseek-chat", description="主持人模型")
    member_model: str = Field(default="claude-sonnet-4-20250514", description="成员模型")
    leader_model: str = Field(default="claude-sonnet-4-20250514", description="团长模型")

    # Tavily 联网搜索
    tavily_api_key: str = Field(default="", description="Tavily Search API Key")

    debug: bool = False
    log_level: str = "INFO"


settings = Settings()
