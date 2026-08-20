from abc import ABC, abstractmethod
from typing import Literal, Tuple
from pydantic import BaseModel, Field
from src.cache.base import BaseCache

class LimiterConfig(BaseModel):
    """Configuration for a rate limiter instance."""
    algorithm: Literal["token-bucket", "sliding-window", "leaky-bucket"]
    rate: int = Field(gt=0, description="Number of requests allowed in the window")
    window_size: int = Field(gt=0, description="Window size in seconds")
    burst: int = Field(gt=0, description="Maximum capacity / burst limit")

class BaseAlgorithm(ABC):
    """Abstract base class for all rate limiting algorithms."""
    
    def __init__(self, cache: BaseCache) -> None:
        self.cache = cache

    @abstractmethod
    async def is_allowed(
        self, key: str, config: LimiterConfig, cost: int = 1
    ) -> Tuple[bool, int, float]:
        """
        Determine if the request should be allowed.
        
        Args:
            key: Unique identifier for rate limiting (e.g. user_id, ip)
            config: Configuration for the limiter
            cost: Token/request cost (default: 1)
            
        Returns:
            Tuple[bool, int, float]: (allowed, remaining, reset_time_seconds)
        """
        pass
