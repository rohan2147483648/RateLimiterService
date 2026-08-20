import asyncio
import time
import uuid
from typing import Tuple
from src.algorithms.base import BaseAlgorithm, LimiterConfig

SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local rate = tonumber(ARGV[1])
local window_size = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])
local now = tonumber(ARGV[4])
local member_suffix = ARGV[5]

local clear_before = now - window_size

-- Remove old elements
redis.call("ZREMRANGEBYSCORE", key, "-inf", clear_before)

-- Count current elements
local current_requests = redis.call("ZCARD", key)

local allowed = 0
if current_requests + cost <= rate then
    allowed = 1
    for i = 1, cost do
        redis.call("ZADD", key, now, now .. ":" .. member_suffix .. ":" .. i)
    end
    current_requests = current_requests + cost
end

redis.call("EXPIRE", key, math.ceil(window_size))

local oldest = redis.call("ZRANGE", key, 0, 0, "WITHSCORES")
local reset_time = now + window_size
if #oldest > 0 then
    -- oldest is a list of [member, score]
    reset_time = tonumber(oldest[2]) + window_size
end

local remaining = rate - current_requests
return {allowed, remaining, reset_time}
"""

class SlidingWindowLogAlgorithm(BaseAlgorithm):
    """
    Sliding Window Log rate limiting algorithm.
    Tracks individual requests in a sliding time window.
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
        member_suffix = str(uuid.uuid4())[:8]
        limit = config.rate
        
        try:
            res = await self.cache.eval(
                SLIDING_WINDOW_LUA,
                keys=[key],
                args=[limit, config.window_size, cost, now, member_suffix]
            )
            allowed = bool(res[0])
            remaining = int(res[1])
            reset_time = float(res[2])
            return allowed, remaining, reset_time
            
        except (NotImplementedError, ConnectionError):
            lock = await self._get_local_lock(key)
            async with lock:
                clear_before = now - config.window_size
                await self.cache.zremrangebyscore(key, float("-inf"), clear_before)
                
                current_requests = await self.cache.zcard(key)
                
                allowed = False
                if current_requests + cost <= limit:
                    allowed = True
                    mapping = {}
                    for i in range(1, cost + 1):
                        mapping[f"{now}:{member_suffix}:{i}"] = now
                    await self.cache.zadd(key, mapping, expire=config.window_size)
                    current_requests += cost
                
                # Get the oldest item
                oldest = await self.cache.zrange(key, 0, 0, withscores=True)
                if oldest:
                    # oldest returns a list of (member, score)
                    reset_time = float(oldest[0][1]) + config.window_size
                else:
                    reset_time = now + config.window_size
                    
                remaining = limit - current_requests
                return allowed, remaining, reset_time
