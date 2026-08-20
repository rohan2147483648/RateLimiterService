from typing import Any, Dict, List, Optional
import redis.exceptions as redis_errs
from src.cache.base import BaseCache
from src.cache.memory_cache import MemoryCache
from src.cache.redis_cache import RedisCache
from src.logger import logger
from src.config import settings

class CacheManager(BaseCache):
    """Wrapper that handles fallback logic from Redis to In-Memory cache seamlessly."""
    
    def __init__(self, redis_url: str, allow_fallback: bool = True) -> None:
        self.redis_url = redis_url
        self.allow_fallback = allow_fallback
        
        self.redis_cache = RedisCache(redis_url)
        self.memory_cache = MemoryCache()
        self._using_fallback = False

    async def connect(self) -> None:
        await self.memory_cache.connect()
        try:
            await self.redis_cache.connect()
            self._using_fallback = False
        except Exception as e:
            if self.allow_fallback:
                logger.warning(f"Redis unavailable on startup. Falling back to In-Memory: {e}")
                self._using_fallback = True
            else:
                raise e

    async def close(self) -> None:
        await self.redis_cache.close()
        await self.memory_cache.close()

    async def is_connected(self) -> bool:
        if self._using_fallback:
            return await self.memory_cache.is_connected()
        return await self.redis_cache.is_connected()

    @property
    def active_cache(self) -> BaseCache:
        return self.memory_cache if self._using_fallback else self.redis_cache

    async def _execute_with_fallback(self, method_name: str, *args, **kwargs) -> Any:
        if not self._using_fallback:
            try:
                method = getattr(self.redis_cache, method_name)
                return await method(*args, **kwargs)
            except (ConnectionError, redis_errs.ConnectionError, redis_errs.TimeoutError) as e:
                if self.allow_fallback:
                    logger.error(f"Redis cache operation failed ({e}). Falling back to In-Memory cache.")
                    self._using_fallback = True
                    # Initialize memory cache if not done
                    if not await self.memory_cache.is_connected():
                        await self.memory_cache.connect()
                else:
                    raise e
                    
        # Use memory fallback
        method = getattr(self.memory_cache, method_name)
        return await method(*args, **kwargs)

    async def get(self, key: str) -> Optional[str]:
        return await self._execute_with_fallback("get", key)

    async def set(self, key: str, value: str, expire: Optional[int] = None) -> None:
        await self._execute_with_fallback("set", key, value, expire)

    async def delete(self, key: str) -> None:
        await self._execute_with_fallback("delete", key)

    async def hgetall(self, key: str) -> Dict[str, str]:
        return await self._execute_with_fallback("hgetall", key)

    async def hset(self, key: str, mapping: Dict[str, Any], expire: Optional[int] = None) -> None:
        await self._execute_with_fallback("hset", key, mapping, expire)

    async def zadd(self, key: str, mapping: Dict[str, float], expire: Optional[int] = None) -> None:
        await self._execute_with_fallback("zadd", key, mapping, expire)

    async def zremrangebyscore(self, key: str, min_score: float, max_score: float) -> int:
        return await self._execute_with_fallback("zremrangebyscore", key, min_score, max_score)

    async def zcard(self, key: str) -> int:
        return await self._execute_with_fallback("zcard", key)

    async def zrange(self, key: str, start: int, end: int, withscores: bool = False) -> List[Any]:
        return await self._execute_with_fallback("zrange", key, start, end, withscores)

    async def eval(self, script: str, keys: List[str], args: List[Any]) -> Any:
        # Eval can only run on Redis; if it fails, it will raise NotImplementedError or ConnectionError,
        # triggering fallback inside the algorithm itself.
        if self._using_fallback:
            raise NotImplementedError("Lua script evaluation not supported in fallback MemoryCache.")
        try:
            return await self.redis_cache.eval(script, keys, args)
        except (ConnectionError, redis_errs.ConnectionError, redis_errs.TimeoutError) as e:
            if self.allow_fallback:
                logger.error(f"Redis eval failed ({e}). Falling back to In-Memory.")
                self._using_fallback = True
                raise NotImplementedError("Fallback triggered.")
            raise e
