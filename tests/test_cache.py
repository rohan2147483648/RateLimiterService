import asyncio
import pytest
from src.cache.memory_cache import MemoryCache
from src.cache.manager import CacheManager

pytestmark = pytest.mark.asyncio

async def test_memory_cache_kv(memory_cache):
    # Test simple KV
    await memory_cache.set("foo", "bar", expire=2)
    assert await memory_cache.get("foo") == "bar"
    
    # Test TTL
    await asyncio.sleep(2.1)
    assert await memory_cache.get("foo") is None

async def test_memory_cache_hash(memory_cache):
    await memory_cache.hset("myhash", {"a": 1, "b": "hello"}, expire=10)
    res = await memory_cache.hgetall("myhash")
    assert res == {"a": "1", "b": "hello"}
    
    await memory_cache.hset("myhash", {"b": "world"})
    res = await memory_cache.hgetall("myhash")
    assert res == {"a": "1", "b": "world"}

async def test_memory_cache_zset(memory_cache):
    await memory_cache.zadd("myzset", {"member1": 10.0, "member2": 20.0}, expire=5)
    assert await memory_cache.zcard("myzset") == 2
    
    # Test range
    range_res = await memory_cache.zrange("myzset", 0, -1, withscores=True)
    assert range_res == [("member1", 10.0), ("member2", 20.0)]
    
    # Test remove range
    removed = await memory_cache.zremrangebyscore("myzset", 5.0, 15.0)
    assert removed == 1
    assert await memory_cache.zcard("myzset") == 1

async def test_cache_manager_fallback():
    # Attempting connection to a non-existent Redis server should fallback to memory cache
    manager = CacheManager(redis_url="redis://localhost:9999", allow_fallback=True)
    await manager.connect()
    
    assert manager._using_fallback is True
    assert await manager.is_connected() is True
    
    # Write to cache manager, should succeed (routed to memory cache)
    await manager.set("test_key", "test_val")
    assert await manager.get("test_key") == "test_val"
    
    await manager.close()
