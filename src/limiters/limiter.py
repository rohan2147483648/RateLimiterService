import json
from typing import Optional, Tuple
from src.algorithms.base import LimiterConfig
from src.cache.base import BaseCache
from src.limiters.factory import RateLimiterFactory
from src.logger import logger

class RateLimiterCoordinator:
    """Coordinating service that manages limiter configs and performs checks."""
    
    def __init__(self, cache: BaseCache) -> None:
        self.cache = cache

    def _config_key(self, limiter_id: str) -> str:
        return f"limiter:config:{limiter_id}"

    def _state_key(self, limiter_id: str, client_key: str) -> str:
        return f"limiter:state:{limiter_id}:{client_key}"

    async def create_limiter(self, limiter_id: str, config: LimiterConfig) -> None:
        """Stores a new rate limiter configuration in the cache."""
        key = self._config_key(limiter_id)
        # Store serialized config
        await self.cache.set(key, config.model_dump_json())
        logger.info(f"Created/Updated rate limiter config for ID: {limiter_id}")

    async def get_limiter_config(self, limiter_id: str) -> Optional[LimiterConfig]:
        """Retrieves rate limiter configuration from the cache."""
        key = self._config_key(limiter_id)
        data = await self.cache.get(key)
        if not data:
            return None
        try:
            return LimiterConfig.model_validate_json(data)
        except Exception as e:
            logger.error(f"Failed to parse config for limiter {limiter_id}: {e}")
            return None

    async def delete_limiter(self, limiter_id: str) -> bool:
        """Deletes rate limiter configuration."""
        key = self._config_key(limiter_id)
        config = await self.get_limiter_config(limiter_id)
        if not config:
            return False
        await self.cache.delete(key)
        logger.info(f"Deleted rate limiter config for ID: {limiter_id}")
        return True

    async def check_limit(
        self, limiter_id: str, client_key: str, cost: int = 1
    ) -> Tuple[bool, int, float]:
        """
        Checks if a client's request is allowed under the specified rate limiter.
        
        Args:
            limiter_id: Unique rate limiter configuration ID
            client_key: Client identifier (user ID, IP, API key, etc.)
            cost: Request cost
            
        Returns:
            Tuple[bool, int, float]: (allowed, remaining, reset_time)
            
        Raises:
            ValueError: If the rate limiter ID does not exist.
        """
        config = await self.get_limiter_config(limiter_id)
        if not config:
            raise ValueError(f"Rate limiter with ID '{limiter_id}' does not exist.")

        algorithm = RateLimiterFactory.create_algorithm(config.algorithm, self.cache)
        state_key = self._state_key(limiter_id, client_key)
        
        allowed, remaining, reset_time = await algorithm.is_allowed(
            state_key, config, cost
        )
        
        if not allowed:
            logger.warning(
                f"Rate limit breached: limiter_id={limiter_id}, client_key={client_key}, "
                f"cost={cost}, remaining={remaining}"
            )
            
        return allowed, remaining, reset_time
