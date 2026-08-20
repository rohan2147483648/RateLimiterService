from typing import Any, Dict, List, Optional
import redis.asyncio as aioredis
from src.cache.base import BaseCache
from src.logger import logger

class RedisCache(BaseCache):
    """Redis implementation of BaseCache using redis-py's async API."""
    
    def __init__(self, redis_url: str) -> None:
        self.redis_url = redis_url
        self.client: Optional[aioredis.Redis] = None

    async def connect(self) -> None:
        try:
            self.client = aioredis.from_url(
                self.redis_url,
                decode_responses=True,
                socket_timeout=2.0
            )
            # Ping to verify connection
            await self.client.ping()
            logger.info("Successfully connected to Redis cache backend.")
        except Exception as e:
            logger.error(f"Failed to connect to Redis at {self.redis_url}: {e}")
            self.client = None
            raise

    async def close(self) -> None:
        if self.client:
            await self.client.aclose()
            self.client = None
            logger.info("Closed Redis cache backend connection.")

    async def is_connected(self) -> bool:
        if not self.client:
            return False
        try:
            await self.client.ping()
            return True
        except Exception:
            return False

    async def get(self, key: str) -> Optional[str]:
        if not self.client:
            raise ConnectionError("Redis is not connected.")
        return await self.client.get(key)

    async def set(self, key: str, value: str, expire: Optional[int] = None) -> None:
        if not self.client:
            raise ConnectionError("Redis is not connected.")
        await self.client.set(key, value, ex=expire)

    async def delete(self, key: str) -> None:
        if not self.client:
            raise ConnectionError("Redis is not connected.")
        await self.client.delete(key)

    async def hgetall(self, key: str) -> Dict[str, str]:
        if not self.client:
            raise ConnectionError("Redis is not connected.")
        return await self.client.hgetall(key)

    async def hset(self, key: str, mapping: Dict[str, Any], expire: Optional[int] = None) -> None:
        if not self.client:
            raise ConnectionError("Redis is not connected.")
        
        async with self.client.pipeline(transaction=True) as pipe:
            pipe.hset(key, mapping=mapping)
            if expire is not None:
                pipe.expire(key, expire)
            await pipe.execute()

    async def zadd(self, key: str, mapping: Dict[str, float], expire: Optional[int] = None) -> None:
        if not self.client:
            raise ConnectionError("Redis is not connected.")
        
        async with self.client.pipeline(transaction=True) as pipe:
            pipe.zadd(key, mapping)
            if expire is not None:
                pipe.expire(key, expire)
            await pipe.execute()

    async def zremrangebyscore(self, key: str, min_score: float, max_score: float) -> int:
        if not self.client:
            raise ConnectionError("Redis is not connected.")
        return await self.client.zremrangebyscore(key, min_score, max_score)

    async def zcard(self, key: str) -> int:
        if not self.client:
            raise ConnectionError("Redis is not connected.")
        return await self.client.zcard(key)

    async def zrange(self, key: str, start: int, end: int, withscores: bool = False) -> List[Any]:
        if not self.client:
            raise ConnectionError("Redis is not connected.")
        return await self.client.zrange(key, start, end, withscores=withscores)

    async def eval(self, script: str, keys: List[str], args: List[Any]) -> Any:
        if not self.client:
            raise ConnectionError("Redis is not connected.")
        return await self.client.eval(script, len(keys), *keys, *args)
