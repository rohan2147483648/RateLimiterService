import asyncio
import time
from typing import Tuple
from src.algorithms.base import BaseAlgorithm, LimiterConfig
from src.logger import logger

TOKEN_BUCKET_LUA = """
local key = KEYS[1]
local capacity = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])
local now = tonumber(ARGV[4])
local window_size = tonumber(ARGV[5])

local data = redis.call("HMGET", key, "tokens", "last_updated")
local tokens = tonumber(data[1])
local last_updated = tonumber(data[2])

if not tokens then
    tokens = capacity
    last_updated = now
else
    local elapsed = math.max(0, now - last_updated)
    tokens = math.min(capacity, tokens + elapsed * refill_rate)
end

local allowed = 0
if tokens >= cost then
    tokens = tokens - cost
    allowed = 1
end

redis.call("HMSET", key, "tokens", tokens, "last_updated", now)
redis.call("EXPIRE", key, math.ceil(window_size * 2))

local time_to_max = (capacity - tokens) / refill_rate
local reset_time = now + time_to_max

return {allowed, math.floor(tokens), reset_time}
"""

class TokenBucketAlgorithm(BaseAlgorithm):
    """
    Token Bucket rate limiting algorithm.
    Tokens refill at a constant rate up to a max capacity.
    """
    
    def __init__(self, cache) -> None:
        super().__init__(cache)
        self._local_locks = {}

    async def _get_local_lock(self, key: str) -> asyncio.Lock:
        if key not in self._local_locks:
            self._local_locks[key] = asyncio.Lock()
        return self._local_locks[key]

    async def is_allowed(
        self, key: str, config: LimiterConfig, cost: int = 1
    ) -> Tuple[bool, int, float]:
        now = time.time()
        refill_rate = config.rate / config.window_size
        capacity = config.burst
        
        try:
            # Try running Lua script on Redis Cache
            res = await self.cache.eval(
                TOKEN_BUCKET_LUA,
                keys=[key],
                args=[capacity, refill_rate, cost, now, config.window_size]
            )
            # Redis Lua script return list format: [allowed_int, remaining, reset_time]
            allowed = bool(res[0])
            remaining = int(res[1])
            reset_time = float(res[2])
            return allowed, remaining, reset_time
            
        except (NotImplementedError, ConnectionError):
            # Fallback to local python evaluation
            lock = await self._get_local_lock(key)
            async with lock:
                state = await self.cache.hgetall(key)
                if not state:
                    tokens = float(capacity)
                    last_updated = now
                else:
                    tokens = float(state.get("tokens", capacity))
                    last_updated = float(state.get("last_updated", now))
                    
                    elapsed = max(0.0, now - last_updated)
                    tokens = min(float(capacity), tokens + elapsed * refill_rate)
                
                allowed = False
                if tokens >= cost:
                    tokens -= cost
                    allowed = True
                
                # Save state
                await self.cache.hset(
                    key,
                    {"tokens": tokens, "last_updated": now},
                    expire=int(config.window_size * 2)
                )
                
                time_to_max = (capacity - tokens) / refill_rate
                reset_time = now + time_to_max
                return allowed, int(tokens), reset_time
