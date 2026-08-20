from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )
    
    ENVIRONMENT: str = "development"
    REDIS_URL: str = "redis://localhost:6379"
    REDIS_TIMEOUT: float = 1.0  # seconds
    ALLOW_MEMORY_FALLBACK: bool = True
    
    # Global default limiter configs
    DEFAULT_ALGORITHM: Literal["token-bucket", "sliding-window", "leaky-bucket"] = "token-bucket"
    DEFAULT_RATE: int = 10
    DEFAULT_WINDOW_SIZE: int = 60  # in seconds (1 minute)
    DEFAULT_BURST: int = 10

settings = Settings()
