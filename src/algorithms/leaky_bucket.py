import asyncio
import time
from typing import Tuple
from src.algorithms.base import BaseAlgorithm, LimiterConfig

LEAKY_BUCKET_LUA = """
local key = KEYS[1]
local capacity = tonumber(ARGV[1])
local leak_rate = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])
local now = tonumber(ARGV[4])
local window_size = tonumber(ARGV[5])

local data = redis.call("HMGET", key, "water_level", "last_leak_time")
local water_level = tonumber(data[1])
local last_leak_time = tonumber(data[2])

if not water_level then
    water_level = 0.0
    last_leak_time = now
else
    local elapsed = math.max(0, now - last_leak_time)
    local leaked = elapsed * leak_rate
    water_level = math.max(0.0, water_level - leaked)
end

local allowed = 0
if water_level + cost <= capacity then
    water_level = water_level + cost
    allowed = 1
end

redis.call("HMSET", key, "water_level", water_level, "last_leak_time", now)
redis.call("EXPIRE", key, math.ceil(window_size * 2))

local remaining_capacity = capacity - water_level
local reset_time = now + (water_level / leak_rate)

return {allowed, math.floor(remaining_capacity), reset_time}
"""

class LeakyBucketAlgorithm(BaseAlgorithm):
    """
    Leaky Bucket rate limiting algorithm.
    Requests leak out at a constant rate. Bursts overflow queue capacity.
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
        leak_rate = config.rate / config.window_size
        capacity = config.burst
        
        try:
            res = await self.cache.eval(
                LEAKY_BUCKET_LUA,
                keys=[key],
                args=[capacity, leak_rate, cost, now, config.window_size]
            )
            allowed = bool(res[0])
            remaining = int(res[1])
            reset_time = float(res[2])
            return allowed, remaining, reset_time
            
        except (NotImplementedError, ConnectionError):
            lock = await self._get_local_lock(key)
            async with lock:
                state = await self.cache.hgetall(key)
                if not state:
                    water_level = 0.0
                    last_leak_time = now
                else:
                    water_level = float(state.get("water_level", 0.0))
                    last_leak_time = float(state.get("last_leak_time", now))
                    
                    elapsed = max(0.0, now - last_leak_time)
                    leaked = elapsed * leak_rate
                    water_level = max(0.0, water_level - leaked)
                
                allowed = False
                if water_level + cost <= capacity:
                    water_level += cost
                    allowed = True
                
                # Save state
                await self.cache.hset(
                    key,
                    {"water_level": water_level, "last_leak_time": now},
                    expire=int(config.window_size * 2)
                )
                
                remaining_capacity = capacity - water_level
                reset_time = now + (water_level / leak_rate)
                return allowed, int(remaining_capacity), reset_time
